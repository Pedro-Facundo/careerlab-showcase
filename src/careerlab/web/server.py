from __future__ import annotations

import ipaddress
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from careerlab.web import render
from careerlab.web.data import DataUnavailable, apply_filters, load_detail, load_overview

LOGGER = logging.getLogger("careerlab.web")
FINGERPRINT_RE = re.compile(r"^/vaga/([0-9a-fA-F]{8,128})$")
PACKAGE_RE = re.compile(r"^/pacote/([0-9a-fA-F]{8,128})$")
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def make_handler(database_path: Path):
    class Handler(BaseHTTPRequestHandler):
        server_version = "CareerLabWeb"
        sys_version = ""

        def _send(self, status: int, html: str) -> None:
            body = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            for key, value in SECURITY_HEADERS.items():
                self.send_header(key, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _route(self) -> None:
            url = urlsplit(self.path)
            try:
                if url.path == "/saude":
                    load_overview(database_path)
                    return self._send(200, "ok")
                if url.path == "/":
                    qs = parse_qs(url.query)
                    get = lambda k: (qs.get(k) or [""])[0][:100]
                    filters = {
                        "q": get("q"), "source": get("source"),
                        "match_band": get("match_band"), "transition": get("transition"),
                        "review": get("review") == "1",
                    }
                    overview = load_overview(database_path)
                    rows = apply_filters(
                        overview.jobs, q=filters["q"], source=filters["source"],
                        match_band=filters["match_band"], transition=filters["transition"],
                        review_only=filters["review"],
                    )
                    return self._send(200, render.list_page(overview, rows, filters))
                if url.path == "/revisar":
                    from careerlab.reports import load_review_queue

                    return self._send(200, render.review_page(load_review_queue(database_path)))
                if url.path == "/candidaturas":
                    from careerlab.reports import load_application_report

                    return self._send(200, render.applications_page(load_application_report(database_path)))
                pkg = PACKAGE_RE.match(url.path)
                if pkg:
                    from careerlab.web.data import load_package

                    fingerprint = pkg.group(1).lower()
                    return self._send(200, render.package_page(fingerprint, load_package(database_path, fingerprint)))
                match = FINGERPRINT_RE.match(url.path)
                if match:
                    detail = load_detail(database_path, match.group(1).lower())
                    if detail is None:
                        return self._send(404, render.not_found_page())
                    return self._send(200, render.detail_page(detail))
                return self._send(404, render.not_found_page())
            except DataUnavailable as exc:
                LOGGER.warning("dados indisponíveis: %s", exc)
                return self._send(503, render.error_page(str(exc)))
            except Exception:  # noqa: BLE001 - nunca vazar detalhes ao navegador
                LOGGER.exception("erro interno")
                return self._send(500, render.error_page("erro interno"))

        def do_GET(self) -> None:  # noqa: N802
            self._route()

        do_HEAD = do_GET  # noqa: N815

        def _deny(self) -> None:
            body = b"Somente leitura."
            self.send_response(405)
            self.send_header("Allow", "GET, HEAD")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_POST = do_PUT = do_DELETE = do_PATCH = _deny  # noqa: N815

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            # Sem caminho, query, cabeçalhos ou IP: só método e código.
            code = args[1] if len(args) > 1 else "-"
            LOGGER.info("%s -> %s", self.command, code)

    return Handler


def create_server(database_path: Path, host: str = "127.0.0.1", port: int = 18770) -> ThreadingHTTPServer:
    if not _is_loopback(host):
        raise ValueError("a tela privada só pode escutar em loopback (127.0.0.1)")
    return ThreadingHTTPServer((host, port), make_handler(Path(database_path)))


def serve(database_path: Path, host: str = "127.0.0.1", port: int = 18770) -> None:
    server = create_server(database_path, host, port)
    LOGGER.info("CareerLab web em http://%s:%s (somente leitura)", host, server.server_address[1])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
