"""HTTP mode: one MCP server process that several local clients use at the same time.

Every request is complete in itself, so the server keeps no sessions and offers no event stream.
"""

from __future__ import annotations

import hmac
import os
import re
import threading
from dataclasses import dataclass, field

import uvicorn
from mcp.server import MCPServer
from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

LOOPBACK = "127.0.0.1"
PATH = "/mcp"
HEALTH = "/healthCheck"
# Open requests get this long to finish after a stop signal.
GRACE_SECONDS = 2
# A tool that hangs in a thread cannot be cancelled, so the process ends without it.
STOP_SECONDS = 4.0
# With a port, because the MCP library refuses an origin without one.
LOCAL_ORIGIN = re.compile(r"http://(127\.0\.0\.1|localhost):[0-9]{1,5}")


@dataclass(frozen=True)
class HttpSettings:
    port: int
    token: str = field(repr=False)


def http_settings(prefix: str) -> HttpSettings | None:
    """Settings of the HTTP mode, or None for stdio.

    They come from the process environment only. Call this before anything loads a `.env` file, because such a file
    must not be able to turn the mode on or to choose the port or the bearer.
    """
    # Taken out of the environment, so that no child process gets it.
    token = os.environ.pop(f"{prefix}_TOKEN", "").strip()
    transport = os.environ.get(f"{prefix}_TRANSPORT", "").strip() or "stdio"
    if transport == "stdio":
        return None
    if transport != "http":
        raise ValueError(f"{prefix}_TRANSPORT must be stdio or http.")
    if not token:
        raise ValueError(f"HTTP mode needs a bearer in {prefix}_TOKEN.")
    if os.environ.get(f"{prefix}_HOST", LOOPBACK) != LOOPBACK:
        raise ValueError(f"{prefix}_HOST must be {LOOPBACK}.")
    port = os.environ.get(f"{prefix}_PORT", "")
    if not (port.isascii() and port.isdigit() and 0 < int(port) < 65536):
        raise ValueError(f"HTTP mode needs a port in {prefix}_PORT.")
    return HttpSettings(int(port), token)


class Guard:
    """Refuses a request by its headers, before any of its body is read."""

    def __init__(self, app: ASGIApp, settings: HttpSettings) -> None:
        self.app = app
        self.hosts = [f"{name}:{settings.port}" for name in (LOOPBACK, "localhost")]
        self.authorization = f"Bearer {settings.token}".encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        app = self.app
        if scope["type"] == "http":
            app = self.refusal(scope) or app
        await app(scope, receive, send)

    def refusal(self, scope: Scope) -> PlainTextResponse | None:
        headers = Headers(scope=scope)
        hosts = headers.getlist("host")
        if len(hosts) != 1 or hosts[0].lower() not in self.hosts:
            return PlainTextResponse("wrong host", 421)
        if any(not LOCAL_ORIGIN.fullmatch(origin) for origin in headers.getlist("origin")):
            return PlainTextResponse("wrong origin", 403)
        if scope["path"] == HEALTH:
            return PlainTextResponse("ok")
        given = [value.encode("latin-1") for value in headers.getlist("authorization")]
        if len(given) != 1 or not hmac.compare_digest(given[0], self.authorization):
            return PlainTextResponse("wrong bearer", 401, {"WWW-Authenticate": "Bearer"})
        if scope["path"] == PATH and scope["method"] != "POST":
            return PlainTextResponse("only POST", 405, {"Allow": "POST"})
        return None


class _Server(uvicorn.Server):
    async def shutdown(self, sockets=None) -> None:
        deadline = threading.Timer(STOP_SECONDS, os._exit, (0,))
        deadline.daemon = True
        deadline.start()
        await super().shutdown(sockets)


def run_http(server: MCPServer, settings: HttpSettings) -> None:
    app = server.streamable_http_app(streamable_http_path=PATH, stateless_http=True, host=LOOPBACK)
    config = uvicorn.Config(
        Guard(app, settings),
        host=LOOPBACK,
        port=settings.port,
        ws="none",
        log_level="warning",
        access_log=False,
        proxy_headers=False,
        timeout_graceful_shutdown=GRACE_SECONDS,
    )
    _Server(config).run()
