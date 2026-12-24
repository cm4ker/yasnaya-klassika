/* Ясная классика — Portal SPA, Live Text Alchemy Animation & Clean Book Reader */

const STYLES = [
  { key: 'original', label: 'Оригинал',  group: 'lit' },
  { key: 'gentle',   label: 'Бережная',  group: 'lit' },
  { key: 'modern',   label: 'Ясный',     group: 'lit' },
  { key: 'patsan',   label: 'Пацанский', group: 'fun' },
  { key: 'corp',     label: 'Корп IT',   group: 'fun' },
  { key: 'zoomer',   label: 'Зумерский', group: 'fun' },
];
const FUN_KEYS = new Set(['patsan', 'corp', 'zoomer']);
const STYLE_MAP = new Map(STYLES.map(s => [s.key, s]));

// Crisp minimalist 16x16 stroke SVG icons for each reading mode (100% CSP-safe inline markup)
const STYLE_ICONS = new Map([
  ['original', '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M13.5 2.5C9.9 2.5 6.8 4.4 5 7.6L3.2 12.8l5.2-1.8c3.2-1.8 5.1-5 5.1-8.5z"/><path d="M2.4 13.6l4.2-4.2"/></svg>'],
  ['gentle',   '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.2 3.8h3.6c1.2 0 2.2.8 2.2 2v6.8c0-.9-.9-1.5-2-1.5H2.2V3.8z"/><path d="M13.8 3.8h-3.6c-1.2 0-2.2.8-2.2 2v6.8c0-.9.9-1.5 2-1.5h3.8V3.8z"/></svg>'],
  ['modern',   '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.8L9.5 6.5 14.2 8 9.5 9.5 8 14.2 6.5 9.5 1.8 8 6.5 6.5 8 1.8z"/></svg>'],
  ['patsan',   '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8.5 1.8C10 3.7 12.2 5.9 12.2 9a4.2 4.2 0 1 1-8.4 0c0-1.6.7-3 1.7-4.1.1 1 .7 1.7 1.4 1.9-.1-1.8.6-3.6 1.6-5z"/></svg>'],
  ['corp',     '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.8 4.6l3.4 3.4-3.4 3.4"/><path d="M8 11.4h5.2"/></svg>'],
  ['zoomer',   '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M9.1 1.8L3.4 9h4.1l-.7 5.2L12.6 7H8.5l.6-5.2z"/></svg>'],
]);

function renderModeSwitcherHtml({ id, attrName, activeKey, hero = false, withHotkeyTitles = false }) {
  const lit = STYLES.filter(s => s.group === 'lit');
  const fun = STYLES.filter(s => s.group === 'fun');
  const renderBtn = (s, idx) => {
    const isAct = activeKey === s.key;
    const ico = STYLE_ICONS.get(s.key) || '';
    const titleAttr = withHotkeyTitles ? ` title="${esc(s.label)} (${idx + 1})"` : '';
    return `<button type="button" role="tab" aria-selected="${isAct ? 'true' : 'false'}" class="mode-btn ${s.group === 'fun' ? 'fun' : ''} ${isAct ? 'active' : ''}" data-${attrName}="${esc(s.key)}"${titleAttr}><span class="mode-ico">${ico}</span><span class="mode-lbl">${esc(s.label)}</span></button>`;
  };
  return `
    <div class="mode-switcher ${hero ? 'mode-switcher--hero' : ''}" id="${esc(id)}">
      <div class="mode-slider" aria-hidden="true"></div>
      ${lit.map((s, i) => renderBtn(s, i)).join('')}
      <span class="mode-sep" aria-hidden="true"></span>
      ${fun.map((s, i) => renderBtn(s, lit.length + i)).join('')}
    </div>
  `;
}

function syncModeSlider(switcherOrId, instant = false) {
  const el = typeof switcherOrId === 'string' ? document.getElementById(switcherOrId) : switcherOrId;
  if (!el) return;
  const slider = el.querySelector('.mode-slider');
  const active = el.querySelector('.mode-btn.active');
  if (!slider || !active) return;

  const key = active.dataset.hstyle || active.dataset.rmode || '';
  const isFun = FUN_KEYS.has(key);
  if (instant) slider.classList.add('no-anim');
  slider.classList.toggle('is-fun', isFun);
  slider.style.width = `${active.offsetWidth}px`;
  slider.style.transform = `translateX(${active.offsetLeft}px)`;
  slider.classList.add('is-ready');
  if (instant) {
    void slider.offsetWidth;
    slider.classList.remove('no-anim');
  }
}

function syncAllModeSliders(instant = false) {
  document.querySelectorAll('.mode-switcher').forEach(el => syncModeSlider(el, instant));
}

const THEMES = [
  { key: 'dark',  label: 'Бархат', icon: '☾' },
  { key: 'paper', label: 'Бумага', icon: '☀' },
  { key: 'sepia', label: 'Сепия',  icon: '◑' },
];

const XRAY_TYPE_LABELS = new Map([
  ['person',     'Персонаж'],
  ['character',  'Персонаж'],
  ['historical', 'История'],
  ['concept',    'Понятие'],
  ['location',   'Место'],
  ['place',      'Место'],
  ['event',      'Событие'],
  ['object',     'Предмет'],
]);

const IMG_URL_RE = /^\/static\/img\/[A-Za-z0-9._-]+$/;
// Single-cell ASCII cipher symbols + JetBrains Mono Cyrillic letters (identical monospace width -> zero jitter)
const CIPHER_SYMBOLS = '#?$%&@*+=~/!';
const CIPHER_LETTERS_LOWER = 'абвгдежзиклмнопрстуфхцчшщэюя';
const CIPHER_LETTERS_UPPER = 'АБВГДЕЖЗИКЛМНОПРСТУФХЦЧШЩЭЮЯ';
const WORD_TOKEN_RE = /[A-Za-zА-Яа-яЁё0-9]+|[^\sA-Za-zА-Яа-яЁё0-9]+|\s+/g;
const PRESERVE_CHAR_RE = /[\s.,;:—–\-«»„“"()…]/;

const HERO_DEMOS = [
  {
    id: 'pushkin',
    label: 'Пушкин · Пиковая дама',
    variants: {
      original: 'Германн сошел с ума. Он сидит в Обуховской больнице в 17 нумере, не отвечает ни на какие вопросы, и бормочет необыкновенно скоро: — Тройка, семерка, туз! Тройка, семерка, дама!..',
      gentle:   'Германн сошёл с ума. Он сидит в Обуховской больнице, в семнадцатой палате, не отвечает ни на какие вопросы и необыкновенно быстро бормочет: «Тройка, семёрка, туз! Тройка, семёрка, дама!..»',
      modern:   'Германн лишился рассудка. Теперь он в Обуховской больнице, в семнадцатой палате. На вопросы он не отвечает — лишь быстро и монотонно бормочет: «Тройка, семёрка, туз! Тройка, семёрка, дама!..»',
      patsan:   'Германн окончательно поехал кукухой. Торчит в Обуховской, в семнадцатой палате, на любые предъявы молчит, только бормочет под нос с бешеной скоростью: «Тройка, семёрка, туз! Тройка, семёрка, дама!..» Сука, в хлам разложился.',
      corp:     'Германн перешёл в статус полной ментальной недееспособности. На данный момент объект локализован в Обуховской больнице (слот №17), коммуникация отсутствует, наблюдается цикличный речевой баг с высокой скоростью вывода: «Тройка, семёрка, туз! Тройка, семёрка, дама!..»',
      zoomer:   'Германн буквально словил жёсткий психоз. Сидит в Обуховской в 17-й палате, полный игнор на любые вопросы, просто зациклился на одном и том же треке: «Тройка, семёрка, туз! Тройка, семёрка, дама!..» Рил, чел просто удалился из реальности.',
    },
  },
  {
    id: 'tolstoy',
    label: 'Толстой · Война и мир',
    variants: {
      original: '— Eh bien, mon prince. Gênes et Lucques ne sont plus que des apanages, des поместья, de la famille Buonaparte. Non, je vous préviens, que si vous ne me dites pas, que nous avons la guerre…',
      gentle:   '— Ну что ж, князь. Генуя и Лукка теперь не больше чем уделы, поместья фамилии Бонапарте. Нет, предупреждаю вас: если вы мне не скажете, что у нас война, если ещё позволите себе прикрывать зверства этого Антихриста…',
      modern:   '— Ну что ж, князь. Генуя и Лукка теперь просто частные владения семьи Бонапарте. Предупреждаю сразу: если вы не признаете, что у нас война, и снова начнёте оправдывать этого Антихриста — я вас больше не знаю.',
      patsan:   '— Ну всё, князь, приехали. Генуя с Луккой — теперь тупо семейные угодья клана Бонапарте. Предупреждаю по-человечески: если сейчас не скажешь, что у нас война, и опять начнёшь отмазывать этого Антихриста — всё, мы больше не кореша.',
      corp:     '— Ну что ж, князь, фиксируем статус: Генуя и Лукка — это теперь дочерние активы в семейном портфеле Бонапарте. Проговариваю на берегу: если вы не подтвердите вход в военный сценарий, наш нетворкинг прекращается.',
      zoomer:   '— Ну что, князь, вот и новый лор: Генуя и Лукка теперь буквально семейные дачи клана Бонапарте. Сразу ставлю ред флаг: если продолжишь отбеливать всю эту дичь Антихриста — всё, мы в анфоллове.',
    },
  },
  {
    id: 'marcus',
    label: 'Марк Аврелий · Наедине с собой',
    variants: {
      original: 'Поутру следует сказать себе: «Сегодня мне придется столкнуться с людьми навязчивыми, неблагодарными, заносчивыми, коварными, завистливыми, неуживчивыми. Всеми этими свойствами они обязаны незнанию добра и зла…»',
      gentle:   'Утром следует сказать себе: «Сегодня мне придётся столкнуться с людьми навязчивыми, неблагодарными, заносчивыми, коварными, завистливыми, неуживчивыми. Все эти свойства в них — от незнания добра и зла…»',
      modern:   'Утром скажи себе: «Сегодня мне встретятся люди навязчивые, неблагодарные, высокомерные, коварные, завистливые и неуживчивые. Они таковы лишь потому, что не знают, в чём подлинное добро и зло…»',
      patsan:   'С утра сам себе расклад дай: «Сегодня по-любому нарвусь на липучих, неблагодарных, борзых, скользких, завистливых и напрочь неуживчивых типов. Но вся эта херня в них — чисто оттого, что они не рубят, где добро, а где зло…»',
      corp:     'На утреннем дейли с самим собой зафиксируй вводные: «Сегодня в календаре неизбежны касания со сложными контрагентами — навязчивыми, неблагодарными, высокомерными и неспособными к командной работе. Этот антипаттерн вызван отсутствием метрик добра и зла…»',
      zoomer:   'С утра сразу проговори себе: «Сегодня сто процентов пересекусь с навязчивыми, неблагодарными, высокомерными, скользкими и наглухо неуживчивыми людьми. Весь этот набор ред флагов у них чисто от незнания базы — где добро, а где зло…»',
    },
  },
];

/* ================= SECURITY & SANITIZATION HELPERS ================= */
function validMode(m, fallback = 'modern') {
  return (typeof m === 'string' && STYLE_MAP.has(m)) ? m : fallback;
}

const esc = s => String(s ?? '')
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;')
  .replace(/'/g, '&#39;');

const escWithBr = s => esc(s).replace(/\n/g, '<br>');

function prefersReducedMotion() {
  return Boolean(typeof window !== 'undefined' && window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
}

function cancelRafPool(pool) {
  for (const id of pool) cancelAnimationFrame(id);
  pool.clear();
}

function easeInOutCubic(t) {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function easeOutQuad(t) {
  return 1 - (1 - t) * (1 - t);
}

/**
 * Deterministic calm cipher substitution mixing symbols (#?$%&@*+=~/!) with
 * matching-case monospace letters. Preserves whitespace and punctuation for zero jitter.
 */
function maskToCipher(str, tick, seed, baseOffset) {
  const symLen = CIPHER_SYMBOLS.length;
  const letLen = CIPHER_LETTERS_LOWER.length;
  let out = '';
  for (let i = 0; i < str.length; i++) {
    const ch = str[i];
    if (PRESERVE_CHAR_RE.test(ch)) {
      out += ch;
      continue;
    }
    const pos = baseOffset + i;
    // Per-character phase offset makes glyphs ripple organically at ~6-8 flips/sec instead of vibrating
    const step = (tick + ((pos * 5) & 7)) >> 1;
    const h = Math.abs(pos * 31 + step * 13 + seed * 7);
    if ((h % 11) < 6) {
      out += CIPHER_SYMBOLS[(h * 3 + step) % symLen];
    } else {
      const isUp = ch !== ch.toLocaleLowerCase('ru-RU') && ch === ch.toLocaleUpperCase('ru-RU');
      const pool = isUp ? CIPHER_LETTERS_UPPER : CIPHER_LETTERS_LOWER;
      out += pool[(h * 5 + pos) % letLen];
    }
  }
  return out;
}

/**
 * Word-level LCS alignment so unchanged words remain rock-solid anchors while only
 * changed phrases go through the cipher (#?$%&@*) transmutation wave.
 */
function buildMorphPlan(oldText, newText) {
  const oldStr = String(oldText ?? '');
  const newStr = String(newText ?? '');

  if (oldStr === newStr) {
    return [{ type: 'same', text: newStr, startP: 0, endP: 1, offset: 0 }];
  }

  const a = oldStr.match(WORD_TOKEN_RE) || [];
  const b = newStr.match(WORD_TOKEN_RE) || [];
  let rawSegs = [];

  if (a.length && b.length && a.length * b.length <= 65000) {
    const m = a.length;
    const n = b.length;
    const stride = n + 1;
    const dp = new Uint16Array((m + 1) * stride);

    for (let i = m - 1; i >= 0; i--) {
      const row = i * stride;
      const nextRow = (i + 1) * stride;
      for (let j = n - 1; j >= 0; j--) {
        if (a[i] === b[j]) {
          dp[row + j] = dp[nextRow + j + 1] + 1;
        } else {
          const down = dp[nextRow + j];
          const right = dp[row + j + 1];
          dp[row + j] = down >= right ? down : right;
        }
      }
    }

    let i = 0;
    let j = 0;
    let oldBuf = '';
    let newBuf = '';
    let sameBuf = '';
    const flushDiff = () => {
      if (oldBuf || newBuf) {
        rawSegs.push({ type: 'diff', oldText: oldBuf, newText: newBuf });
        oldBuf = '';
        newBuf = '';
      }
    };
    const flushSame = () => {
      if (sameBuf) {
        rawSegs.push({ type: 'same', text: sameBuf });
        sameBuf = '';
      }
    };

    while (i < m && j < n) {
      if (a[i] === b[j]) {
        flushDiff();
        sameBuf += a[i];
        i++;
        j++;
      } else if (dp[(i + 1) * stride + j] >= dp[i * stride + (j + 1)]) {
        flushSame();
        oldBuf += a[i];
        i++;
      } else {
        flushSame();
        newBuf += b[j];
        j++;
      }
    }
    while (i < m) {
      flushSame();
      oldBuf += a[i++];
    }
    while (j < n) {
      flushSame();
      newBuf += b[j++];
    }
    flushSame();
    flushDiff();
  } else {
    rawSegs = [{ type: 'diff', oldText: oldStr, newText: newStr }];
  }

  // Absorb tiny punctuation/whitespace/preposition islands between diffs into one fluid diff hunk
  const isMeaningfulAnchor = txt => {
    const words = txt.match(/[A-Za-zА-Яа-яЁё0-9]+/g) || [];
    if (words.length >= 2) return true;
    return words.length === 1 && words[0].length >= 4;
  };

  const merged = [];
  for (const seg of rawSegs) {
    if (seg.type === 'same' && !isMeaningfulAnchor(seg.text)) {
      const prev = merged[merged.length - 1];
      if (prev && prev.type === 'diff') {
        prev.oldText += seg.text;
        prev.newText += seg.text;
      } else {
        merged.push({ type: 'diff', oldText: seg.text, newText: seg.text });
      }
      continue;
    }
    if (seg.type === 'diff') {
      const prev = merged[merged.length - 1];
      if (prev && prev.type === 'diff') {
        prev.oldText += seg.oldText;
        prev.newText += seg.newText;
        continue;
      }
    }
    merged.push(seg);
  }

  // If almost nothing matches (<14% of target chars), run a single unified base diff
  const sameChars = merged.reduce((acc, s) => acc + (s.type === 'same' ? s.text.length : 0), 0);
  const totalTarget = Math.max(1, newStr.length);
  const baseSegs = (sameChars / totalTarget < 0.14 && merged.length > 1)
    ? [{ type: 'diff', oldText: oldStr, newText: newStr }]
    : merged;

  // Split long diff hunks at word boundaries into paired ~26-char phrase waves so a sleek
  // focused cipher band (#?$%&@*) glides across the paragraph instead of masking the whole text at once
  const splitIntoWords = s => s.match(/\S+\s*|\s+/g) || [];
  const partitionWords = (words, parts) => {
    const out = [];
    const totalChars = words.reduce((acc, w) => acc + w.length, 0) || 1;
    let wi = 0;
    let accChars = 0;
    for (let pIdx = 0; pIdx < parts; pIdx++) {
      if (pIdx === parts - 1) {
        out.push(words.slice(wi).join(''));
        break;
      }
      const targetChars = ((pIdx + 1) / parts) * totalChars;
      let buf = '';
      while (wi < words.length) {
        const w = words[wi];
        if (buf && accChars + w.length * 0.5 > targetChars && (words.length - wi) >= (parts - pIdx)) {
          break;
        }
        buf += w;
        accChars += w.length;
        wi++;
        if (accChars >= targetChars) break;
      }
      out.push(buf);
    }
    return out;
  };

  const finalSegs = [];
  for (const seg of baseSegs) {
    if (seg.type !== 'diff') {
      finalSegs.push(seg);
      continue;
    }
    const maxL = Math.max(seg.oldText.length, seg.newText.length);
    if (maxL <= 42 || !seg.oldText || !seg.newText) {
      finalSegs.push(seg);
      continue;
    }
    const ow = splitIntoWords(seg.oldText);
    const nw = splitIntoWords(seg.newText);
    const k = Math.min(Math.max(2, Math.round(maxL / 28)), Math.max(1, Math.min(ow.length, nw.length)));
    if (k <= 1) {
      finalSegs.push(seg);
      continue;
    }
    const oParts = partitionWords(ow, k);
    const nParts = partitionWords(nw, k);
    for (let pi = 0; pi < k; pi++) {
      if (oParts[pi] || nParts[pi]) {
        finalSegs.push({ type: 'diff', oldText: oParts[pi] || '', newText: nParts[pi] || '' });
      }
    }
  }

  // Assign staggered overlapping left-to-right timeline windows for a focused gliding cipher wave
  const weights = finalSegs.map(s =>
    s.type === 'same'
      ? Math.max(4, s.text.length * 0.4)
      : Math.max(14, Math.max(s.oldText.length, s.newText.length))
  );
  const totalW = weights.reduce((x, y) => x + y, 0) || 1;
  const spanBoost = finalSegs.length === 1 ? 1.0 : (finalSegs.length <= 3 ? 0.38 : 0.26);
  let cursorW = 0;
  let charOffset = 0;

  return finalSegs.map((seg, idx) => {
    const w = weights[idx];
    const normStart = cursorW / totalW;
    const normEnd = (cursorW + w) / totalW;
    cursorW += w;

    let startP;
    let endP;
    if (finalSegs.length === 1) {
      startP = 0;
      endP = 1;
    } else {
      startP = normStart * (1 - spanBoost);
      endP = Math.min(1, startP + spanBoost + (normEnd - normStart) * (1 - spanBoost));
    }

    const res = { ...seg, startP, endP, offset: charOffset };
    charOffset += seg.type === 'same' ? seg.text.length : Math.max(seg.oldText.length, seg.newText.length);
    return res;
  });
}

/**
 * Pure frame builder for thoughtful, zero-shake letter-by-letter cipher transmutation.
 * - Unchanged words stay rock-steady anchors (gentle passing glow, zero shift).
 * - Changed hunks run a 2-phase sweep:
 *     Phase 1 (0..0.36): old letters encrypt left-to-right into fixed-width monospace #?$%&@*+=~
 *     Phase 2 (0.36..1): single clean swap while masked -> decode left-to-right into crisp target letters
 * - Zero inline style attributes; every character escaped via escWithBr().
 */
function renderMorphPlanFrameHtml(plan, progress, opts = {}) {
  const { isFun = false, tick = 0, seed = 1 } = opts;
  const p = Math.max(0, Math.min(1, progress));
  const cipherCls = isFun ? 'glyph-cipher glyph-cipher-fun' : 'glyph-cipher';
  const lockCls = isFun ? 'glyph-lock glyph-lock-fun' : 'glyph-lock';
  const anchorCls = isFun ? 'glyph-anchor glyph-anchor-fun' : 'glyph-anchor';

  const ENCRYPT_SPLIT = 0.36;
  const LOCK_TAIL = 4;
  let html = '';

  for (const seg of plan) {
    const span = Math.max(0.001, seg.endP - seg.startP);
    const local = (p - seg.startP) / span;

    if (seg.type === 'same') {
      if (local > 0.15 && local < 0.72) {
        html += `<span class="${anchorCls}">${escWithBr(seg.text)}</span>`;
      } else {
        html += escWithBr(seg.text);
      }
      continue;
    }

    const oldS = seg.oldText;
    const newS = seg.newText;

    if (local <= 0) {
      if (oldS) html += escWithBr(oldS);
      continue;
    }
    if (local >= 1) {
      if (newS) html += escWithBr(newS);
      continue;
    }

    // Pure insertion: grow cipher symbols then decode cleanly
    if (!oldS) {
      const revealP = easeOutQuad(Math.min(1, local / 0.32));
      const visLen = Math.ceil(revealP * newS.length);
      const decP = local <= 0.24 ? 0 : easeOutQuad((local - 0.24) / 0.76);
      const decFront = Math.floor(decP * (newS.length + LOCK_TAIL));
      const settledEnd = Math.max(0, Math.min(visLen, decFront - LOCK_TAIL));
      const lockEnd = Math.max(settledEnd, Math.min(visLen, decFront));

      if (settledEnd > 0) html += escWithBr(newS.slice(0, settledEnd));
      if (lockEnd > settledEnd) html += `<span class="${lockCls}">${escWithBr(newS.slice(settledEnd, lockEnd))}</span>`;
      if (visLen > lockEnd) {
        const masked = maskToCipher(newS.slice(lockEnd, visLen), tick, seed, seg.offset + lockEnd);
        html += `<span class="${cipherCls}">${escWithBr(masked)}</span>`;
      }
      continue;
    }

    // Pure deletion: encrypt into cipher symbols then retract cleanly
    if (!newS) {
      if (local < 0.5) {
        const encFront = Math.ceil(easeOutQuad(local / 0.5) * oldS.length);
        const masked = maskToCipher(oldS.slice(0, encFront), tick, seed, seg.offset);
        html += `<span class="${cipherCls}">${escWithBr(masked)}</span>`;
        if (encFront < oldS.length) html += `<span class="glyph-old">${escWithBr(oldS.slice(encFront))}</span>`;
      } else {
        const keepLen = Math.max(0, Math.floor((1 - (local - 0.5) / 0.5) * oldS.length));
        if (keepLen > 0) {
          const masked = maskToCipher(oldS.slice(0, keepLen), tick, seed, seg.offset);
          html += `<span class="${cipherCls}">${escWithBr(masked)}</span>`;
        }
      }
      continue;
    }

    // Standard replacement: Phase 1 (encrypt oldText) -> Phase 2 (decode newText)
    if (local < ENCRYPT_SPLIT) {
      const encP = easeOutQuad(local / ENCRYPT_SPLIT);
      const encFront = Math.ceil(encP * oldS.length);
      if (encFront > 0) {
        const masked = maskToCipher(oldS.slice(0, encFront), tick, seed, seg.offset);
        html += `<span class="${cipherCls}">${escWithBr(masked)}</span>`;
      }
      if (encFront < oldS.length) {
        html += `<span class="glyph-old">${escWithBr(oldS.slice(encFront))}</span>`;
      }
    } else {
      const decP = easeOutQuad((local - ENCRYPT_SPLIT) / (1 - ENCRYPT_SPLIT));
      const decFront = Math.floor(decP * (newS.length + LOCK_TAIL));
      const settledEnd = Math.max(0, Math.min(newS.length, decFront - LOCK_TAIL));
      const lockEnd = Math.max(settledEnd, Math.min(newS.length, decFront));

      if (settledEnd > 0) html += escWithBr(newS.slice(0, settledEnd));
      if (lockEnd > settledEnd) html += `<span class="${lockCls}">${escWithBr(newS.slice(settledEnd, lockEnd))}</span>`;
      if (lockEnd < newS.length) {
        const masked = maskToCipher(newS.slice(lockEnd), tick, seed, seg.offset + lockEnd);
        html += `<span class="${cipherCls}">${escWithBr(masked)}</span>`;
      }
    }
  }

  return html;
}

/**
 * 60fps requestAnimationFrame letter-by-letter cipher transmutation wave.
 * Locks container min-height during morph to eliminate vertical bounce, switches typography
 * at the masked midpoint (onMidpoint) so font changes never snap, and restores exact DOM via onComplete.
 */
function morphTextByLetters(el, oldText, newText, opts = {}) {
  const {
    durationMs = 880,
    delayMs = 0,
    isFun = false,
    dropcap = false,
    lockMinHeight = 0,
    rafPool = null,
    isCancelled = () => false,
    onMidpoint = null,
    onComplete = null,
  } = opts;

  const unlockHeight = () => {
    if (el && lockMinHeight > 0) el.style.minHeight = '';
  };

  const finish = () => {
    if (isCancelled() || !el || !el.isConnected) return;
    unlockHeight();
    if (onComplete) {
      onComplete();
    } else {
      el.innerHTML = escWithBr(newText);
    }
  };

  if (!el || prefersReducedMotion() || (oldText === newText && !delayMs)) {
    if (onMidpoint) onMidpoint();
    finish();
    return;
  }

  // Keep floated YasnayaInline dropcap continuously mounted from Frame 0 (morphs FIRST at 0..22%, zero end-pop!)
  const hasDc = Boolean(dropcap && /^[A-Za-zА-Яа-яЁё]/.test(newText));
  const oldHasLetter = /^[A-Za-zА-Яа-яЁё]/.test(oldText);
  const oldDc = oldHasLetter ? oldText.slice(0, 1) : '';
  const newDc = hasDc ? newText.slice(0, 1) : '';
  const rawBodyOld = hasDc ? (oldHasLetter ? oldText.slice(1) : oldText) : oldText;
  const rawBodyNew = hasDc ? newText.slice(1) : newText;
  const oldStandalone = hasDc && oldHasLetter && /^[ \t\u00A0]+/.test(rawBodyOld);
  const newStandalone = hasDc && /^[ \t\u00A0]+/.test(rawBodyNew);
  const bodyOld = oldStandalone ? rawBodyOld.replace(/^[ \t\u00A0]+/, '') : rawBodyOld;
  const bodyNew = newStandalone ? rawBodyNew.replace(/^[ \t\u00A0]+/, '') : rawBodyNew;

  const plan = buildMorphPlan(bodyOld, bodyNew);
  const seed = (Math.floor(Math.random() * 997) + 1) | 0;
  const startWall = performance.now() + delayMs;
  let midpointFired = false;

  const renderDropcapHtml = (easedP, tick) => {
    if (!hasDc) return '';
    let ch = newDc;
    if (oldDc && oldDc !== newDc) {
      if (easedP < 0.04) {
        ch = oldDc;
      } else if (easedP < 0.22) {
        const pool = CIPHER_LETTERS_UPPER;
        ch = pool[Math.abs(tick * 5 + seed * 7) % pool.length];
      }
    }
    const colorCls = easedP >= 0.14 ? (isFun ? ' dc-to-fun' : ' dc-to-lit') : '';
    const isStand = easedP >= 0.14 ? newStandalone : oldStandalone;
    const standCls = isStand ? ' dc-standalone' : '';
    const spHtml = isStand ? '<span class="dropcap-sp"> </span>' : '';
    return `<span class="dropcap-glyph${colorCls}${standCls}">${esc(ch)}</span>${spHtml}`;
  };

  if (lockMinHeight > 0) {
    el.style.minHeight = `${Math.ceil(lockMinHeight)}px`;
  }

  // Synchronous frame-0 seed prevents any 1-frame flash of target text before the wave starts
  if (delayMs > 0) {
    el.innerHTML = renderDropcapHtml(0, 0) + (bodyOld ? escWithBr(bodyOld) : '');
  } else {
    el.innerHTML = renderDropcapHtml(0.015, 0) + renderMorphPlanFrameHtml(plan, 0.015, { isFun, tick: 0, seed });
  }

  let rafId = 0;
  let lastRenderKey = '';
  const step = now => {
    if (rafPool) rafPool.delete(rafId);
    if (isCancelled() || !el.isConnected) {
      unlockHeight();
      return;
    }

    const elapsed = now - startWall;
    if (elapsed < 0) {
      rafId = requestAnimationFrame(step);
      if (rafPool) rafPool.add(rafId);
      return;
    }

    const rawP = Math.min(1, elapsed / Math.max(1, durationMs));
    if (rawP >= 1) {
      if (!midpointFired && onMidpoint) {
        midpointFired = true;
        onMidpoint();
      }
      finish();
      return;
    }

    const easedP = 0.58 * rawP + 0.42 * easeInOutCubic(rawP);
    if (!midpointFired && easedP >= 0.45) {
      midpointFired = true;
      if (onMidpoint) onMidpoint();
    }

    // Calm ~78ms glyph cadence keeps symbols readable and prevents frantic vibration
    const tick = Math.floor(now / 78);
    const frameHtml = renderDropcapHtml(easedP, tick) + renderMorphPlanFrameHtml(plan, easedP, { isFun, tick, seed });
    if (frameHtml !== lastRenderKey) {
      el.innerHTML = frameHtml;
      lastRenderKey = frameHtml;
    }

    rafId = requestAnimationFrame(step);
    if (rafPool) rafPool.add(rafId);
  };

  rafId = requestAnimationFrame(step);
  if (rafPool) rafPool.add(rafId);
}

function safeImgUrl(url) {
  if (typeof url !== 'string') return '';
  const trimmed = url.trim();
  if (!IMG_URL_RE.test(trimmed) || trimmed.includes('..')) return '';
  return trimmed;
}

function normRu(s) {
  return String(s ?? '').toLocaleLowerCase('ru-RU').replace(/ё/g, 'е');
}

function formatXrayType(raw) {
  const key = String(raw ?? '').trim().toLowerCase();
  return XRAY_TYPE_LABELS.get(key) || String(raw ?? '');
}

function buildBookHash(bookId, chapterId = null) {
  const b = encodeURIComponent(String(bookId));
  return chapterId ? `#/book/${b}/${encodeURIComponent(String(chapterId))}` : `#/book/${b}`;
}

function parseHashRoute(hash) {
  const h = String(hash || '').trim();
  const m = h.match(/^#\/book\/([^/?#]+)(?:\/([^/?#]+))?$/);
  if (!m) return { view: 'home' };
  try {
    return {
      view: 'book',
      bookId: decodeURIComponent(m[1]),
      chapterId: m[2] ? decodeURIComponent(m[2]) : null,
    };
  } catch {
    return { view: 'home' };
  }
}

const state = {
  books: [],
  view: 'home', // 'home' | 'reader'
  routeKey: '',
  themeIdx: 0,
  fontSize: Math.min(25, Math.max(15, Number(localStorage.getItem('yk_font_size')) || 19)),
  // Hero alchemy state
  heroDemoIdx: 0,
  heroStyle: 'original',
  heroAuto: true,
  heroTimer: null,
  heroCurrentText: HERO_DEMOS[0].variants.original,
  heroMorphRunId: 0,
  heroRafs: new Set(),
  // Reader state
  book: null,
  chapter: null,
  mode: validMode(localStorage.getItem('yk_mode'), 'modern'),
  showFootnotes: true,
  expandedParaId: null,
  openFootnoteKey: null, // `${paraId}:${idx}`
  activeEntityId: null,
  morphAnim: false,
  morphToFun: false,
  readerMorphRunId: 0,
  readerRafs: new Set(),
  renderedParaMap: new Map(),
  // Search & scroll tracking
  searchSeq: 0,
  lastScrollY: 0,
  lastSavedPct: -1,
};

function toast(msg) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.remove('show'), 2500);
}

const IS_STATIC_MODE = Boolean(
  typeof document !== 'undefined' && document.querySelector('meta[name="yk-static"]')
);
const LS_PROGRESS_KEY = 'yk_progress_v1';
const LS_BOOKMARKS_KEY = 'yk_bookmarks_v1';
const staticCache = {
  catalogPromise: null,
  catalog: null,
  chapters: new Map(),
  searchPromise: null,
  searchChunks: null,
};

function lsReadJson(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? parsed : fallback;
  } catch {
    return fallback;
  }
}

function lsWriteJson(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage quota errors in private browsing
  }
}

async function loadStaticCatalog() {
  if (staticCache.catalog) return staticCache.catalog;
  if (!staticCache.catalogPromise) {
    staticCache.catalogPromise = fetch('/data/books.json').then(res => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json();
    }).then(data => {
      staticCache.catalog = data;
      return data;
    });
  }
  return staticCache.catalogPromise;
}

async function loadStaticSearchIndex() {
  if (staticCache.searchChunks) return staticCache.searchChunks;
  if (!staticCache.searchPromise) {
    staticCache.searchPromise = fetch('/data/search/manifest.json')
      .then(res => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then(async manifest => {
        const shards = Array.isArray(manifest.shards) ? manifest.shards : [];
        const loaded = await Promise.all(
          shards.map(name =>
            fetch(`/data/search/${encodeURIComponent(name)}`).then(r => (r.ok ? r.json() : []))
          )
        );
        staticCache.searchChunks = loaded.flat();
        return staticCache.searchChunks;
      });
  }
  return staticCache.searchPromise;
}

async function staticApi(url, opts = {}) {
  const method = String(opts.method || 'GET').toUpperCase();
  const parsed = new URL(url, window.location.origin);
  const path = parsed.pathname;

  if (path === '/api/books' && method === 'GET') {
    const cat = await loadStaticCatalog();
    const progMap = lsReadJson(LS_PROGRESS_KEY, {});
    const books = (cat.books || []).map(b => {
      const rp = progMap[b.id];
      return {
        ...b,
        last_chapter_id: rp?.chapter_id || null,
        last_style_mode: rp?.style_mode || null,
        last_scroll_pct: typeof rp?.scroll_pct === 'number' ? rp.scroll_pct : null,
      };
    });
    return { books };
  }

  const chMatch = path.match(/^\/api\/books\/([^/]+)\/chapters\/([^/]+)$/);
  if (chMatch && method === 'GET') {
    const bid = decodeURIComponent(chMatch[1]);
    const cid = decodeURIComponent(chMatch[2]);
    const key = `${bid}/${cid}`;
    if (staticCache.chapters.has(key)) return staticCache.chapters.get(key);
    const res = await fetch(`/data/chapters/${encodeURIComponent(bid)}/${encodeURIComponent(cid)}.json`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const payload = await res.json();
    staticCache.chapters.set(key, payload);
    return payload;
  }

  const bookMatch = path.match(/^\/api\/books\/([^/]+)$/);
  if (bookMatch && method === 'GET') {
    const bid = decodeURIComponent(bookMatch[1]);
    const cat = await loadStaticCatalog();
    const found = (cat.books || []).find(b => b.id === bid);
    if (!found) throw new Error('HTTP 404');
    const progMap = lsReadJson(LS_PROGRESS_KEY, {});
    return {
      ...found,
      progress: progMap[bid] || null,
    };
  }

  if (path === '/api/progress' && method === 'POST') {
    const body = typeof opts.body === 'string' ? JSON.parse(opts.body) : {};
    const bid = String(body.book_id || '');
    const cid = String(body.chapter_id || '');
    if (bid && cid) {
      const progMap = lsReadJson(LS_PROGRESS_KEY, {});
      progMap[bid] = {
        book_id: bid,
        chapter_id: cid,
        style_mode: validMode(body.style_mode, 'modern'),
        scroll_pct: Math.max(0, Math.min(100, Number(body.scroll_pct) || 0)),
        updated_at: new Date().toISOString(),
      };
      lsWriteJson(LS_PROGRESS_KEY, progMap);
    }
    return { ok: true };
  }

  if (path === '/api/bookmarks' && method === 'GET') {
    const cat = await loadStaticCatalog();
    const bookMap = new Map((cat.books || []).map(b => [b.id, b]));
    const rawList = lsReadJson(LS_BOOKMARKS_KEY, []);
    const list = (Array.isArray(rawList) ? rawList : []).map(bm => {
      const b = bookMap.get(bm.book_id);
      const ch = b?.chapters?.find(c => c.chapter_id === bm.chapter_id);
      return {
        ...bm,
        book_title: bm.book_title || b?.title || bm.book_id,
        book_author: bm.book_author || b?.author || '',
        chapter_title: bm.chapter_title || ch?.title || bm.chapter_id,
      };
    });
    return { bookmarks: list };
  }

  if (path === '/api/bookmarks' && method === 'POST') {
    const body = typeof opts.body === 'string' ? JSON.parse(opts.body) : {};
    const rawList = lsReadJson(LS_BOOKMARKS_KEY, []);
    const list = Array.isArray(rawList) ? rawList : [];
    const bid = String(body.book_id || '');
    const cid = String(body.chapter_id || '');
    const pid = String(body.para_id || '');
    const mode = validMode(body.style_mode, 'modern');
    const quote = String(body.quote_text || '').trim().slice(0, 2000);
    const existIdx = list.findIndex(
      x => x.book_id === bid && x.chapter_id === cid && x.para_id === pid && x.style_mode === mode
    );
    const now = new Date().toISOString();
    if (existIdx !== -1) {
      const existing = list.splice(existIdx, 1)[0];
      existing.quote_text = quote;
      existing.created_at = now;
      list.unshift(existing);
      lsWriteJson(LS_BOOKMARKS_KEY, list.slice(0, 100));
      return { id: existing.id, deduplicated: true };
    }
    const id = Date.now();
    list.unshift({
      id,
      book_id: bid,
      chapter_id: cid,
      para_id: pid,
      style_mode: mode,
      quote_text: quote,
      created_at: now,
    });
    lsWriteJson(LS_BOOKMARKS_KEY, list.slice(0, 100));
    return { id, deduplicated: false };
  }

  const delBmMatch = path.match(/^\/api\/bookmarks\/([^/]+)$/);
  if (delBmMatch && method === 'DELETE') {
    const targetId = decodeURIComponent(delBmMatch[1]);
    const rawList = lsReadJson(LS_BOOKMARKS_KEY, []);
    const list = (Array.isArray(rawList) ? rawList : []).filter(x => String(x.id) !== targetId);
    lsWriteJson(LS_BOOKMARKS_KEY, list);
    return { ok: true };
  }

  if (path === '/api/search' && method === 'GET') {
    const q = String(parsed.searchParams.get('q') || '').trim();
    const nq = normRu(q);
    if (nq.length < 2) return { results: [] };
    const [cat, rows] = await Promise.all([loadStaticCatalog(), loadStaticSearchIndex()]);
    const bookMap = new Map((cat.books || []).map(b => [b.id, b]));
    const chTitleMap = new Map();
    for (const b of cat.books || []) {
      for (const c of b.chapters || []) {
        chTitleMap.set(`${b.id}/${c.chapter_id}`, c.title);
      }
    }
    // Search order: modern -> gentle -> original -> patsan -> corp -> zoomer
    const order = [
      ['modern', 3],
      ['gentle', 4],
      ['original', 5],
      ['patsan', 6],
      ['corp', 7],
      ['zoomer', 8],
    ];
    const results = [];
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      // Compact row format: [book_id, chapter_id, para_id, modern, gentle, original, patsan, corp, zoomer]
      for (let k = 0; k < order.length; k++) {
        const [styleKey, col] = order[k];
        const txt = r[col];
        if (txt && normRu(txt).includes(nq)) {
          const b = bookMap.get(r[0]);
          results.push({
            book_id: r[0],
            book_title: b?.title || r[0],
            chapter_id: r[1],
            chapter_title: chTitleMap.get(`${r[0]}/${r[1]}`) || r[1],
            para_id: r[2],
            matched_style: styleKey,
            matched_text: txt,
            snippet: txt,
          });
          break;
        }
      }
      if (results.length >= 40) break;
    }
    return { results };
  }

  throw new Error(`Unsupported static API path: ${method} ${path}`);
}

async function api(url, opts = {}) {
  if (IS_STATIC_MODE) {
    return staticApi(url, opts);
  }
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

function syncNavHeight() {
  const nav = document.getElementById('mainNavbar');
  if (!nav) return;
  const h = Math.round(nav.getBoundingClientRect().height);
  if (h > 0) {
    document.documentElement.style.setProperty('--nav-h', `${h}px`);
  }
}

function applyTheme() {
  const t = THEMES[state.themeIdx] || THEMES[0];
  document.documentElement.setAttribute('data-theme', t.key);
  const btn = document.getElementById('cycleThemeBtn');
  const iconEl = document.getElementById('themeBtnIcon');
  const labelEl = document.getElementById('themeBtnLabel');
  const fullLabel = `Тема: ${t.label}`;
  if (iconEl) iconEl.textContent = t.icon;
  if (labelEl) labelEl.textContent = fullLabel;
  if (btn) {
    btn.title = fullLabel;
    btn.setAttribute('aria-label', fullLabel);
  }
  localStorage.setItem('yk_theme', t.key);
}

function applyFontSize() {
  document.documentElement.style.setProperty('--reader-size', `${state.fontSize}px`);
  localStorage.setItem('yk_font_size', String(state.fontSize));
}

/* ================= FORMATTERS ================= */
function formatEpigraph(rawText) {
  let s = String(rawText ?? '').trim();
  s = s.replace(/^(?:Эпиграф|Цитата)\s*[:—–-]?\s*/i, '').trim();

  let author = '';
  // Match trailing attribution after a closing quote on the same line, or single-line unquoted attribution
  const mQuotedAuth = s.match(/^([\s\S]*[»"][.!?…]?)[ \t]+[—–-][ \t]+([^»"\n]{2,80})$/);
  if (mQuotedAuth) {
    s = mQuotedAuth[1].trim();
    author = mQuotedAuth[2].trim();
  } else if (!/\n/.test(s)) {
    const mPlainAuth = s.match(/^([\s\S]*\S)[ \t]+[—–-][ \t]+([^»"\n]{2,60})$/);
    if (mPlainAuth) {
      s = mPlainAuth[1].trim();
      author = mPlainAuth[2].trim();
    }
  }

  // Unwrap ONE outer pair of guillemets or straight quotes while keeping trailing punctuation
  if (s.startsWith('«') && /»[.!?…]*$/.test(s)) {
    s = s.slice(1).replace(/»([.!?…]*)$/, '$1').trim();
  } else if (s.startsWith('"') && /"[.!?…]*$/.test(s)) {
    s = s.slice(1).replace(/"([.!?…]*)$/, '$1').trim();
  }

  const rawLines = s.split(/\s*\/\s*|\n+/).map(l => l.trim()).filter(Boolean);
  return {
    plainLines: rawLines.join('\n'),
    linesHtml: rawLines.map(l => esc(l)).join('<br>'),
    plainAuthor: author,
    authorHtml: author ? esc(author) : '',
  };
}

function annotateParagraph(text, footnotes, paraId) {
  const safeText = String(text ?? '');
  if (!state.showFootnotes || !Array.isArray(footnotes) || !footnotes.length) {
    return { html: esc(safeText), unmatchedIndices: [], hasAnchorAtZero: false };
  }

  const normText = normRu(safeText);
  const matches = [];
  const unmatchedIndices = [];

  footnotes.forEach((fn, idx) => {
    const a = typeof fn?.anchor === 'string' ? fn.anchor.trim() : '';
    let pos = -1;
    let len = 0;

    if (a) {
      const normAnchor = normRu(a);
      pos = normText.indexOf(normAnchor);
      if (pos !== -1) len = normAnchor.length;
    }

    if (pos !== -1 && len > 0) {
      const end = pos + len;
      if (!matches.some(m => !(end <= m.start || pos >= m.end))) {
        matches.push({ start: pos, end, idx });
        return;
      }
    }
    unmatchedIndices.push(idx);
  });

  matches.sort((a, b) => a.start - b.start);
  const safeParaId = esc(paraId);
  let out = '';
  let cur = 0;
  for (const m of matches) {
    out += esc(safeText.slice(cur, m.start));
    const isOpen = state.openFootnoteKey === `${paraId}:${m.idx}`;
    const matchedSlice = safeText.slice(m.start, m.end);
    out += `<span class="fn-link ${isOpen ? 'open' : ''}" data-fn-para="${safeParaId}" data-fn-idx="${esc(String(m.idx))}">${esc(matchedSlice)}</span>`;
    cur = m.end;
  }
  out += esc(safeText.slice(cur));

  return {
    html: out,
    unmatchedIndices,
    hasAnchorAtZero: matches.length > 0 && matches[0].start === 0,
  };
}

function buildSearchSnippetHtml(rawText, query) {
  const text = String(rawText ?? '').trim();
  const q = String(query ?? '').trim();
  if (!text) return '';

  const maxLen = 240;
  const nText = normRu(text);
  const nQ = normRu(q);
  const hitPos = nQ ? nText.indexOf(nQ) : -1;

  let start = 0;
  let end = text.length;
  if (text.length > maxLen) {
    if (hitPos !== -1) {
      start = Math.max(0, hitPos - 70);
      end = Math.min(text.length, start + maxLen);
      if (end - start < maxLen) start = Math.max(0, end - maxLen);
    } else {
      end = maxLen;
    }
    // Snap softly to word boundaries when truncated
    if (start > 0) {
      const sp = text.indexOf(' ', start);
      if (sp !== -1 && sp - start < 24 && (hitPos === -1 || sp < hitPos)) start = sp + 1;
    }
    if (end < text.length) {
      const sp = text.lastIndexOf(' ', end);
      if (sp > start + 80) end = sp;
    }
  }

  let slice = text.slice(start, end).trim();
  const prefix = start > 0 ? '…' : '';
  let suffix = '';
  if (end < text.length) {
    slice = slice.replace(/[.,;:!?…\s]+$/, '');
    suffix = '…';
  }

  if (!nQ) {
    return `${prefix}${esc(slice)}${suffix}`;
  }

  // Highlight all case-insensitive / ё-normalized occurrences safely
  const nSlice = normRu(slice);
  let out = '';
  let cur = 0;
  while (cur < slice.length) {
    const idx = nSlice.indexOf(nQ, cur);
    if (idx === -1) {
      out += esc(slice.slice(cur));
      break;
    }
    out += esc(slice.slice(cur, idx));
    out += `<mark class="search-hl">${esc(slice.slice(idx, idx + nQ.length))}</mark>`;
    cur = idx + nQ.length;
  }
  return `${prefix}${out}${suffix}`;
}

function pickSearchResultText(r, query) {
  const nQ = normRu(query.trim());
  const candidates = [r.snippet, r.matched_text, r.modern, r.gentle, r.original, r.patsan, r.corp, r.zoomer];
  if (nQ) {
    for (const c of candidates) {
      if (typeof c === 'string' && c.trim() && normRu(c).includes(nQ)) {
        return c;
      }
    }
  }
  for (const c of candidates) {
    if (typeof c === 'string' && c.trim()) return c;
  }
  return '';
}

function formatReadMins(chars) {
  const mins = Math.max(2, Math.round((Number(chars) || 0) / 1150));
  return `~${mins} мин`;
}

function pluralChapters(n) {
  const num = Math.abs(Number(n) || 0);
  const mod100 = num % 100;
  const mod10 = num % 10;
  if (mod100 >= 11 && mod100 <= 14) return 'глав';
  if (mod10 === 1) return 'глава';
  if (mod10 >= 2 && mod10 <= 4) return 'главы';
  return 'глав';
}

/* ================= SIDE PANELS (X-RAY / BOOKMARKS / SEARCH) ================= */
function openPanel(title, sub, html) {
  document.body.classList.remove('reader-bars-hidden');
  document.getElementById('panelTitle').textContent = title;
  document.getElementById('panelSub').textContent = sub;
  document.getElementById('panelBody').innerHTML = html;
  document.getElementById('sidePanel').classList.add('open');
  document.getElementById('panelBackdrop').classList.add('open');
}

function closePanel() {
  document.getElementById('sidePanel').classList.remove('open');
  document.getElementById('panelBackdrop').classList.remove('open');
}

function isPanelOpen() {
  return document.getElementById('sidePanel')?.classList.contains('open') || false;
}

function openXrayPanel(focusEntityId = null) {
  if (!state.chapter) return;
  if (focusEntityId) {
    state.activeEntityId = focusEntityId;
    renderReaderBody();
  }
  const ents = state.chapter.xray_entities || [];
  const html = ents.length ? ents.map(e => `
    <div class="panel-card ${state.activeEntityId === e.id ? 'active' : ''}" data-xray-card="${esc(e.id)}">
      <div class="panel-card-head">
        <strong class="panel-card-title">${esc(e.name)}</strong>
        <span class="panel-card-type">${esc(formatXrayType(e.type))}</span>
      </div>
      <div class="panel-card-desc">${esc(e.summary_no_spoilers)}</div>
    </div>
  `).join('') : '<p class="panel-empty">Для этой главы пока нет карточек.</p>';

  openPanel(
    `Шпаргалка · ${state.chapter.title}`,
    'Только факты, известные к этой главе — строго без спойлеров вперёд. Нажми на карточку, чтобы подсветить упоминания.',
    html
  );
  document.querySelectorAll('[data-xray-card]').forEach(el => {
    el.onclick = () => {
      const id = el.dataset.xrayCard;
      state.activeEntityId = state.activeEntityId === id ? null : id;
      openXrayPanel();
      renderReaderBody();
      if (state.activeEntityId) {
        const hit = document.querySelector('.story-para.entity-hl');
        if (hit) hit.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    };
  });
}

async function openBookmarksPanel() {
  try {
    const { bookmarks } = await api('/api/bookmarks');
    const html = bookmarks.length ? bookmarks.map(bm => {
      const modeKey = validMode(bm.style_mode, '');
      const modeLabel = modeKey ? STYLE_MAP.get(modeKey).label : String(bm.style_mode ?? '');
      return `
        <div class="panel-card"
             data-jump-book="${esc(bm.book_id)}"
             data-jump-ch="${esc(bm.chapter_id)}"
             data-jump-para="${esc(bm.para_id || '')}"
             data-jump-mode="${esc(modeKey || 'modern')}">
          <div class="panel-card-meta">
            <span>${esc(bm.book_title)} · ${esc(bm.chapter_title || '')} · ${esc(modeLabel)}</span>
            <button type="button" class="mini-action" data-del-bm="${esc(String(bm.id))}" aria-label="Удалить цитату">✕</button>
          </div>
          <div class="panel-quote">«${esc(bm.quote_text)}»</div>
        </div>
      `;
    }).join('') : '<p class="panel-empty">Закладок пока нет. Нажми на любой абзац в книге и выбери «В закладки».</p>';

    openPanel(
      'Сохранённые цитаты',
      'Твоя личная коллекция цитат. Нажми на любую, чтобы вернуться к нужному абзацу.',
      html
    );

    document.querySelectorAll('[data-del-bm]').forEach(btn => {
      btn.onclick = async ev => {
        ev.stopPropagation();
        try {
          await api(`/api/bookmarks/${encodeURIComponent(btn.dataset.delBm)}`, { method: 'DELETE' });
          toast('Цитата удалена');
          openBookmarksPanel();
        } catch {
          toast('Не удалось удалить цитату');
        }
      };
    });
    document.querySelectorAll('[data-jump-book]').forEach(card => {
      card.onclick = () => {
        const targetMode = validMode(card.dataset.jumpMode, 'modern');
        state.mode = targetMode;
        localStorage.setItem('yk_mode', targetMode);
        closePanel();
        openBook(card.dataset.jumpBook, card.dataset.jumpCh, {
          focusParaId: card.dataset.jumpPara || null,
          keepMode: true,
        });
      };
    });
  } catch {
    toast('Не удалось загрузить закладки');
  }
}

async function runSearch(rawQuery, explicit = false) {
  const q = String(rawQuery ?? '').trim().slice(0, 100);
  if (q.length < 2) {
    if (explicit) toast('Введите минимум 2 символа для поиска');
    return;
  }
  const reqId = ++state.searchSeq;
  try {
    const { results } = await api(`/api/search?q=${encodeURIComponent(q)}`);
    if (reqId !== state.searchSeq) return;

    const list = Array.isArray(results) ? results : [];
    const html = list.length ? list.map(r => {
      const bestText = pickSearchResultText(r, q);
      const snippetHtml = buildSearchSnippetHtml(bestText, q);
      const matchedStyleKey = validMode(r.matched_style, '');
      const styleSuffix = matchedStyleKey && matchedStyleKey !== 'modern'
        ? ` · ${STYLE_MAP.get(matchedStyleKey).label}`
        : '';
      return `
        <div class="panel-card"
             data-sr-book="${esc(r.book_id)}"
             data-sr-ch="${esc(r.chapter_id)}"
             data-sr-para="${esc(r.para_id || '')}"
             data-sr-mode="${esc(matchedStyleKey)}">
          <div class="panel-card-meta">
            <span>${esc(r.book_title)} · ${esc(r.chapter_title)}${esc(styleSuffix)}</span>
          </div>
          <div class="panel-snippet">${snippetHtml}</div>
        </div>
      `;
    }).join('') : '<p class="panel-empty">Ничего не нашлось. Попробуй другое слово или форму.</p>';

    openPanel(`Поиск: «${q}»`, `Найдено совпадений: ${list.length}`, html);
    document.querySelectorAll('[data-sr-book]').forEach(card => {
      card.onclick = () => {
        const hitMode = validMode(card.dataset.srMode, '');
        if (hitMode && hitMode !== 'modern' && state.mode !== hitMode) {
          state.mode = hitMode;
          localStorage.setItem('yk_mode', hitMode);
        }
        closePanel();
        openBook(card.dataset.srBook, card.dataset.srCh, {
          focusParaId: card.dataset.srPara || null,
          keepMode: true,
        });
      };
    });
  } catch {
    if (reqId === state.searchSeq) toast('Ошибка поиска');
  }
}

/* ================= HOME VIEW + LIVE TEXT ALCHEMY ================= */
function stopHeroLoop() {
  if (state.heroTimer) {
    clearInterval(state.heroTimer);
    state.heroTimer = null;
  }
  state.heroMorphRunId++;
  cancelRafPool(state.heroRafs);
}

function cancelReaderMorph() {
  state.readerMorphRunId++;
  cancelRafPool(state.readerRafs);
}

function morphHeroTo(styleKey, userInitiated = false) {
  const nextKey = validMode(styleKey, '');
  if (!nextKey) return;
  if (userInitiated) {
    state.heroAuto = false;
    stopHeroLoop();
  }
  state.heroStyle = nextKey;
  const stage = document.getElementById('alchemyStage');
  const quoteEl = document.getElementById('alchemyQuote');
  if (!stage || !quoteEl) return;

  const isFun = FUN_KEYS.has(nextKey);
  const demo = HERO_DEMOS[state.heroDemoIdx];
  const oldText = state.heroCurrentText || quoteEl.textContent || '';
  const nextText = demo.variants[nextKey];
  state.heroCurrentText = nextText;

  document.querySelectorAll('#heroModeSwitcher .mode-btn').forEach(p => {
    const isAct = p.dataset.hstyle === nextKey;
    p.classList.toggle('active', isAct);
    p.setAttribute('aria-selected', isAct ? 'true' : 'false');
  });
  syncModeSlider('heroModeSwitcher', false);

  // Cancel any in-flight hero letter morph before starting a new wave
  const runId = ++state.heroMorphRunId;
  cancelRafPool(state.heroRafs);

  const prevHeight = quoteEl.getBoundingClientRect().height;
  // Trigger gold or violet sweep beam synchronized with letter cipher transmutation
  stage.classList.toggle('fun-sweep', isFun);
  stage.classList.remove('sweeping');
  void stage.offsetWidth;
  stage.classList.add('sweeping');

  morphTextByLetters(quoteEl, oldText, nextText, {
    durationMs: 920,
    delayMs: 0,
    isFun,
    lockMinHeight: prevHeight,
    rafPool: state.heroRafs,
    isCancelled: () => state.heroMorphRunId !== runId || state.view !== 'home',
    onMidpoint: () => {
      // Switch serif/sans typography only while changed text is masked in monospace symbols
      quoteEl.classList.toggle('fun-style', isFun);
    },
    onComplete: () => {
      quoteEl.classList.toggle('fun-style', isFun);
      quoteEl.textContent = nextText;
    },
  });
}

function startHeroLoop() {
  stopHeroLoop();
  if (!state.heroAuto) return;
  const order = ['original', 'modern', 'patsan', 'corp', 'zoomer', 'gentle'];
  state.heroTimer = setInterval(() => {
    if (state.view !== 'home' || !state.heroAuto) {
      stopHeroLoop();
      return;
    }
    const idx = order.indexOf(state.heroStyle);
    const next = order[(idx + 1) % order.length];
    morphHeroTo(next, false);
  }, 5200);
}

function renderFeaturedBookCard(b) {
  const chCount = Number(b.total_chapters) || 0;
  const chWord = pluralChapters(chCount);
  const coverUrl = safeImgUrl(b.cover_url);
  const savedMode = validMode(b.last_style_mode, '');
  const savedModeLabel = savedMode ? STYLE_MAP.get(savedMode).label : '';
  const hasProgress = Boolean(b.last_chapter_id);
  const pct = hasProgress ? Math.max(4, Math.min(100, Math.round(Number(b.last_scroll_pct) || 0))) : 0;

  return `
    <article class="featured-book-card" data-open-book="${esc(b.id)}">
      <div class="featured-cover">
        ${coverUrl ? `<img src="${esc(coverUrl)}" alt="${esc(b.title)}">` : ''}
        <div class="featured-cover-scrim">
          <span class="cover-pill">${esc(b.genre_label || 'Полная книга')}</span>
        </div>
      </div>
      <div class="featured-content">
        <div class="featured-eyebrow">Выбор редакции · Полное издание</div>
        <h3 class="featured-title">${esc(b.title)}</h3>
        <div class="featured-author">${esc(b.author)}</div>
        <p class="featured-tagline">${esc(b.tagline)}</p>
        <div class="featured-meta">
          <span class="featured-chip">${chCount} ${chWord}</span>
          <span class="featured-chip">${formatReadMins(b.total_chars)}</span>
          <span class="featured-chip">6 режимов · сноски · шпаргалка</span>
        </div>
        ${hasProgress ? `
          <div class="featured-progress">
            <div class="featured-progress-label">
              <span>Продолжить чтение${savedModeLabel ? ` · стиль «${esc(savedModeLabel)}»` : ''}</span>
              <span>${pct}%</span>
            </div>
            <div class="featured-progress-track">
              <div class="featured-progress-bar" data-progress-pct="${pct}"></div>
            </div>
          </div>
        ` : ''}
        <div class="featured-cta-row">
          <button type="button" class="btn-primary">${hasProgress ? 'Продолжить чтение →' : 'Начать чтение →'}</button>
        </div>
      </div>
    </article>
  `;
}

function renderBookCard(b) {
  const chCount = Number(b.total_chapters) || 0;
  const chWord = pluralChapters(chCount);
  const rawGenre = String(b.genre_label || '');
  const badge = b.is_demo ? `Фрагмент · ${rawGenre.replace(/^Фрагмент\s*·\s*/, '')}` : rawGenre;
  const coverUrl = safeImgUrl(b.cover_url);
  return `
    <article class="book-card" data-open-book="${esc(b.id)}">
      <div class="cover-box">
        ${coverUrl ? `<img src="${esc(coverUrl)}" alt="${esc(b.title)}" loading="lazy">` : ''}
        <div class="cover-scrim">
          <span class="cover-pill">${esc(badge)}</span>
          <div class="cover-title-block">
            <h3>${esc(b.title)}</h3>
            <div class="author">${esc(b.author)}</div>
          </div>
        </div>
      </div>
      <div class="book-body">
        <p class="book-tagline">${esc(b.tagline)}</p>
        <div class="book-stats-row">
          <span>${chCount} ${chWord} · ${formatReadMins(b.total_chars)}</span>
          <span class="read-cta">${b.last_chapter_id ? 'Продолжить →' : 'Читать →'}</span>
        </div>
      </div>
    </article>
  `;
}

function renderHome() {
  state.view = 'home';
  state.routeKey = 'home';
  document.body.classList.remove('reader-bars-hidden');
  document.getElementById('scrollProgress').style.width = '0%';

  const fullBooks = state.books.filter(b => !b.is_demo);
  const demoBooks = state.books.filter(b => b.is_demo);
  const demo = HERO_DEMOS[state.heroDemoIdx];
  state.heroCurrentText = demo.variants[state.heroStyle];
  const fullSectionHtml = fullBooks.length === 1
    ? renderFeaturedBookCard(fullBooks[0])
    : `<div class="book-grid">${fullBooks.map(renderBookCard).join('')}</div>`;

  document.getElementById('viewRoot').innerHTML = `
    <section class="hero">
      <div class="hero-bg-art"></div>
      <div class="hero-inner">
        <div>
          <div class="hero-eyebrow"><span class="pulse-dot"></span> Классика без боли · 6 режимов чтения</div>
          <h1>Мировая классика, которая <em>читается на одном дыхании</em></h1>
          <p class="hero-desc">
            Переключай любую страницу на лету: от оригинала XIX века до ясного современного русского —
            или включи пацанский, корпоративный IT и зумерский режим, не теряя ни одной детали сюжета.
          </p>
          <div class="hero-cta-row">
            <button type="button" class="btn-primary" id="heroReadFirst">Открыть библиотеку</button>
            <button type="button" class="btn-ghost" id="heroShuffleDemo">Другой отрывок ↻</button>
          </div>
        </div>

        <div class="alchemy-stage ${FUN_KEYS.has(state.heroStyle) ? 'fun-sweep' : ''}" id="alchemyStage">
          <div class="alchemy-beam"></div>
          <div class="alchemy-top">
            <span class="alchemy-source-tag" id="alchemySourceLabel">${esc(demo.label)}</span>
            <span class="alchemy-hint">Нажми на стиль — смотри магию</span>
          </div>
          <div class="alchemy-switcher-wrap" role="tablist" aria-label="Стиль примера">
            ${renderModeSwitcherHtml({
              id: 'heroModeSwitcher',
              attrName: 'hstyle',
              activeKey: state.heroStyle,
              hero: true,
              withHotkeyTitles: false,
            })}
          </div>
          <div class="alchemy-text-wrap">
            <p class="alchemy-quote ${FUN_KEYS.has(state.heroStyle) ? 'fun-style' : ''}" id="alchemyQuote">${esc(demo.variants[state.heroStyle])}</p>
          </div>
        </div>
      </div>
    </section>

    <section class="section-wrap" id="shelfFull">
      <div class="section-head">
        <div>
          <h2 class="section-title">Полные книги</h2>
          <p class="section-sub">От первой до последней главы — со сносками, шпаргалкой по героям без спойлеров и всеми 6 режимами.</p>
        </div>
        <span class="shelf-count">В базе: ${fullBooks.length} полных · ${demoBooks.length} фрагментов</span>
      </div>
      ${fullSectionHtml}

      ${demoBooks.length ? `
        <div class="section-head section-head--spaced">
          <div>
            <h2 class="section-title">Знаковые фрагменты</h2>
            <p class="section-sub">Стартовые главы великих книг — можно сравнить слог и переключиться в любой стиль.</p>
          </div>
        </div>
        <div class="book-grid">
          ${demoBooks.map(renderBookCard).join('')}
        </div>
      ` : ''}
    </section>
  `;

  // Apply progress bar width via CSSOM (CSP-safe, zero inline style attributes)
  document.querySelectorAll('[data-progress-pct]').forEach(bar => {
    const pct = Math.max(0, Math.min(100, Number(bar.dataset.progressPct) || 0));
    bar.style.width = `${pct}%`;
  });

  document.getElementById('heroReadFirst').onclick = () => {
    document.getElementById('shelfFull').scrollIntoView({ behavior: 'smooth' });
  };
  document.getElementById('heroShuffleDemo').onclick = () => {
    state.heroDemoIdx = (state.heroDemoIdx + 1) % HERO_DEMOS.length;
    document.getElementById('alchemySourceLabel').textContent = HERO_DEMOS[state.heroDemoIdx].label;
    morphHeroTo(state.heroStyle, false);
  };
  document.querySelectorAll('#heroModeSwitcher .mode-btn').forEach(btn => {
    btn.onclick = () => morphHeroTo(btn.dataset.hstyle, true);
  });
  syncModeSlider('heroModeSwitcher', true);
  if (document.fonts?.ready) {
    document.fonts.ready.then(() => syncModeSlider('heroModeSwitcher', true));
  }
  document.querySelectorAll('[data-open-book]').forEach(card => {
    card.onclick = () => openBook(card.dataset.openBook);
  });

  startHeroLoop();
}

/* ================= READER VIEW + WAVE TRANSFORMATION ================= */
function focusParagraph(paraId) {
  if (!paraId) return false;
  const nodes = document.querySelectorAll('#readerProse [data-para-id]');
  for (const el of nodes) {
    if (el.dataset.paraId === paraId) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      el.classList.remove('para-jump-hl');
      void el.offsetWidth;
      el.classList.add('para-jump-hl');
      setTimeout(() => el.classList.remove('para-jump-hl'), 2300);
      return true;
    }
  }
  return false;
}

async function openBook(bookId, chapterId = null, opts = {}) {
  stopHeroLoop();
  const { focusParaId = null, keepMode = false, replaceHash = false, fromHistory = false } = opts;

  // Fast path: already viewing this exact book & chapter
  if (
    state.view === 'reader' &&
    state.book?.id === bookId &&
    chapterId &&
    state.chapter?.chapter_id === chapterId
  ) {
    document.querySelectorAll('#readerModeSwitcher .mode-btn').forEach(b => {
      const isAct = b.dataset.rmode === state.mode;
      b.classList.toggle('active', isAct);
      b.setAttribute('aria-selected', isAct ? 'true' : 'false');
    });
    syncModeSlider('readerModeSwitcher', false);
    renderReaderBody();
    if (focusParaId) focusParagraph(focusParaId);
    return;
  }

  let book;
  if (state.book?.id === bookId && Array.isArray(state.book.chapters) && state.book.chapters.length) {
    book = state.book;
  } else {
    book = await api(`/api/books/${encodeURIComponent(bookId)}`);
    state.book = book;
  }

  const chapterExists = id => id && (book.chapters || []).some(c => c.chapter_id === id);
  const targetCh = chapterExists(chapterId)
    ? chapterId
    : (chapterExists(book.progress?.chapter_id) ? book.progress.chapter_id : book.chapters[0]?.chapter_id);

  if (!targetCh) {
    toast('Глава не найдена');
    return;
  }

  if (!keepMode && !chapterId && book.progress?.style_mode) {
    state.mode = validMode(book.progress.style_mode, state.mode);
  }

  await loadChapter(targetCh, false, {
    focusParaId,
    replaceHash: replaceHash || !chapterId,
    fromHistory,
  });
}

async function loadChapter(chapterId, animate = false, opts = {}) {
  cancelReaderMorph();
  const { focusParaId = null, replaceHash = false, fromHistory = false } = opts;
  const ch = await api(`/api/books/${encodeURIComponent(state.book.id)}/chapters/${encodeURIComponent(chapterId)}`);
  state.view = 'reader';
  state.chapter = ch;
  state.expandedParaId = null;
  state.openFootnoteKey = null;
  state.activeEntityId = null;
  state.morphAnim = animate;
  state.morphToFun = FUN_KEYS.has(validMode(state.mode));
  state.lastSavedPct = -1;
  state.lastScrollY = 0;
  document.body.classList.remove('reader-bars-hidden');

  const nextHash = buildBookHash(state.book.id, ch.chapter_id);
  state.routeKey = `book:${state.book.id}:${ch.chapter_id}`;
  if (location.hash !== nextHash) {
    if (replaceHash || fromHistory) {
      history.replaceState(null, '', nextHash);
    } else {
      history.pushState(null, '', nextHash);
    }
  }

  renderReaderShell();
  renderReaderBody();

  if (focusParaId && focusParagraph(focusParaId)) {
    // Scrolled cleanly to matched paragraph
  } else {
    window.scrollTo({ top: 0, behavior: 'instant' });
  }
  updateScrollProgress();
  persistProgress();
}

function goHome(push = true) {
  stopHeroLoop();
  cancelReaderMorph();
  closePanel();
  state.routeKey = 'home';
  if (location.hash !== '#/') {
    if (push) {
      history.pushState(null, '', '#/');
    } else {
      history.replaceState(null, '', '#/');
    }
  }
  loadBooks().then(() => {
    renderHome();
    window.scrollTo({ top: 0, behavior: 'instant' });
  }).catch(() => renderHome());
}

function persistProgress() {
  if (!state.book || !state.chapter) return;
  const docH = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
  const pct = Math.min(100, Math.max(0, Math.round((window.scrollY / docH) * 100)));
  state.lastSavedPct = pct;
  api('/api/progress', {
    method: 'POST',
    body: JSON.stringify({
      book_id: state.book.id,
      chapter_id: state.chapter.chapter_id,
      style_mode: validMode(state.mode),
      scroll_pct: pct,
    }),
  }).catch(() => {});
}

function switchReaderMode(newMode) {
  const nextMode = validMode(newMode, '');
  if (!nextMode || state.mode === nextMode) return;

  const prevMode = validMode(state.mode);
  const prevIsFun = FUN_KEYS.has(prevMode);
  const vh = window.innerHeight || 900;
  const visibleParaIds = [];
  const prevHeights = new Map();
  document.querySelectorAll('#readerProse [data-para-id]').forEach(el => {
    const rect = el.getBoundingClientRect();
    if (rect.bottom > -120 && rect.top < vh + 120) {
      const pid = el.dataset.paraId;
      visibleParaIds.push(pid);
      const targetNode = el.querySelector('[data-ep-lines]') || el.querySelector('.story-text');
      if (targetNode) {
        prevHeights.set(pid, targetNode.getBoundingClientRect().height);
      }
    }
  });

  state.mode = nextMode;
  localStorage.setItem('yk_mode', nextMode);
  state.openFootnoteKey = null;
  state.morphAnim = false;
  state.morphToFun = FUN_KEYS.has(nextMode);

  document.querySelectorAll('#readerModeSwitcher .mode-btn').forEach(b => {
    const isAct = b.dataset.rmode === nextMode;
    b.classList.toggle('active', isAct);
    b.setAttribute('aria-selected', isAct ? 'true' : 'false');
    if (isAct && b.scrollIntoView) {
      b.scrollIntoView({ behavior: 'smooth', inline: 'nearest', block: 'nearest' });
    }
  });
  syncModeSlider('readerModeSwitcher', false);

  // Render exact final DOM immediately (off-screen paragraphs ready instantly)
  renderReaderBody();

  // Run zero-shake 60fps letter-by-letter cipher wave ONLY on visible/near-viewport paragraphs
  if (!prefersReducedMotion() && visibleParaIds.length > 0 && state.chapter) {
    const runId = ++state.readerMorphRunId;
    const isFun = FUN_KEYS.has(nextMode);
    const paraById = new Map((state.chapter.paragraphs || []).map(p => [p.para_id, p]));
    const domById = new Map();
    document.querySelectorAll('#readerProse [data-para-id]').forEach(el => {
      domById.set(el.dataset.paraId, el);
    });

    visibleParaIds.forEach((paraId, visIdx) => {
      const p = paraById.get(paraId);
      const container = domById.get(paraId);
      const finalInfo = state.renderedParaMap.get(paraId);
      if (!p || !container || !finalInfo) return;

      const prevVal = p[prevMode];
      const oldRaw = typeof prevVal === 'string' && prevVal.length ? prevVal : String(p.modern ?? p.original ?? '');
      const delayMs = Math.min(visIdx * 55, 385);

      container.classList.remove('morph-sheen', 'to-fun');
      void container.offsetWidth;
      container.classList.add('morph-sheen');
      if (isFun) container.classList.add('to-fun');

      if (finalInfo.isEpigraph) {
        const oldEp = formatEpigraph(oldRaw);
        const linesEl = container.querySelector('[data-ep-lines]');
        if (linesEl) {
          const lockH = Math.max(prevHeights.get(paraId) || 0, linesEl.getBoundingClientRect().height);
          const maxL = Math.max(oldEp.plainLines.length, finalInfo.plain.length);
          const dur = Math.min(920, Math.max(740, 680 + Math.round(maxL * 0.45)));
          morphTextByLetters(linesEl, oldEp.plainLines, finalInfo.plain, {
            durationMs: dur,
            delayMs,
            isFun,
            lockMinHeight: lockH,
            rafPool: state.readerRafs,
            isCancelled: () => state.readerMorphRunId !== runId || state.view !== 'reader',
            onComplete: () => {
              linesEl.innerHTML = finalInfo.html;
              container.classList.remove('morph-sheen', 'to-fun');
            },
          });
        }
        const authorEl = container.querySelector('[data-ep-author]');
        if (authorEl && finalInfo.authorPlain && oldEp.plainAuthor !== finalInfo.authorPlain) {
          morphTextByLetters(
            authorEl,
            oldEp.plainAuthor ? `— ${oldEp.plainAuthor}` : '',
            `— ${finalInfo.authorPlain}`,
            {
              durationMs: 640,
              delayMs: delayMs + 90,
              isFun,
              rafPool: state.readerRafs,
              isCancelled: () => state.readerMorphRunId !== runId || state.view !== 'reader',
              onComplete: () => {
                authorEl.innerHTML = `— ${finalInfo.authorHtml}`;
              },
            }
          );
        }
      } else {
        const textEl = container.querySelector('.story-text');
        if (!textEl) return;
        const lockH = Math.max(prevHeights.get(paraId) || 0, textEl.getBoundingClientRect().height);
        // Hold old serif/sans class until cipher midpoint so text never snaps at frame 0
        if (prevIsFun !== isFun) {
          textEl.classList.toggle('fun-prose', prevIsFun);
        }
        const maxL = Math.max(oldRaw.length, finalInfo.plain.length);
        const dur = Math.min(940, Math.max(760, 700 + Math.round(maxL * 0.35)));
        morphTextByLetters(textEl, oldRaw, finalInfo.plain, {
          durationMs: dur,
          delayMs,
          isFun,
          dropcap: Boolean(finalInfo.hasDropcap),
          lockMinHeight: lockH,
          rafPool: state.readerRafs,
          isCancelled: () => state.readerMorphRunId !== runId || state.view !== 'reader',
          onMidpoint: () => {
            textEl.classList.toggle('fun-prose', isFun);
          },
          onComplete: () => {
            textEl.classList.toggle('fun-prose', isFun);
            textEl.innerHTML = finalInfo.html;
            container.classList.remove('morph-sheen', 'to-fun');
          },
        });
      }
    });
  }

  persistProgress();
}

function buildChapterNavHtml(chapters, activeChapterId) {
  if (!Array.isArray(chapters) || chapters.length <= 1) return '';
  const hasHierarchy = chapters.length > 20 && chapters.every(c => String(c.title || '').includes(' · '));
  if (!hasHierarchy) {
    return `
      <div class="chapter-nav-pills">
        ${chapters.map(c => `<button type="button" class="ch-pill ${c.chapter_id === activeChapterId ? 'active' : ''}" data-ch-jump="${esc(c.chapter_id)}">${esc(c.title)}</button>`).join('')}
      </div>
    `;
  }

  // Group into Volume -> Part -> Chapters for 361-chapter epics like War & Peace
  const tree = new Map();
  let curVol = '';
  let curPart = '';
  for (const c of chapters) {
    const segs = String(c.title || '').split(' · ').map(s => s.trim());
    const vol = segs[0] || 'Том';
    const part = segs.length >= 3 ? segs[1] : '';
    const shortLbl = (segs[segs.length - 1] || c.title).replace(/^Глава\s+/i, '');
    if (!tree.has(vol)) tree.set(vol, new Map());
    const pMap = tree.get(vol);
    if (!pMap.has(part)) pMap.set(part, []);
    pMap.get(part).push({ ...c, shortLbl });
    if (c.chapter_id === activeChapterId) {
      curVol = vol;
      curPart = part;
    }
  }
  const volumes = Array.from(tree.keys());
  if (!curVol) curVol = volumes[0];
  const partsMap = tree.get(curVol) || new Map();
  const parts = Array.from(partsMap.keys());
  if (!partsMap.has(curPart)) curPart = parts[0] || '';
  const activePartChapters = partsMap.get(curPart) || [];

  return `
    <div class="epic-toc" id="epicToc" data-active-vol="${esc(curVol)}" data-active-part="${esc(curPart)}">
      <div class="epic-toc-row">
        ${volumes.map(v => `<button type="button" class="ch-pill ${v === curVol ? 'active' : ''}" data-toc-vol="${esc(v)}">${esc(v)}</button>`).join('')}
      </div>
      ${parts.filter(Boolean).length > 1 ? `
        <div class="epic-toc-row">
          ${parts.map(pt => `<button type="button" class="ch-pill ${pt === curPart ? 'active' : ''}" data-toc-part="${esc(pt)}">${esc(pt)}</button>`).join('')}
        </div>
      ` : ''}
      <div class="epic-toc-chapters">
        ${activePartChapters.map(c => `<button type="button" class="ch-pill ch-pill--num ${c.chapter_id === activeChapterId ? 'active' : ''}" data-ch-jump="${esc(c.chapter_id)}" title="${esc(c.title)}">${esc(c.shortLbl)}</button>`).join('')}
      </div>
    </div>
  `;
}

function wireChapterNav(chapters, activeChapterId) {
  document.querySelectorAll('[data-ch-jump]').forEach(btn => {
    btn.onclick = () => loadChapter(btn.dataset.chJump, true);
  });
  const tocEl = document.getElementById('epicToc');
  if (!tocEl) return;

  const rerenderToc = (nextVol, nextPart) => {
    // Find first matching chapter for chosen volume/part to display its chapter list cleanly without navigating yet
    const tree = new Map();
    for (const c of chapters) {
      const segs = String(c.title || '').split(' · ').map(s => s.trim());
      const vol = segs[0] || 'Том';
      const part = segs.length >= 3 ? segs[1] : '';
      const shortLbl = (segs[segs.length - 1] || c.title).replace(/^Глава\s+/i, '');
      if (!tree.has(vol)) tree.set(vol, new Map());
      const pMap = tree.get(vol);
      if (!pMap.has(part)) pMap.set(part, []);
      pMap.get(part).push({ ...c, shortLbl });
    }
    const volumes = Array.from(tree.keys());
    const v = tree.has(nextVol) ? nextVol : volumes[0];
    const pMap = tree.get(v) || new Map();
    const parts = Array.from(pMap.keys());
    const pt = pMap.has(nextPart) ? nextPart : (parts[0] || '');
    const list = pMap.get(pt) || [];
    tocEl.dataset.activeVol = v;
    tocEl.dataset.activePart = pt;
    tocEl.innerHTML = `
      <div class="epic-toc-row">
        ${volumes.map(vv => `<button type="button" class="ch-pill ${vv === v ? 'active' : ''}" data-toc-vol="${esc(vv)}">${esc(vv)}</button>`).join('')}
      </div>
      ${parts.filter(Boolean).length > 1 ? `
        <div class="epic-toc-row">
          ${parts.map(pp => `<button type="button" class="ch-pill ${pp === pt ? 'active' : ''}" data-toc-part="${esc(pp)}">${esc(pp)}</button>`).join('')}
        </div>
      ` : ''}
      <div class="epic-toc-chapters">
        ${list.map(c => `<button type="button" class="ch-pill ch-pill--num ${c.chapter_id === activeChapterId ? 'active' : ''}" data-ch-jump="${esc(c.chapter_id)}" title="${esc(c.title)}">${esc(c.shortLbl)}</button>`).join('')}
      </div>
    `;
    wireChapterNav(chapters, activeChapterId);
  };

  tocEl.querySelectorAll('[data-toc-vol]').forEach(btn => {
    btn.onclick = () => rerenderToc(btn.dataset.tocVol, '');
  });
  tocEl.querySelectorAll('[data-toc-part]').forEach(btn => {
    btn.onclick = () => rerenderToc(tocEl.dataset.activeVol, btn.dataset.tocPart);
  });
}

function renderReaderShell() {
  const b = state.book;
  const ch = state.chapter;
  const activeMode = validMode(state.mode);
  const safeScene = safeImgUrl(ch.scene_url);
  const chChars = (ch.paragraphs || []).reduce((acc, p) => acc + String(p.modern || p.original || '').length, 0);

  document.getElementById('viewRoot').innerHTML = `
    <div class="reader-topbar" id="readerTopbar">
      <div class="reader-topbar-inner">
        <div class="reader-nav-left">
          <button type="button" class="icon-btn" id="backHomeBtn" aria-label="Вернуться в библиотеку">
            <span aria-hidden="true">←</span><span class="back-label">Библиотека</span>
          </button>
          <span class="reader-book-title">${esc(b.title)}</span>
        </div>

        <div class="mode-dock" role="tablist" aria-label="Режим чтения">
          ${renderModeSwitcherHtml({
            id: 'readerModeSwitcher',
            attrName: 'rmode',
            activeKey: activeMode,
            hero: false,
            withHotkeyTitles: true,
          })}
        </div>

        <div class="reader-tools">
          <button type="button" class="icon-btn" id="fontDecBtn" title="Уменьшить шрифт" aria-label="Уменьшить шрифт">A−</button>
          <button type="button" class="icon-btn" id="fontIncBtn" title="Увеличить шрифт" aria-label="Увеличить шрифт">A+</button>
          <button type="button" class="icon-btn" id="xrayBtn">Шпаргалка (${(ch.xray_entities || []).length})</button>
        </div>
      </div>
    </div>

    <article class="reader-container">
      ${safeScene ? `<div class="chapter-hero-banner"><img src="${esc(safeScene)}" alt="${esc(ch.title)}"></div>` : ''}
      <header class="chapter-header">
        <div class="chapter-book-crumb">${esc(b.author)} · ${esc(b.title)}</div>
        <h1 class="chapter-heading">${esc(ch.title)}</h1>
        <div class="chapter-read-meta">${formatReadMins(chChars)} чтения</div>
        ${buildChapterNavHtml(b.chapters, ch.chapter_id)}
      </header>

      <div id="readerProse"></div>

      <div class="chapter-ornament" aria-hidden="true"><span>✦</span></div>
      <footer class="chapter-footer" id="chapterFooter"></footer>
    </article>
  `;

  syncNavHeight();
  syncModeSlider('readerModeSwitcher', true);
  if (document.fonts?.ready) {
    document.fonts.ready.then(() => syncModeSlider('readerModeSwitcher', true));
  }

  document.getElementById('backHomeBtn').onclick = () => goHome(true);
  document.querySelectorAll('#readerModeSwitcher .mode-btn').forEach(btn => {
    btn.onclick = () => switchReaderMode(btn.dataset.rmode);
  });
  document.getElementById('fontDecBtn').onclick = () => { state.fontSize = Math.max(15, state.fontSize - 1); applyFontSize(); };
  document.getElementById('fontIncBtn').onclick = () => { state.fontSize = Math.min(25, state.fontSize + 1); applyFontSize(); };
  document.getElementById('xrayBtn').onclick = () => openXrayPanel();
  wireChapterNav(b.chapters, ch.chapter_id);

  // Footer Prev/Next Chapter
  const idx = b.chapters.findIndex(c => c.chapter_id === ch.chapter_id);
  const prev = idx > 0 ? b.chapters[idx - 1] : null;
  const next = idx < b.chapters.length - 1 ? b.chapters[idx + 1] : null;
  document.getElementById('chapterFooter').innerHTML = `
    <button type="button" class="ch-nav-btn" id="prevChBtn" ${prev ? '' : 'disabled'}>← ${prev ? esc(prev.title) : 'Начало книги'}</button>
    <button type="button" class="ch-nav-btn" id="nextChBtn" ${next ? '' : 'disabled'}>${next ? esc(next.title) : 'Конец книги'} →</button>
  `;
  if (prev) document.getElementById('prevChBtn').onclick = () => loadChapter(prev.chapter_id, true);
  if (next) document.getElementById('nextChBtn').onclick = () => loadChapter(next.chapter_id, true);
}

function renderReaderBody() {
  cancelReaderMorph();
  const ch = state.chapter;
  const proseEl = document.getElementById('readerProse');
  if (!ch || !proseEl) return;

  const activeMode = validMode(state.mode);
  const isFun = FUN_KEYS.has(activeMode);
  const emap = new Map((ch.xray_entities || []).map(e => [e.id, e]));
  const renderedMap = new Map();
  let firstProseSeen = false;

  proseEl.innerHTML = ch.paragraphs.map((p, idx) => {
    const rawVal = p[activeMode];
    const text = typeof rawVal === 'string' && rawVal.length ? rawVal : String(p.modern ?? p.original ?? '');
    const isExp = state.expandedParaId === p.para_id;
    const isHl = state.activeEntityId && (p.xray_refs || []).includes(state.activeEntityId);
    const delayCls = state.morphAnim ? `morph-d${Math.min(idx, 12)}` : '';
    const morphCls = state.morphAnim ? `morph-wave ${state.morphToFun ? 'to-fun' : ''} ${delayCls}` : '';

    // Clean poetic epigraph rendering (no raw '/' slashes, handles \n and Цитата:, animates on morph)
    if (p.is_epigraph) {
      const ep = formatEpigraph(text);
      const isOrig = activeMode === 'original';
      const origEp = isExp && !isOrig ? formatEpigraph(p.original) : null;
      renderedMap.set(p.para_id, {
        isEpigraph: true,
        plain: ep.plainLines,
        html: ep.linesHtml,
        authorPlain: ep.plainAuthor,
        authorHtml: ep.authorHtml,
      });
      return `
        <div class="epigraph-card ${isOrig ? 'epigraph-static' : ''} ${morphCls}"
             data-para-id="${esc(p.para_id)}"
             ${isOrig ? '' : `data-tap-para="${esc(p.para_id)}"`}>
          <div class="epigraph-lines" data-ep-lines="1">${ep.linesHtml}</div>
          ${ep.authorHtml ? `<span class="epigraph-author" data-ep-author="1">— ${ep.authorHtml}</span>` : ''}
          ${origEp ? `
            <div class="para-drawer" data-stop="1">
              <div class="drawer-block-label">Оригинал эпиграфа</div>
              <div class="drawer-orig-text">${origEp.linesHtml}</div>
            </div>
          ` : ''}
        </div>
      `;
    }

    const annotated = annotateParagraph(text, p.footnotes, p.para_id);
    const useDropcap = !firstProseSeen && !annotated.hasAnchorAtZero && text.length > 75 && /^[A-Za-zА-Яа-яЁё]/.test(annotated.html);
    if (!firstProseSeen) firstProseSeen = true;
    let displayHtml = annotated.html;
    if (useDropcap) {
      const restHtml = annotated.html.slice(1);
      const isStandaloneDc = /^[ \t\u00A0]+/.test(restHtml);
      const cleanRest = isStandaloneDc ? restHtml.replace(/^[ \t\u00A0]+/, '') : restHtml;
      displayHtml = `<span class="dropcap-glyph${isStandaloneDc ? ' dc-standalone' : ''}">${annotated.html.slice(0, 1)}</span>${isStandaloneDc ? '<span class="dropcap-sp"> </span>' : ''}${cleanRest}`;
    }
    renderedMap.set(p.para_id, {
      isEpigraph: false,
      hasDropcap: useDropcap,
      plain: text,
      html: displayHtml,
    });

    let openFn = null;
    if (state.openFootnoteKey && state.openFootnoteKey.startsWith(`${p.para_id}:`)) {
      const fnIdx = Number(state.openFootnoteKey.split(':')[1]);
      openFn = (p.footnotes || [])[fnIdx] || null;
    }

    const unmatchedPillsHtml = (state.showFootnotes && annotated.unmatchedIndices.length) ? `
      <div class="fn-pills-row" data-stop="1">
        ${annotated.unmatchedIndices.map(fnIdx => {
          const fn = p.footnotes[fnIdx];
          if (!fn) return '';
          const isOpen = state.openFootnoteKey === `${p.para_id}:${fnIdx}`;
          return `<button type="button" class="fn-pill ${isOpen ? 'open' : ''}" data-fn-para="${esc(p.para_id)}" data-fn-idx="${esc(String(fnIdx))}">✦ ${esc(fn.title || fn.anchor)}</button>`;
        }).join('')}
      </div>
    ` : '';

    return `
      <div class="story-para ${useDropcap ? 'dropcap' : ''} ${isExp ? 'expanded' : ''} ${isHl ? 'entity-hl' : ''} ${morphCls}" data-para-id="${esc(p.para_id)}">
        <p class="story-text ${isFun ? 'fun-prose' : ''}" data-tap-para="${esc(p.para_id)}">${displayHtml}</p>
        ${unmatchedPillsHtml}
        ${openFn ? `
          <div class="fn-card" data-stop="1">
            <div class="fn-card-head">
              <strong>${esc(openFn.title)}</strong>
              <button type="button" class="mini-action" data-close-fn="1" aria-label="Закрыть сноску">✕</button>
            </div>
            <div>${esc(openFn.note)}</div>
          </div>
        ` : ''}
        ${isExp ? `
          <div class="para-drawer" data-stop="1">
            ${activeMode !== 'original' ? `
              <div>
                <div class="drawer-block-label">Оригинал · ${esc(state.book.author)}</div>
                <div class="drawer-orig-text">${esc(p.original)}</div>
              </div>
            ` : `
              <div>
                <div class="drawer-block-label">Ясный современный</div>
                <div class="drawer-orig-text">${esc(p.modern)}</div>
              </div>
            `}
            <div class="drawer-bar">
              <div class="drawer-tags">
                ${(p.xray_refs || []).map(eid => emap.has(eid) ? `<button type="button" class="xray-tag" data-open-xray="${esc(eid)}">${esc(emap.get(eid).name)}</button>` : '').join('')}
              </div>
              <div class="drawer-actions">
                <button type="button" class="mini-action" data-save-bm="${esc(p.para_id)}">★ В закладки</button>
                <button type="button" class="mini-action" data-copy-quote="${esc(p.para_id)}">Скопировать</button>
              </div>
            </div>
          </div>
        ` : ''}
      </div>
    `;
  }).join('');

  state.renderedParaMap = renderedMap;
  state.morphAnim = false;

  // Event delegation keeps footnote links & buttons clickable right after letter-morph restores innerHTML
  proseEl.onclick = async ev => {
    const fnEl = ev.target.closest('[data-fn-para]');
    if (fnEl && proseEl.contains(fnEl)) {
      ev.stopPropagation();
      const key = `${fnEl.dataset.fnPara}:${fnEl.dataset.fnIdx}`;
      state.openFootnoteKey = state.openFootnoteKey === key ? null : key;
      renderReaderBody();
      return;
    }

    const closeFn = ev.target.closest('[data-close-fn]');
    if (closeFn && proseEl.contains(closeFn)) {
      ev.stopPropagation();
      state.openFootnoteKey = null;
      renderReaderBody();
      return;
    }

    const xrayBtn = ev.target.closest('[data-open-xray]');
    if (xrayBtn && proseEl.contains(xrayBtn)) {
      ev.stopPropagation();
      openXrayPanel(xrayBtn.dataset.openXray);
      return;
    }

    const copyBtn = ev.target.closest('[data-copy-quote]');
    if (copyBtn && proseEl.contains(copyBtn)) {
      ev.stopPropagation();
      const p = ch.paragraphs.find(x => x.para_id === copyBtn.dataset.copyQuote);
      if (!p) return;
      const modeKey = validMode(state.mode);
      const modeLabel = STYLE_MAP.get(modeKey).label;
      const quote = typeof p[modeKey] === 'string' ? p[modeKey] : p.modern;
      const txt = `${state.book.author} — «${state.book.title}» (${modeLabel}):\n«${quote}»`;
      if (navigator.clipboard?.writeText) {
        navigator.clipboard.writeText(txt).then(
          () => toast('Цитата скопирована'),
          () => toast('Не удалось скопировать цитату')
        );
      } else {
        toast('Буфер обмена недоступен');
      }
      return;
    }

    const bmBtn = ev.target.closest('[data-save-bm]');
    if (bmBtn && proseEl.contains(bmBtn)) {
      ev.stopPropagation();
      const p = ch.paragraphs.find(x => x.para_id === bmBtn.dataset.saveBm);
      if (!p) return;
      const modeKey = validMode(state.mode);
      const quote = String(typeof p[modeKey] === 'string' ? p[modeKey] : p.modern || '').trim().slice(0, 2000);
      try {
        const res = await api('/api/bookmarks', {
          method: 'POST',
          body: JSON.stringify({
            book_id: state.book.id,
            chapter_id: ch.chapter_id,
            para_id: p.para_id,
            style_mode: modeKey,
            quote_text: quote,
          }),
        });
        toast(res.deduplicated ? 'Уже в закладках — обновлено' : 'Сохранено в закладки');
      } catch {
        toast('Не удалось сохранить закладку');
      }
      return;
    }

    if (ev.target.closest('[data-stop]')) return;

    const tapEl = ev.target.closest('[data-tap-para]');
    if (tapEl && proseEl.contains(tapEl)) {
      const sel = window.getSelection();
      if (sel && sel.toString().trim().length > 0) return;
      const pid = tapEl.dataset.tapPara;
      state.expandedParaId = state.expandedParaId === pid ? null : pid;
      renderReaderBody();
    }
  };
}

/* ================= NAVIGATION, SCROLL & KEYBOARD ================= */
function updateScrollProgress() {
  const bar = document.getElementById('scrollProgress');
  if (!bar) return;
  if (state.view !== 'reader') {
    bar.style.width = '0%';
    return;
  }
  const h = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
  bar.style.width = `${Math.min(100, Math.max(0, (window.scrollY / h) * 100))}%`;
}

function handleRouteChange() {
  const route = parseHashRoute(location.hash);
  if (route.view === 'home') {
    if (state.routeKey === 'home') return;
    goHome(false);
    return;
  }
  const targetKey = route.chapterId ? `book:${route.bookId}:${route.chapterId}` : '';
  if (targetKey && state.routeKey === targetKey) return;
  closePanel();
  openBook(route.bookId, route.chapterId, {
    replaceHash: !route.chapterId,
    fromHistory: true,
  }).catch(() => toast('Не удалось открыть книгу'));
}

function stepChapter(delta) {
  if (state.view !== 'reader' || !state.book || !state.chapter) return;
  const chapters = state.book.chapters || [];
  const idx = chapters.findIndex(c => c.chapter_id === state.chapter.chapter_id);
  const target = chapters[idx + delta];
  if (target) loadChapter(target.chapter_id, true);
}

/* ================= BOOTSTRAP ================= */
async function loadBooks() {
  const data = await api('/api/books');
  state.books = data.books || [];
}

async function init() {
  const savedTheme = localStorage.getItem('yk_theme');
  if (savedTheme) {
    const ti = THEMES.findIndex(t => t.key === savedTheme);
    if (ti !== -1) state.themeIdx = ti;
  }
  applyTheme();
  applyFontSize();

  // Dynamically track navbar height into --nav-h so sticky reader topbar sits flush everywhere
  const navEl = document.getElementById('mainNavbar');
  syncNavHeight();
  if (navEl && typeof ResizeObserver !== 'undefined') {
    const ro = new ResizeObserver(() => syncNavHeight());
    ro.observe(navEl);
  }
  window.addEventListener('resize', () => {
    syncNavHeight();
    syncAllModeSliders(true);
    if (window.innerWidth > 768) {
      document.body.classList.remove('reader-bars-hidden');
    }
  }, { passive: true });

  document.getElementById('cycleThemeBtn').onclick = () => {
    state.themeIdx = (state.themeIdx + 1) % THEMES.length;
    applyTheme();
  };
  document.getElementById('openBookmarksBtn').onclick = () => openBookmarksPanel();
  document.getElementById('closePanelBtn').onclick = closePanel;
  document.getElementById('panelBackdrop').onclick = closePanel;
  document.getElementById('logoHome').onclick = ev => {
    ev.preventDefault();
    goHome(true);
  };

  // Search: debounced input + Enter + clickable submit button
  const searchInput = document.getElementById('searchInput');
  const searchSubmitBtn = document.getElementById('searchSubmitBtn');
  let searchDeb = null;

  searchInput.addEventListener('input', () => {
    clearTimeout(searchDeb);
    const val = searchInput.value.trim();
    if (val.length >= 2) {
      searchDeb = setTimeout(() => runSearch(val, false), 380);
    }
  });
  searchInput.addEventListener('keydown', ev => {
    if (ev.key === 'Enter') {
      ev.preventDefault();
      clearTimeout(searchDeb);
      runSearch(searchInput.value, true);
    }
  });
  searchSubmitBtn.onclick = () => {
    clearTimeout(searchDeb);
    if (searchInput.value.trim().length < 2) {
      searchInput.focus();
      if (searchInput.value.trim().length > 0) {
        toast('Введите минимум 2 символа для поиска');
      }
      return;
    }
    runSearch(searchInput.value, true);
  };

  // Keyboard shortcuts: Escape closes panel, 1-6 morph styles, ArrowLeft/ArrowRight navigate chapters
  document.addEventListener('keydown', ev => {
    if (ev.key === 'Escape') {
      if (isPanelOpen()) {
        ev.preventDefault();
        closePanel();
      } else if (document.activeElement === searchInput) {
        searchInput.blur();
      }
      return;
    }

    if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
    const tag = document.activeElement?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || document.activeElement?.isContentEditable) {
      return;
    }

    if (state.view !== 'reader' || isPanelOpen()) return;

    if (ev.key >= '1' && ev.key <= '6') {
      const targetStyle = STYLES[Number(ev.key) - 1];
      if (targetStyle) {
        ev.preventDefault();
        switchReaderMode(targetStyle.key);
      }
      return;
    }
    if (ev.key === 'ArrowLeft') {
      ev.preventDefault();
      stepChapter(-1);
    } else if (ev.key === 'ArrowRight') {
      ev.preventDefault();
      stepChapter(1);
    }
  });

  // Scroll progress + mobile auto-hide topbars + throttled progress persistence
  let progressSaveDeb = null;
  window.addEventListener('scroll', () => {
    updateScrollProgress();
    if (state.view !== 'reader') return;

    const y = window.scrollY;
    if (window.innerWidth <= 768 && !isPanelOpen()) {
      const delta = y - state.lastScrollY;
      if (y < 60) {
        document.body.classList.remove('reader-bars-hidden');
      } else if (delta > 12 && y > 96) {
        document.body.classList.add('reader-bars-hidden');
      } else if (delta < -10) {
        document.body.classList.remove('reader-bars-hidden');
      }
    }
    state.lastScrollY = y;

    clearTimeout(progressSaveDeb);
    progressSaveDeb = setTimeout(() => {
      const docH = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      const pct = Math.min(100, Math.max(0, Math.round((window.scrollY / docH) * 100)));
      if (Math.abs(pct - state.lastSavedPct) >= 5) {
        persistProgress();
      }
    }, 2500);
  }, { passive: true });

  window.addEventListener('hashchange', handleRouteChange);
  window.addEventListener('popstate', handleRouteChange);

  await loadBooks();

  const initialRoute = parseHashRoute(location.hash || '#/');
  if (initialRoute.view === 'book') {
    await openBook(initialRoute.bookId, initialRoute.chapterId, {
      replaceHash: true,
      fromHistory: true,
    });
  } else {
    renderHome();
  }
}

init().catch(err => {
  console.error(err);
  document.getElementById('viewRoot').innerHTML = `<div class="section-wrap"><h2>Ошибка загрузки портала</h2><p>${esc(err.message)}</p></div>`;
});
