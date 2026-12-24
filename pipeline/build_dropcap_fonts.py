"""Compile 3 bespoke SIL-OFL-derived Cyrillic/Latin Drop-Cap WOFF2 fonts for 'Ясная классика':
  1. YasnayaShadow.woff2   — 1860s Russian Engraved Offset Shadow Serif + clarity star ✦
  2. YasnayaInline.woff2   — Folio / Art Deco Engraved Inline (hollow vein carved into thick stems)
  3. YasnayaExlibris.woff2 — Illuminated Bookplate Initials (chamfered double frame + 4 corner stars ✦)
"""
from pathlib import Path
import math
import pyclipper
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.basePen import BasePen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

SRC_DIR = Path(__file__).resolve().parent.parent / "fonts_src"
OUT_DIR = Path(__file__).resolve().parent.parent / "portal" / "static" / "fonts"
OUT_DIR.mkdir(parents=True, exist_ok=True)

UPPER_CHARS = (
    "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789"
)
# Also map lowercase codepoints to uppercase glyphs so CSS/HTML never falls back
LOWER_TO_UPPER = {
    ch.lower(): ch for ch in UPPER_CHARS if ch.lower() != ch
}

CLIP_SCALE = 10


class PolygonCollectorPen(BasePen):
    """Collect flattened straight-line contours as lists of (x, y) tuples."""

    def __init__(self, glyphSet=None, steps: int = 12):
        super().__init__(glyphSet)
        self.steps = steps
        self.contours: list[list[tuple[float, float]]] = []
        self._cur: list[tuple[float, float]] = []

    def _moveTo(self, pt):
        if self._cur:
            self.contours.append(self._cur)
        self._cur = [pt]

    def _lineTo(self, pt):
        if not self._cur or pt != self._cur[-1]:
            self._cur.append(pt)

    def _qCurveToOne(self, pt1, pt2):
        p0 = self._cur[-1]
        n = self.steps
        for i in range(1, n + 1):
            t = i / n
            mt = 1.0 - t
            x = mt * mt * p0[0] + 2 * mt * t * pt1[0] + t * t * pt2[0]
            y = mt * mt * p0[1] + 2 * mt * t * pt1[1] + t * t * pt2[1]
            self._lineTo((x, y))

    def _curveToOne(self, pt1, pt2, pt3):
        p0 = self._cur[-1]
        n = self.steps
        for i in range(1, n + 1):
            t = i / n
            mt = 1.0 - t
            x = mt**3 * p0[0] + 3 * mt**2 * t * pt1[0] + 3 * mt * t**2 * pt2[0] + t**3 * pt3[0]
            y = mt**3 * p0[1] + 3 * mt**2 * t * pt1[1] + 3 * mt * t**2 * pt2[1] + t**3 * pt3[1]
            self._lineTo((x, y))

    def _closePath(self):
        if len(self._cur) >= 3:
            if self._cur[-1] == self._cur[0]:
                self._cur.pop()
            if len(self._cur) >= 3:
                self.contours.append(self._cur)
        self._cur = []

    def _endPath(self):
        self._closePath()


def extract_glyph_polys(font: TTFont, glyph_name: str, target_upm: int = 1000) -> tuple[list[list[tuple[int, int]]], int]:
    """Extract normalized (target_upm) scaled integer polygons + advance width from a TTF glyph."""
    upm = font["head"].unitsPerEm
    scale = (target_upm / upm) * CLIP_SCALE
    gset = font.getGlyphSet()
    collector = PolygonCollectorPen(gset, steps=12)
    gset[glyph_name].draw(collector)

    polys: list[list[tuple[int, int]]] = []
    for c in collector.contours:
        pts = [(int(round(x * scale)), int(round(y * scale))) for x, y in c]
        if len(pts) >= 3 and abs(pyclipper.Area(pts)) > 10:
            polys.append(pts)

    adv = int(round(font["hmtx"][glyph_name][0] * (target_upm / upm)))
    return polys, adv


def normalize_polys(polys: list[list[tuple[int, int]]]) -> list[list[tuple[int, int]]]:
    """Run a clean Clipper UNION to canonicalize winding and eliminate overlaps/self-intersections."""
    if not polys:
        return []
    pc = pyclipper.Pyclipper()
    pc.AddPaths(polys, pyclipper.PT_SUBJECT, True)
    return pc.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)


def clip_op(subj, clip, op):
    pc = pyclipper.Pyclipper()
    if subj:
        pc.AddPaths(subj, pyclipper.PT_SUBJECT, True)
    if clip:
        pc.AddPaths(clip, pyclipper.PT_CLIP, True)
    return pc.Execute(op, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)


def offset_polys(polys, delta: float, miter_limit: float = 2.4):
    if not polys:
        return []
    pco = pyclipper.PyclipperOffset(miter_limit, 0.25 * CLIP_SCALE)
    pco.AddPaths(polys, pyclipper.JT_MITER, pyclipper.ET_CLOSEDPOLYGON)
    return pco.Execute(delta * CLIP_SCALE)


def translate_polys(polys, dx: float, dy: float):
    ix, iy = int(round(dx * CLIP_SCALE)), int(round(dy * CLIP_SCALE))
    return [[(x + ix, y + iy) for x, y in p] for p in polys]


def scale_translate_polys(polys, sx: float, sy: float, dx: float, dy: float):
    ix, iy = int(round(dx * CLIP_SCALE)), int(round(dy * CLIP_SCALE))
    return [[(int(round(x * sx)) + ix, int(round(y * sy)) + iy) for x, y in p] for p in polys]


def bbox_of(polys) -> tuple[float, float, float, float]:
    xs = [x / CLIP_SCALE for p in polys for x, _ in p]
    ys = [y / CLIP_SCALE for p in polys for _, y in p]
    if not xs:
        return 0.0, 0.0, 500.0, 700.0
    return min(xs), min(ys), max(xs), max(ys)


def make_star_poly(cx: float, cy: float, r_outer: float, r_inner: float) -> list[tuple[int, int]]:
    """4-point editorial clarity star ✦ (CCW positive area for Clipper subject)."""
    pts = []
    for k in range(8):
        ang = math.pi / 2 + k * (math.pi / 4)
        r = r_outer if k % 2 == 0 else r_inner
        pts.append((int(round((cx + r * math.cos(ang)) * CLIP_SCALE)),
                    int(round((cy + r * math.sin(ang)) * CLIP_SCALE))))
    if pyclipper.Area(pts) < 0:
        pts.reverse()
    return pts


def make_rect_poly(x0: float, y0: float, x1: float, y1: float) -> list[tuple[int, int]]:
    pts = [
        (int(round(x0 * CLIP_SCALE)), int(round(y0 * CLIP_SCALE))),
        (int(round(x1 * CLIP_SCALE)), int(round(y0 * CLIP_SCALE))),
        (int(round(x1 * CLIP_SCALE)), int(round(y1 * CLIP_SCALE))),
        (int(round(x0 * CLIP_SCALE)), int(round(y1 * CLIP_SCALE))),
    ]
    return pts


def make_chamfer_rect(x0: float, y0: float, x1: float, y1: float, c: float) -> list[tuple[int, int]]:
    pts = [
        (x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c),
        (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c),
    ]
    return [(int(round(x * CLIP_SCALE)), int(round(y * CLIP_SCALE))) for x, y in pts]


def polys_to_ttglyph(polys: list[list[tuple[int, int]]]):
    """Convert canonical Clipper polygons into a strictly valid TrueType glyph (CW outers, CCW holes)."""
    pen = TTGlyphPen(None)
    if not polys:
        return pen.glyph()

    # Build PolyTree via UNION so every contour has guaranteed exact IsHole flag
    pc = pyclipper.Pyclipper()
    pc.AddPaths(polys, pyclipper.PT_SUBJECT, True)
    tree = pc.Execute2(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)

    def emit_node(node):
        if node.Contour:
            pts = list(node.Contour)
            area = pyclipper.Area(pts)
            # TrueType Y-up: outer solid = CW (area < 0), inner hole = CCW (area > 0)
            if node.IsHole:
                if area < 0:
                    pts.reverse()
            else:
                if area > 0:
                    pts.reverse()
            # Clean downscale to integer font units & remove consecutive duplicates
            scaled = []
            for x, y in pts:
                pt = (int(round(x / CLIP_SCALE)), int(round(y / CLIP_SCALE)))
                if not scaled or pt != scaled[-1]:
                    scaled.append(pt)
            if len(scaled) >= 3 and scaled[-1] == scaled[0]:
                scaled.pop()
            if len(scaled) >= 3:
                pen.moveTo(scaled[0])
                for pt in scaled[1:]:
                    pen.lineTo(pt)
                pen.closePath()
        for child in node.Childs:
            emit_node(child)

    emit_node(tree)
    return pen.glyph()


# ================= 3 BESPOKE TRANSFORMATIONS =================

def transform_shadow(polys: list[list[tuple[int, int]]], adv: int) -> tuple[list, int]:
    """Variant 1: 1860s Russian Engraved Offset Shadow Serif + clarity star ✦."""
    g = normalize_polys(polys)
    if not g:
        return [], adv
    # Diagonal engraved drop shadow (+54 right, -50 down) separated by crisp 22-unit air channel
    shadow = translate_polys(g, 54, -50)
    gap_mask = offset_polys(g, 21, miter_limit=2.2)
    engraved_shadow = clip_op(shadow, gap_mask, pyclipper.CT_DIFFERENCE)
    combined = clip_op(g, engraved_shadow, pyclipper.CT_UNION)

    # Add subtle signature 4-point clarity star ✦ tucked cleanly near upper-right shoulder
    x0, y0, x1, y1 = bbox_of(g)
    star_cx = x1 + 42
    star_cy = max(y1 - 65, 600)
    star = [make_star_poly(star_cx, star_cy, 62, 18)]
    # Make sure star never collides with the letter or shadow
    star_clean = clip_op(star, offset_polys(combined, 16), pyclipper.CT_DIFFERENCE)
    if star_clean:
        combined = clip_op(combined, star_clean, pyclipper.CT_UNION)

    _, _, nx1, _ = bbox_of(combined)
    new_adv = max(adv + 75, int(round(nx1 + 45)))
    return combined, new_adv


def transform_inline(polys: list[list[tuple[int, int]]], adv: int) -> tuple[list, int]:
    """Variant 2: Folio / Art Deco Engraved Inline — crisp light channel carved inside thick strokes."""
    g = normalize_polys(polys)
    if not g:
        return [], adv
    # Carve a refined inline channel strictly inside strokes thicker than ~80 units
    # Hairlines & delicate serifs (<80u) stay 100% solid and unbroken!
    inner_cut = offset_polys(g, -40, miter_limit=2.0)
    if inner_cut:
        # Leave a thin decorative solid core inside ultra-wide blobs (>170u) or keep crisp open channel
        # Clean Folio inline: subtract inner_cut cleanly from g
        carved = clip_op(g, inner_cut, pyclipper.CT_DIFFERENCE)
        # Subtle editorial outer crispness + tiny star accent near top-right
        x0, y0, x1, y1 = bbox_of(g)
        star = [make_star_poly(x1 + 26, max(y1 - 58, 610), 48, 13)]
        star_clean = clip_op(star, offset_polys(g, 20), pyclipper.CT_DIFFERENCE)
        if star_clean:
            carved = clip_op(carved, star_clean, pyclipper.CT_UNION)
        _, _, nx1, _ = bbox_of(carved)
        return carved, max(adv + 48, int(round(nx1 + 38)))
    return g, adv


def transform_exlibris(polys: list[list[tuple[int, int]]], adv: int) -> tuple[list, int]:
    """Variant 3: Illuminated Bookplate Initials — uniform chamfered double frame + 4 corner stars ✦."""
    g = normalize_polys(polys)
    # Fixed square bookplate canvas: x in [30..910] (w=880), y in [-70..810] (h=880)
    x0, y0, x1, y1 = 30.0, -70.0, 910.0, 810.0
    cx_box = (x0 + x1) / 2.0
    cy_box = (y0 + y1) / 2.0

    # Outer chamfered frame (thickness 24)
    outer_ring = clip_op(
        [make_chamfer_rect(x0, y0, x1, y1, 56)],
        [make_chamfer_rect(x0 + 24, y0 + 24, x1 - 24, y1 - 24, 46)],
        pyclipper.CT_DIFFERENCE,
    )
    # Inner hairline frame (thickness 10, inset 48)
    inner_ring = clip_op(
        [make_chamfer_rect(x0 + 48, y0 + 48, x1 - 48, y1 - 48, 34)],
        [make_chamfer_rect(x0 + 58, y0 + 58, x1 - 58, y1 - 58, 29)],
        pyclipper.CT_DIFFERENCE,
    )
    frame = clip_op(outer_ring, inner_ring, pyclipper.CT_UNION)

    # 4 corner clarity stars ✦ placed cleanly on the 4 corners
    for sx, sy in [(x0 + 28, y0 + 28), (x1 - 28, y0 + 28), (x0 + 28, y1 - 28), (x1 - 28, y1 - 28)]:
        st = [make_star_poly(sx, sy, 36, 11)]
        frame = clip_op(frame, st, pyclipper.CT_UNION)

    # Top & bottom subtle center jewel ticks on the inner frame
    for tx, ty in [(cx_box, y1 - 53), (cx_box, y0 + 53)]:
        frame = clip_op(frame, [make_star_poly(tx, ty, 24, 8)], pyclipper.CT_UNION)

    if not g:
        return frame, 940

    # Fit letter cleanly inside the inner safe box (~580x580)
    gx0, gy0, gx1, gy1 = bbox_of(g)
    gw = max(1.0, gx1 - gx0)
    gh = max(1.0, gy1 - gy0)
    # Uniform optical scale based on cap height ~700 -> target ~540, clamped by max width 620
    s = min(540.0 / max(gh, 660.0), 610.0 / gw)
    scaled_w = gw * s
    scaled_h = gh * s
    dx = cx_box - (gx0 * s + scaled_w / 2.0)
    dy = cy_box - (gy0 * s + scaled_h / 2.0)
    letter = scale_translate_polys(g, s, s, dx, dy)

    combined = clip_op(frame, letter, pyclipper.CT_UNION)
    return combined, 940


def load_static_base(ttf_path: Path, weight: int | None = None) -> TTFont:
    f = TTFont(ttf_path)
    if "fvar" in f and weight is not None:
        f = instantiateVariableFont(f, {"wght": weight})
    return f


def build_font(base_ttf: Path, weight: int | None, family_name: str, transform_fn, out_woff2: Path):
    base = load_static_base(base_ttf, weight=weight)
    base_cmap = base.getBestCmap()

    upm = 1000
    glyph_order = [".notdef", "space"]
    glyphs = {}
    metrics = {}

    # Empty .notdef & space
    notdef_pen = TTGlyphPen(None)
    notdef_pen.moveTo((100, 0)); notdef_pen.lineTo((100, 700)); notdef_pen.lineTo((500, 700)); notdef_pen.lineTo((500, 0)); notdef_pen.closePath()
    glyphs[".notdef"] = notdef_pen.glyph()
    metrics[".notdef"] = (600, 100)

    glyphs["space"] = TTGlyphPen(None).glyph()
    metrics["space"] = (300, 0)

    cmap: dict[int, str] = {0x20: "space"}
    char_to_gname: dict[str, str] = {}

    for ch in UPPER_CHARS:
        cp = ord(ch)
        src_gname = base_cmap.get(cp)
        if not src_gname:
            continue
        gname = f"uni{cp:04X}"
        polys, adv = extract_glyph_polys(base, src_gname, target_upm=upm)
        new_polys, new_adv = transform_fn(polys, adv)
        ttg = polys_to_ttglyph(new_polys)
        glyph_order.append(gname)
        glyphs[gname] = ttg
        lsb = int(round(bbox_of(new_polys)[0])) if new_polys else 0
        metrics[gname] = (int(new_adv), lsb)
        cmap[cp] = gname
        char_to_gname[ch] = gname

    # Map lowercase codepoints to same uppercase initial glyph
    for lo, up in LOWER_TO_UPPER.items():
        if up in char_to_gname:
            cmap[ord(lo)] = char_to_gname[up]

    fb = FontBuilder(upm, isTTF=True)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=900, descent=-200)
    fb.setupNameTable({
        "familyName": family_name,
        "styleName": "Regular",
        "uniqueFontIdentifier": f"{family_name}-Regular-1.0",
        "fullName": family_name,
        "version": "Version 1.000",
        "psName": family_name.replace(" ", ""),
        "copyright": "Derived from SIL Open Font License base for Yasnaya Klassika",
    })
    fb.setupOS2(
        sTypoAscender=900,
        sTypoDescender=-200,
        usWinAscent=950,
        usWinDescent=220,
        sxHeight=520,
        sCapHeight=740,
    )
    fb.setupPost()

    tt = fb.font
    tt.flavor = "woff2"
    tt.save(out_woff2)
    print(f"BUILT {out_woff2.name:24s} | glyphs={len(glyph_order):3d} | size={out_woff2.stat().st_size/1024:.1f} KB")


def main():
    build_font(
        SRC_DIR / "PlayfairDisplay-Bold.ttf",
        weight=850,
        family_name="YasnayaShadow",
        transform_fn=transform_shadow,
        out_woff2=OUT_DIR / "YasnayaShadow.woff2",
    )
    build_font(
        SRC_DIR / "YesevaOne-Regular.ttf",
        weight=None,
        family_name="YasnayaInline",
        transform_fn=transform_inline,
        out_woff2=OUT_DIR / "YasnayaInline.woff2",
    )
    build_font(
        SRC_DIR / "CormorantGaramond-Bold.ttf",
        weight=700,
        family_name="YasnayaExlibris",
        transform_fn=transform_exlibris,
        out_woff2=OUT_DIR / "YasnayaExlibris.woff2",
    )


if __name__ == "__main__":
    main()
