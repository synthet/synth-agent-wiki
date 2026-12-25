"""The HTTP mode, tested through real server processes on loopback."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import http.client
import json
import os
import select
import signal
import socket
import struct
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import httpx2
import pytest
from conftest import unwrap_tool
from mcp import Client, StdioServerParameters
from mcp.client.streamable_http import streamable_http_client

import llmwiki
from llmwiki.config import load_dotenv
from llmwiki.http_mode import new_event_loop
from llmwiki.service import WikiService

TOKEN = "test-bearer"
# Local, but refused on purpose. See the HTTP mode in docs/mcp-and-editors.md.
STRICT_ORIGINS = (
    "http://localhost",
    "http://127.0.0.1",
    "https://localhost:7000",
    "https://127.0.0.1:7000",
    "http://[::1]:7000",
)
SLOW_SERVER = """
import time
from mcp.server import MCPServer
from llmwiki.http_mode import http_settings, run_http

server = MCPServer("slow")

@server.tool()
def wait(seconds: float) -> str:
    time.sleep(seconds)
    return "waited"

run_http(server, http_settings("LLMWIKI_MCP"))
"""


def environment(**settings: str) -> dict[str, str]:
    env = {name: value for name, value in os.environ.items() if not name.startswith("LLMWIKI_")}
    return env | {f"LLMWIKI_MCP_{name}": value for name, value in settings.items()}


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wiki_command(root: Path) -> list[str]:
    return [sys.executable, "-m", "llmwiki.cli", "--root", str(root), "mcp"]


@contextmanager
def running(command: list[str], port: int, cwd: Path | None = None):
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    env = environment(TRANSPORT="http", PORT=str(port), TOKEN=TOKEN)
    process = subprocess.Popen(command, env=env, cwd=cwd, stdin=subprocess.DEVNULL, creationflags=flags)
    try:
        deadline = time.monotonic() + 30
        while True:
            try:
                assert request(port, "GET", "/healthCheck", {}) == (200, "ok")
                break
            except OSError:
                assert process.poll() is None and time.monotonic() < deadline, "the server did not start"
                time.sleep(0.05)
        yield process
    finally:
        process.kill()
        process.wait()


def request(port: int, method: str, path: str, headers: dict[str, str]) -> tuple[int, str]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request(method, path, headers=headers)
        response = connection.getresponse()
        return response.status, response.read().decode()
    finally:
        connection.close()


@contextmanager
def dotenv_everywhere(tmp_path: Path, text: str):
    """A wiki whose root, working directory and parent folder all have the same .env file."""
    root = tmp_path / "wiki"
    work = tmp_path / "parent" / "work"
    work.mkdir(parents=True)
    WikiService.init(root)
    for folder in (root, work, work.parent):
        (folder / ".env").write_text(text, encoding="utf-8")
    yield root, work


@pytest.fixture
def wiki_server(tmp_path: Path):
    WikiService.init(tmp_path)
    port = free_port()
    with running(wiki_command(tmp_path), port):
        yield tmp_path, port


def connect(port: int) -> tuple[httpx2.AsyncClient, Client]:
    http_client = httpx2.AsyncClient(headers={"Authorization": f"Bearer {TOKEN}"}, timeout=30)
    return http_client, Client(streamable_http_client(f"http://127.0.0.1:{port}/mcp", http_client=http_client))


@pytest.mark.parametrize(
    ("settings", "named"),
    [
        ({"PORT": "1"}, "LLMWIKI_MCP_TOKEN"),
        ({"PORT": "1", "TOKEN": "  "}, "LLMWIKI_MCP_TOKEN"),
        ({"TOKEN": TOKEN}, "LLMWIKI_MCP_PORT"),
        ({"TOKEN": TOKEN, "PORT": "70000"}, "LLMWIKI_MCP_PORT"),
        ({"TOKEN": TOKEN, "PORT": "1", "HOST": "0.0.0.0"}, "LLMWIKI_MCP_HOST"),
        ({"TOKEN": TOKEN, "PORT": "1", "TRANSPORT": "htp"}, "LLMWIKI_MCP_TRANSPORT"),
    ],
)
def test_http_mode_refuses_to_start_without_complete_settings(tmp_path: Path, settings: dict[str, str], named: str):
    # The file has everything that is missing, and must not help.
    dotenv = f"LLMWIKI_MCP_TOKEN={TOKEN}\nLLMWIKI_MCP_PORT={free_port()}\n"
    with dotenv_everywhere(tmp_path, dotenv) as (root, work):
        env = environment(**{"TRANSPORT": "http"} | settings)
        done = subprocess.run(wiki_command(root), env=env, cwd=work, capture_output=True, text=True, timeout=30)
    assert done.returncode == 2
    assert named in done.stderr
    assert TOKEN not in done.stderr


def test_a_dotenv_file_cannot_choose_the_port_or_the_bearer(tmp_path: Path):
    port, other = free_port(), free_port()
    dotenv = f"LLMWIKI_MCP_TOKEN=stolen\nLLMWIKI_MCP_PORT={other}\nLLMWIKI_MCP_HOST=0.0.0.0\n"
    with dotenv_everywhere(tmp_path, dotenv) as (root, work), running(wiki_command(root), port, work):
        assert request(port, "POST", "/mcp", {"Authorization": "Bearer stolen"})[0] == 401
        assert request(port, "POST", "/mcp", {"Authorization": f"Bearer {TOKEN}"})[0] not in (401, 403, 421)


@pytest.mark.asyncio
async def test_a_dotenv_file_cannot_turn_http_on_and_stdio_stays_the_default(tmp_path: Path):
    port = free_port()
    dotenv = f"LLMWIKI_MCP_TRANSPORT=http\nLLMWIKI_MCP_TOKEN={TOKEN}\nLLMWIKI_MCP_PORT={port}\n"
    with dotenv_everywhere(tmp_path, dotenv) as (root, work):
        command, *args = wiki_command(root)
        stdio = StdioServerParameters(command=command, args=args, env=environment(), cwd=work)
        # A server in HTTP mode would never answer here.
        async with asyncio.timeout(30), Client(stdio) as client:
            assert (await client.list_tools()).tools
            with pytest.raises(OSError):
                request(port, "GET", "/healthCheck", {})


@pytest.mark.parametrize("method", ["POST", "GET", "DELETE"])
def test_wrong_host_origin_or_bearer_is_refused(wiki_server, method: str):
    _, port = wiki_server
    bearer = {"Authorization": f"Bearer {TOKEN}"}

    def status(headers: dict[str, str], path: str = "/mcp") -> int:
        return request(port, method, path, headers)[0]

    for host in ("evil.example", f"evil.example:{port}", "127.0.0.1", f"127.0.0.1:{port + 1}", ""):
        assert status(bearer | {"Host": host}) == 421
    foreign = ("https://evil.example", "http://localhost.evil.example", f"http://127.0.0.1:{port}@evil.example", "null")
    for origin in foreign + STRICT_ORIGINS:
        assert status(bearer | {"Origin": origin}) == 403
    for wrong in ({}, *({"Authorization": value} for value in ("", TOKEN, "Bearer", "Bearer wrong", f"Basic {TOKEN}"))):
        assert status(wrong) == 401
        assert status(wrong, "/other") == 401
    # The health path needs no bearer, but it is not open to foreign pages.
    assert status({"Host": "evil.example"}, "/healthCheck") == 421
    # With everything right, only POST is served.
    allowed = status(bearer | {"Origin": "http://localhost:7000", "Host": f"localhost:{port}"})
    assert allowed == (400 if method == "POST" else 405)


def test_a_complete_call_needs_a_local_origin_with_a_port(wiki_server):
    _, port = wiki_server
    client = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "page", "version": "1"}}
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": client})
    headers = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/json, text/event-stream"}

    def call(origin: dict[str, str]) -> tuple[int, str]:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            connection.request("POST", "/mcp", body, headers | {"Content-Type": "application/json"} | origin)
            response = connection.getresponse()
            return response.status, response.read().decode()
        finally:
            connection.close()

    for good in ({}, {"Origin": "http://localhost:7000"}, {"Origin": "http://127.0.0.1:80"}):
        assert call(good)[0] == 200
    # The text shows that the guard refuses it, not the library behind it.
    for origin in STRICT_ORIGINS:
        assert call({"Origin": origin}) == (403, "wrong origin")


def test_a_request_is_refused_before_its_body_arrives(wiki_server):
    _, port = wiki_server
    head = f"POST /mcp HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Length: 1000000\r\n\r\n"
    with socket.create_connection(("127.0.0.1", port), timeout=10) as connection:
        connection.sendall(head.encode())
        assert connection.recv(100).startswith(b"HTTP/1.1 401")


# The picture from the Synth icon family.
ICON = "d1cd610a07d07633062767ec06c9f38d3d18d9722dc65ddcd855c037032397e4"


def check_server_info(client: Client) -> None:
    assert client.server_info.version == llmwiki.__version__
    [icon] = client.server_info.icons
    kind, image = icon.src.split(",", 1)
    assert (kind, icon.mime_type, icon.sizes) == ("data:image/png;base64", "image/png", None)
    assert hashlib.sha256(base64.b64decode(image)).hexdigest() == ICON
    assert not list(Path(llmwiki.__file__).parent.glob("*.png")), "a package can miss it"
    # Newer clients get the server info with every answer.
    assert len(icon.src) < 2000


@pytest.mark.asyncio
async def test_http_has_the_same_tools_as_stdio_and_stays_read_only(wiki_server):
    root, port = wiki_server
    command, *args = wiki_command(root)
    async with Client(StdioServerParameters(command=command, args=args, env=environment())) as client:
        check_server_info(client)
        stdio = [tool.model_dump() for tool in (await client.list_tools()).tools]
    http_client, session = connect(port)
    async with http_client, session as client:
        check_server_info(client)
        assert [tool.model_dump() for tool in (await client.list_tools()).tools] == stdio
        assert unwrap_tool(await client.call_tool("stats", {}))["ok"]
        denied = unwrap_tool(await client.call_tool("render", {}))
        assert denied["error"]["code"] == "write_capability_required"


@pytest.mark.asyncio
async def test_a_slow_call_does_not_hold_up_another_client(tmp_path: Path):
    port = free_port()
    with running([sys.executable, "-c", SLOW_SERVER], port, tmp_path):
        (first_http, first), (second_http, second) = connect(port), connect(port)
        async with first_http, second_http, first as slow, second as quick:
            waiting = asyncio.create_task(slow.call_tool("wait", {"seconds": 3}))
            await asyncio.sleep(0.5)
            await quick.call_tool("wait", {"seconds": 0})
            assert not waiting.done()
            await waiting


def test_a_stop_does_not_wait_for_a_call_that_hangs(tmp_path: Path):
    call = {"name": "wait", "arguments": {"seconds": 60}}
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": call})
    port = free_port()
    with running([sys.executable, "-c", SLOW_SERVER], port, tmp_path) as process:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=0.5)
        headers = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/json, text/event-stream"}
        connection.request("POST", "/mcp", body, headers | {"Content-Type": "application/json"})
        with pytest.raises(TimeoutError):
            connection.getresponse().read()
        process.send_signal(signal.CTRL_BREAK_EVENT if sys.platform == "win32" else signal.SIGTERM)
        # Well below the 60 seconds of the call, and below the 5 seconds after which a gateway would kill the server.
        process.wait(5)
        connection.close()


@pytest.mark.parametrize(
    ("options", "variables", "code"),
    [
        (["--mode", "local"], {}, "invalid_provider_config"),
        (["--endpoint", "http://127.0.0.1:1"], {}, "invalid_provider_config"),
        ([], {"LLMWIKI_MODE": "nonsense"}, "invalid_provider_mode"),
    ],
)
def test_wrong_provider_options_are_refused(tmp_path: Path, options: list[str], variables: dict[str, str], code: str):
    WikiService.init(tmp_path)
    *start, mcp = wiki_command(tmp_path)
    # A server that starts anyway ends at once without an error, because its input is empty.
    done = subprocess.run(
        [*start, *options, mcp],
        env=environment() | variables,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert done.returncode != 0
    assert code in done.stderr


def test_a_changed_dotenv_file_replaces_only_its_own_values(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("WIKI_TEST_OWN", "process")
    monkeypatch.delenv("WIKI_TEST_KEY", raising=False)
    path = tmp_path / ".env"
    path.write_text("WIKI_TEST_KEY=old\nWIKI_TEST_OWN=file\n", encoding="utf-8")
    assert load_dotenv(path) == 1
    path.write_text("WIKI_TEST_KEY=new\nWIKI_TEST_OWN=file2\n", encoding="utf-8")
    assert load_dotenv(path) == 1
    assert (os.environ["WIKI_TEST_KEY"], os.environ["WIKI_TEST_OWN"]) == ("new", "process")
    monkeypatch.delenv("WIKI_TEST_KEY")


def test_connections_that_are_reset_at_once_do_not_close_the_port(capfd, tmp_path: Path):
    # On Windows, Python closes a listening socket after one failed accept.
    at_once = struct.pack("hh" if sys.platform == "win32" else "ii", 1, 0)
    WikiService.init(tmp_path)
    port = free_port()
    # Not from the fixture: what a server from there writes is not seen here.
    with running(wiki_command(tmp_path), port):
        for _ in range(12):
            for _ in range(250):
                with socket.socket() as client:
                    client.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, at_once)
                    client.setblocking(False)
                    client.connect_ex(("127.0.0.1", port))
                    select.select([], [client], [], 0.05)
            assert request(port, "GET", "/healthCheck", {}) == (200, "ok")
        written = capfd.readouterr().err
    assert "session manager started" in written, "the log of the server is here"
    assert len(written) < 2000, "the log would fill up"


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows has this event loop")
@pytest.mark.parametrize("at_once", [True, False])
@pytest.mark.parametrize("resets", [0, 3])
def test_a_listener_that_cannot_accept_waits_logs_and_recovers(monkeypatch, caplog, at_once: bool, resets: int):
    works = asyncio.IocpProactor.accept
    tries = 0
    broken = True

    def accept(proactor, listener):
        nonlocal tries
        if not broken:
            return works(proactor, listener)
        tries += 1
        # The fault can also start while connections are being reset.
        reset = tries <= resets
        text, number = ("a reset", 64) if reset else ("no buffer space", 10055)
        error = OSError(22, text, None, number)
        if at_once and not reset:
            raise error
        attempt = asyncio.get_running_loop().create_future()
        attempt.set_exception(error)
        return attempt

    async def serve() -> None:
        nonlocal broken
        answered = asyncio.Event()
        listener = await asyncio.start_server(lambda *_: answered.set(), "127.0.0.1", 0)
        await asyncio.sleep(1)
        broken = False
        _, writer = await asyncio.open_connection(*listener.sockets[0].getsockname())
        await asyncio.wait_for(answered.wait(), 5)
        writer.close()
        listener.close()

    monkeypatch.setattr(asyncio.IocpProactor, "accept", accept)
    with asyncio.Runner(loop_factory=new_event_loop) as runner:
        runner.run(serve())
    assert 3 <= tries - resets <= 15
    assert [record.levelname for record in caplog.records] == ["WARNING"]
    assert "no buffer space" in caplog.text
