"""HTTP mode: one MCP server process that several local clients use at the same time.

Every request is complete in itself, so the server keeps no sessions and offers no event stream.
"""

from __future__ import annotations

import asyncio
import hmac
import logging
import os
import re
import sys
import threading
from dataclasses import dataclass, field

import uvicorn
from mcp.server import MCPServer
from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

# The one that uvicorn sets up.
logger = logging.getLogger("uvicorn.error")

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


if sys.platform == "win32":
    # Windows gives these errors for a connection that was reset or given up before the accept.
    RESET = (64, 1236)
    # At most one line in this time, because a fault can stay, or come and go.
    LOG_SECONDS = 60

    class _Accept(asyncio.Future):
        """The next connection of a listener."""

        attempt: asyncio.Future | None = None

        def cancel(self, msg=None) -> bool:
            if self.attempt is not None:
                self.attempt.cancel(msg)
            return super().cancel(msg)

    class _Proactor(asyncio.IocpProactor):
        """Goes on after a failed accept.

        A client that resets its connection at once makes the accept fail. The event loop then
        closes the listening socket, so any local process could end the service for everyone.
        """

        quiet_until = 0.0

        def accept(self, listener) -> asyncio.Future:
            loop = asyncio.get_running_loop()
            result = _Accept(loop=loop)
            start = super().accept
            failures = 0

            def failed(error: OSError) -> None:
                nonlocal failures
                failures += 1
                if listener.fileno() == -1:
                    result.set_exception(error)
                    return
                # Each waiting connection that was reset fails once, so go on at once. Any other
                # fault can stay: it must not keep the processor busy, and the log has to show it.
                reset = isinstance(error, ConnectionError) or error.winerror in RESET
                wait = 0 if reset and failures % 1000 else 0.1
                if wait and loop.time() >= self.quiet_until:
                    self.quiet_until = loop.time() + LOG_SECONDS
                    logger.warning("accepting a connection failed, trying again: %s", error)
                loop.call_later(wait, again)

            def done(attempt: asyncio.Future) -> None:
                if result.done() or attempt.cancelled():
                    if not attempt.cancelled() and attempt.exception() is None:
                        attempt.result()[0].close()
                    return
                error = attempt.exception()
                if error is None:
                    result.set_result(attempt.result())
                elif isinstance(error, OSError):
                    failed(error)
                else:
                    result.set_exception(error)

            def again() -> None:
                if result.done():
                    return
                try:
                    result.attempt = start(listener)
                except OSError as error:
                    failed(error)
                else:
                    result.attempt.add_done_callback(done)

            again()
            return result


def _report(loop: asyncio.AbstractEventLoop, context: dict) -> None:
    # Python has a helper task for each accept, and would log an error for each one that failed.
    task = context.get("future")
    name = task.get_coro().__qualname__ if isinstance(task, asyncio.Task) else ""
    helper = name.startswith("IocpProactor.accept.")
    if not (helper and isinstance(context.get("exception"), OSError)):
        loop.default_exception_handler(context)


def new_event_loop() -> asyncio.AbstractEventLoop:
    if sys.platform != "win32":
        return asyncio.new_event_loop()
    loop = asyncio.ProactorEventLoop(_Proactor())
    loop.set_exception_handler(_report)
    return loop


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
        loop=f"{__name__}:new_event_loop",
        ws="none",
        log_level="warning",
        access_log=False,
        proxy_headers=False,
        timeout_graceful_shutdown=GRACE_SECONDS,
    )
    _Server(config).run()
