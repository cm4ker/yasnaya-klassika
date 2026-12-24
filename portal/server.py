"""Zero-dependency Python 3.12 ThreadingHTTPServer + SQLite backend for the 'Ясная классика' portal."""
import argparse
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import mimetypes
from pathlib import Path
import re
import sys
import threading
import time
from urllib.parse import parse_qs, unquote, urlparse

import db

mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("image/svg+xml", ".svg")

PORTAL_DIR = Path(__file__).resolve().parent
STATIC_DIR = PORTAL_DIR / "static"
STATIC_DIR_RESOLVED = STATIC_DIR.resolve()

MAX_BODY_BYTES = 16384
MAX_SEARCH_LEN = db.MAX_SEARCH_LEN
MAX_QUOTE_LEN = db.MAX_QUOTE_LEN
ALLOWED_MODES = db.ALLOWED_MODES
REQUEST_TIMEOUT_SEC = 15.0
MAX_CONCURRENT_REQUESTS = 32
RATE_LIMIT_MAX_WRITES = 60
RATE_LIMIT_WINDOW_SEC = 60.0

ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
WILDCARD_HOSTS = frozenset({"0.0.0.0", "::", ""})
WINDOWS_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)
WINDOWS_ILLEGAL_CHARS = frozenset('<>:"/\\|?*')

CSP_HEADER = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self'; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)


class _HTTPError(Exception):
    def __init__(self, status: int, message: str, *, close: bool = False):
        super().__init__(message)
        self.status = status
        self.message = message
        self.close = close


class WriteRateLimiter:
    """Thread-safe in-memory per-IP sliding-window write rate limiter."""

    def __init__(
        self,
        max_requests: int = RATE_LIMIT_MAX_WRITES,
        window_sec: float = RATE_LIMIT_WINDOW_SEC,
    ):
        self.max_requests = max_requests
        self.window_sec = window_sec
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}

    def allow(self, client_ip: str) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self.window_sec
        with self._lock:
            if len(self._hits) > 1000:
                stale = [k for k, dq in self._hits.items() if not dq or dq[-1] <= cutoff]
                for k in stale:
                    del self._hits[k]
            dq = self._hits.setdefault(client_ip, deque())
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= self.max_requests:
                retry_after = max(1, int(math.ceil(self.window_sec - (now - dq[0]))))
                return False, retry_after
            dq.append(now)
            return True, 0


def build_allowed_hosts(bind_host: str, port: int) -> set[str]:
    hosts: set[str] = {
        f"127.0.0.1:{port}",
        f"localhost:{port}",
        f"[::1]:{port}",
    }
    if port == 80:
        hosts.update({"127.0.0.1", "localhost", "[::1]"})

    normalized = bind_host.strip().lower()
    if normalized and normalized not in LOOPBACK_HOSTS and normalized not in WILDCARD_HOSTS:
        host_fmt = f"[{normalized}]" if (":" in normalized and not normalized.startswith("[")) else normalized
        hosts.add(f"{host_fmt}:{port}")
        if port == 80:
            hosts.add(host_fmt)
    return hosts


def resolve_static_path(raw_path: str) -> Path | None:
    """Strictly validate raw `/static/...` URL path before any filesystem access."""
    if not raw_path.startswith("/static/"):
        return None
    raw_rel = raw_path[len("/static/"):]
    if not raw_rel or raw_rel.startswith("/") or raw_rel.startswith("\\"):
        return None

    clean_segments: list[str] = []
    for raw_seg in raw_rel.split("/"):
        if not raw_seg:
            return None
        seg = unquote(raw_seg)
        if not seg or seg in (".", ".."):
            return None
        if seg.startswith("/") or seg.startswith("\\"):
            return None
        if seg.endswith(".") or seg.endswith(" "):
            return None
        for ch in seg:
            code = ord(ch)
            if code < 32 or code == 127 or ch in WINDOWS_ILLEGAL_CHARS:
                return None
        stem = seg.split(".", 1)[0].rstrip(" ").upper()
        if stem in WINDOWS_RESERVED_NAMES:
            return None
        clean_segments.append(seg)

    try:
        target = STATIC_DIR.joinpath(*clean_segments).resolve(strict=False)
    except (OSError, ValueError):
        return None

    if not target.is_relative_to(STATIC_DIR_RESOLVED) or target == STATIC_DIR_RESOLVED:
        return None
    return target


def _reject_json_constant(token: str):
    raise ValueError(f"Non-standard JSON constant not allowed: {token}")


def _validate_id(value, field_name: str) -> str:
    if not isinstance(value, str) or not ID_RE.match(value):
        raise _HTTPError(400, f"Invalid {field_name}")
    return value


def _validate_mode(value) -> str:
    if not isinstance(value, str) or value not in ALLOWED_MODES:
        raise _HTTPError(400, "Invalid style_mode")
    return value


def _validate_scroll_pct(value) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _HTTPError(400, "Invalid scroll_pct")
    pct = float(value)
    if not math.isfinite(pct) or pct < 0.0 or pct > 100.0:
        raise _HTTPError(400, "scroll_pct must be between 0 and 100")
    return pct


def _validate_quote_text(value) -> str:
    if not isinstance(value, str):
        raise _HTTPError(400, "Invalid quote_text")
    cleaned = value.strip()
    if not cleaned:
        raise _HTTPError(400, "quote_text must not be empty")
    if len(cleaned) > MAX_QUOTE_LEN:
        raise _HTTPError(400, f"quote_text exceeds {MAX_QUOTE_LEN} characters")
    return cleaned


class PortalHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64

    def __init__(
        self,
        server_address,
        handler_class,
        *,
        bind_host: str = "127.0.0.1",
        max_concurrent: int = MAX_CONCURRENT_REQUESTS,
        rate_limiter: WriteRateLimiter | None = None,
        db_path: Path = db.DB_PATH,
    ):
        super().__init__(server_address, handler_class)
        actual_port = int(self.server_address[1])
        self.bind_host = bind_host
        self.allowed_hosts = build_allowed_hosts(bind_host, actual_port)
        self.allowed_origins = {f"http://{h}" for h in self.allowed_hosts}
        self.rate_limiter = rate_limiter or WriteRateLimiter()
        self.db_path = db_path
        self._conn_sem = threading.BoundedSemaphore(max_concurrent)

    def process_request(self, request, client_address):
        if not self._conn_sem.acquire(timeout=0.5):
            try:
                request.settimeout(2.0)
                body = b'{"error":"Server busy"}'
                resp = (
                    b"HTTP/1.1 503 Service Unavailable\r\n"
                    b"Server: YasnayaKlassika\r\n"
                    b"Content-Type: application/json; charset=utf-8\r\n"
                    b"X-Content-Type-Options: nosniff\r\n"
                    b"Connection: close\r\n"
                    + f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
                    + body
                )
                request.sendall(resp)
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return

        t = threading.Thread(
            target=self._guarded_process_request_thread,
            args=(request, client_address),
            daemon=self.daemon_threads,
        )
        t.start()

    def _guarded_process_request_thread(self, request, client_address):
        try:
            self.process_request_thread(request, client_address)
        finally:
            self._conn_sem.release()

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, TimeoutError)):
            return
        print(f"[portal] unhandled socket error from {client_address}", file=sys.stderr, flush=True)


class PortalHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = REQUEST_TIMEOUT_SEC

    def version_string(self) -> str:
        return "YasnayaKlassika"

    def log_message(self, fmt, *args):
        print(f"[portal] {self.address_string()} - {fmt % args}", flush=True)

    def _send_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", CSP_HEADER)

    def send_error(self, code, message=None, explain=None):
        """Override default HTML error page to return clean JSON with security headers."""
        try:
            self.send_json({"error": "Request error"}, status=int(code), close=True)
        except OSError:
            pass

    def send_json(
        self,
        payload,
        status: int = 200,
        *,
        extra_headers: dict[str, str] | None = None,
        close: bool = False,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        if close:
            self.close_connection = True
        self.send_response(status)
        self._send_security_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if close:
            self.send_header("Connection", "close")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        if getattr(self, "command", "") != "HEAD":
            self.wfile.write(body)

    def send_no_content(self) -> None:
        self.send_response(204)
        self._send_security_headers()
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()

    def send_file(self, path: Path, *, head_only: bool = False) -> None:
        try:
            if not path.exists() or not path.is_file():
                self.send_json({"error": "Not found"}, 404)
                return
            data = path.read_bytes()
        except OSError:
            self.send_json({"error": "Not found"}, 404)
            return

        ctype, _ = mimetypes.guess_type(str(path))
        if not ctype:
            ctype = "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"

        self.send_response(200)
        self._send_security_headers()
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        cache = (
            "public, max-age=3600"
            if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".svg")
            else "no-cache"
        )
        self.send_header("Cache-Control", cache)
        self.end_headers()
        if not head_only:
            self.wfile.write(data)

    def _check_host(self) -> None:
        hosts = self.headers.get_all("Host") or []
        if len(hosts) != 1:
            raise _HTTPError(403, "Forbidden host", close=True)
        host = hosts[0].strip().lower()
        if host not in self.server.allowed_hosts:
            raise _HTTPError(403, "Forbidden host", close=True)

    def _check_csrf(self) -> None:
        ct_values = self.headers.get_all("Content-Type") or []
        if len(ct_values) != 1:
            raise _HTTPError(415, "Content-Type must be application/json", close=True)
        media_type = ct_values[0].split(";", 1)[0].strip().lower()
        if media_type != "application/json":
            raise _HTTPError(415, "Content-Type must be application/json", close=True)

        origins = self.headers.get_all("Origin") or []
        if len(origins) > 1:
            raise _HTTPError(403, "Forbidden origin", close=True)
        if len(origins) == 1:
            origin = origins[0].strip().lower()
            if origin not in self.server.allowed_origins:
                raise _HTTPError(403, "Forbidden origin", close=True)

        sfs_values = self.headers.get_all("Sec-Fetch-Site") or []
        if len(sfs_values) > 1:
            raise _HTTPError(403, "Forbidden request origin", close=True)
        if len(sfs_values) == 1:
            sfs = sfs_values[0].strip().lower()
            if sfs not in ("same-origin", "none"):
                raise _HTTPError(403, "Cross-site request blocked", close=True)

    def _check_rate_limit(self) -> None:
        client_ip = self.client_address[0] if self.client_address else "unknown"
        allowed, retry_after = self.server.rate_limiter.allow(client_ip)
        if not allowed:
            self.send_json(
                {"error": "Too many requests"},
                status=429,
                extra_headers={"Retry-After": str(retry_after)},
                close=True,
            )
            raise _HTTPError(-1, "")  # Sentinel: response already sent

    def read_json_body(self) -> dict:
        if self.headers.get("Transfer-Encoding") is not None:
            raise _HTTPError(411, "Transfer-Encoding is not supported", close=True)

        cl_values = self.headers.get_all("Content-Length") or []
        if len(cl_values) == 0:
            raise _HTTPError(411, "Content-Length required", close=True)
        if len(cl_values) > 1:
            raise _HTTPError(400, "Invalid Content-Length", close=True)

        try:
            length = int(cl_values[0].strip())
        except ValueError:
            raise _HTTPError(400, "Invalid Content-Length", close=True)

        if length < 0:
            raise _HTTPError(400, "Invalid Content-Length", close=True)
        if length > MAX_BODY_BYTES:
            raise _HTTPError(413, "Request body too large", close=True)
        if length == 0:
            raise _HTTPError(400, "Empty JSON body")

        raw = self.rfile.read(length)
        if len(raw) != length:
            raise _HTTPError(400, "Incomplete request body", close=True)

        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise _HTTPError(400, "Body must be valid UTF-8")

        try:
            parsed = json.loads(text, parse_constant=_reject_json_constant)
        except ValueError:
            raise _HTTPError(400, "Invalid JSON body")

        if not isinstance(parsed, dict):
            raise _HTTPError(400, "JSON body must be an object")
        return parsed

    def _split_route_segments(self, raw_path: str) -> list[str]:
        """Split raw URL path on '/' BEFORE unquoting each segment."""
        return [unquote(seg) for seg in raw_path.split("/") if seg]

    def _handle_get_or_head(self, *, head_only: bool) -> None:
        self._check_host()
        parsed = urlparse(self.path)
        raw_path = parsed.path
        qs = parse_qs(parsed.query)
        db_path = self.server.db_path

        # Static assets (validated strictly before unquote / Path operations)
        if raw_path == "/static" or raw_path.startswith("/static/"):
            target = resolve_static_path(raw_path)
            if target is None:
                self.send_json({"error": "Forbidden"}, 403)
                return
            self.send_file(target, head_only=head_only)
            return

        if raw_path == "/favicon.ico":
            fav = STATIC_DIR_RESOLVED / "favicon.ico"
            if fav.is_file():
                self.send_file(fav, head_only=head_only)
            else:
                self.send_no_content()
            return

        parts = self._split_route_segments(raw_path)

        # REST API
        if parts and parts[0] == "api":
            if parts == ["api", "books"]:
                self.send_json({"books": db.list_books(db_path)})
                return

            if parts == ["api", "bookmarks"]:
                self.send_json({"bookmarks": db.list_bookmarks(db_path)})
                return

            if parts == ["api", "search"]:
                q = (qs.get("q") or [""])[0]
                q_clean = q.strip()
                if len(q_clean) > MAX_SEARCH_LEN:
                    raise _HTTPError(400, f"Search query exceeds {MAX_SEARCH_LEN} characters")
                if len(q_clean) < 2:
                    self.send_json({"results": []})
                    return
                self.send_json({"results": db.search_library(q_clean, db_path)})
                return

            if len(parts) == 3 and parts[1] == "books":
                book_id = _validate_id(parts[2], "book_id")
                book = db.get_book_detail(book_id, db_path)
                if not book:
                    self.send_json({"error": "Book not found"}, 404)
                else:
                    self.send_json(book)
                return

            if len(parts) == 5 and parts[1] == "books" and parts[3] == "chapters":
                book_id = _validate_id(parts[2], "book_id")
                chapter_id = _validate_id(parts[4], "chapter_id")
                ch = db.get_chapter_payload(book_id, chapter_id, db_path)
                if not ch:
                    self.send_json({"error": "Chapter not found"}, 404)
                else:
                    self.send_json(ch)
                return

            # Never mask unknown /api/* endpoints with SPA index.html
            self.send_json({"error": "Not found"}, 404)
            return

        # SPA entrypoint for / and client routes
        self.send_file(STATIC_DIR_RESOLVED / "index.html", head_only=head_only)

    def _dispatch(self, fn) -> None:
        try:
            fn()
        except _HTTPError as e:
            if e.status > 0:
                self.send_json({"error": e.message}, e.status, close=e.close)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except Exception:
            print(f"[portal] internal error handling {self.command} {self.path}", file=sys.stderr, flush=True)
            try:
                self.send_json({"error": "Internal server error"}, 500, close=True)
            except OSError:
                pass

    def do_GET(self):
        self._dispatch(lambda: self._handle_get_or_head(head_only=False))

    def do_HEAD(self):
        self._dispatch(lambda: self._handle_get_or_head(head_only=True))

    def do_POST(self):
        def _handle():
            self._check_host()
            self._check_csrf()
            self._check_rate_limit()

            parsed = urlparse(self.path)
            parts = self._split_route_segments(parsed.path)
            if parts not in (["api", "progress"], ["api", "bookmarks"]):
                self.send_json({"error": "Not found"}, 404, close=True)
                return

            body = self.read_json_body()
            db_path = self.server.db_path

            if parts == ["api", "progress"]:
                book_id = _validate_id(body.get("book_id"), "book_id")
                chapter_id = _validate_id(body.get("chapter_id"), "chapter_id")
                style_mode = _validate_mode(body.get("style_mode", "modern"))
                scroll_pct = _validate_scroll_pct(body.get("scroll_pct", 0))

                ok = db.save_progress(book_id, chapter_id, style_mode, scroll_pct, db_path)
                if not ok:
                    self.send_json({"error": "Chapter not found"}, 404)
                    return
                self.send_json({"ok": True})
                return

            if parts == ["api", "bookmarks"]:
                book_id = _validate_id(body.get("book_id"), "book_id")
                chapter_id = _validate_id(body.get("chapter_id"), "chapter_id")
                para_id = _validate_id(body.get("para_id"), "para_id")
                style_mode = _validate_mode(body.get("style_mode"))
                quote_text = _validate_quote_text(body.get("quote_text"))

                try:
                    bm_id, created = db.add_bookmark(
                        book_id, chapter_id, para_id, style_mode, quote_text, db_path
                    )
                except db.NotFoundError:
                    self.send_json({"error": "Paragraph not found"}, 404)
                    return
                except db.LimitExceededError:
                    self.send_json({"error": "Bookmark limit reached"}, 409)
                    return

                self.send_json(
                    {"id": bm_id, "ok": True, "deduplicated": not created},
                    201 if created else 200,
                )
                return

        self._dispatch(_handle)

    def do_DELETE(self):
        def _handle():
            self._check_host()
            self._check_csrf()
            self._check_rate_limit()

            parsed = urlparse(self.path)
            parts = self._split_route_segments(parsed.path)
            if len(parts) == 3 and parts[0] == "api" and parts[1] == "bookmarks":
                raw_id = parts[2]
                if not raw_id.isdigit():
                    self.send_json({"error": "Invalid bookmark id"}, 400)
                    return
                bm_id = int(raw_id)
                if bm_id <= 0 or bm_id > 9223372036854775807:
                    self.send_json({"error": "Invalid bookmark id"}, 400)
                    return
                deleted = db.delete_bookmark(bm_id, self.server.db_path)
                if not deleted:
                    self.send_json({"error": "Bookmark not found"}, 404)
                    return
                self.send_json({"ok": True})
                return

            self.send_json({"error": "Not found"}, 404)

        self._dispatch(_handle)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()

    if args.host.strip().lower() not in LOOPBACK_HOSTS:
        print(
            f"[portal] WARNING: Binding to non-loopback address '{args.host}' exposes "
            "unauthenticated bookmarks and reading progress over plaintext HTTP. "
            "Use 127.0.0.1 unless you intentionally want LAN/remote exposure.",
            file=sys.stderr,
            flush=True,
        )

    db.init_db()
    srv = PortalHTTPServer((args.host, args.port), PortalHandler, bind_host=args.host)
    print(f"Ясная классика Portal running at http://{args.host}:{args.port}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
