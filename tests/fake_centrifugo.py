"""A minimal Centrifugo server (client protocol v2, JSON) for realtime tests.

It runs on its own event loop in a thread, so sync and async tests drive it the
same way. It knows connect (with an expiring token), refresh, subscribe (with
history and recovery for recoverable channels), unsubscribe, publications and
server-side errors on subscribe.
"""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from typing import Any

from websockets.asyncio.server import Server, ServerConnection, serve
from websockets.exceptions import ConnectionClosed


@dataclass
class Channel:
    recoverable: bool = False
    epoch: str = "e1"
    history: list[tuple[int, Any]] = field(default_factory=list)
    error: tuple[int, str] | None = None
    """Refuse subscribes with this (code, message)."""


@dataclass
class _Conn:
    ws: ServerConnection
    token: str
    channels: set[str] = field(default_factory=set)


class FakeCentrifugo:
    def __init__(self) -> None:
        self.channels: dict[str, Channel] = {}
        self.valid_tokens: set[str] = set()
        self.connect_ttl: int | None = None
        """When set, connections expire after this many seconds and must refresh."""
        self.recover: bool = True
        """Whether a recovering subscribe gets the missed publications."""
        self.commands: list[dict[str, Any]] = []
        self._conns: list[_Conn] = []
        self._sockets: set[ServerConnection] = set()
        self._cond = threading.Condition()
        self._loop = asyncio.new_event_loop()
        self._server: Server | None = None
        self.url = ""

    # Lifecycle.

    @contextmanager
    def running(self) -> Iterator[FakeCentrifugo]:
        thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        thread.start()
        self._server = self._call(self._start())
        port = self._server.sockets[0].getsockname()[1]
        self.url = f"ws://127.0.0.1:{port}/v1/realtime/websocket"
        try:
            yield self
        finally:
            self._call(self._stop())
            self._loop.call_soon_threadsafe(self._loop.stop)
            thread.join()
            self._loop.close()

    async def _start(self) -> Server:
        server: Server = await serve(self._handle, "127.0.0.1", 0, close_timeout=0.2)
        return server

    async def _stop(self) -> None:
        assert self._server is not None
        # Clients whose event loop has ended never finish the closing handshake.
        for ws in list(self._sockets):
            ws.transport.abort()
        self._server.close()
        await self._server.wait_closed()

    def _call(self, coro: Any) -> Any:
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result(timeout=5)

    # Test controls (thread-safe, blocking).

    def channel(self, name: str) -> Channel:
        return self.channels.setdefault(name, Channel())

    def publish(self, channel: str, data: Any) -> None:
        self._call(self._publish(channel, data))

    def drop_connections(self) -> None:
        """Closes every connection as a network failure would; clients reconnect."""
        self._call(self._drop())

    def wait_for(self, predicate: Any, timeout: float = 5.0) -> None:
        with self._cond:
            assert self._cond.wait_for(lambda: predicate(self), timeout), "timed out"

    def subscribes(self, channel: str) -> list[dict[str, Any]]:
        return [
            c["subscribe"]
            for c in self.commands
            if "subscribe" in c and c["subscribe"]["channel"] == channel
        ]

    def refreshes(self) -> list[str]:
        return [c["refresh"]["token"] for c in self.commands if "refresh" in c]

    def subscribed(self, channel: str) -> int:
        """How many connections are subscribed to `channel` right now."""
        with self._cond:
            return sum(channel in c.channels for c in self._conns)

    # Server side.

    async def _publish(self, name: str, data: Any) -> None:
        channel = self.channel(name)
        offset = len(channel.history) + 1
        channel.history.append((offset, data))
        for conn in list(self._conns):
            if name in conn.channels:
                await self._send(conn, {"push": {"channel": name, "pub": _pub(offset, data)}})

    async def _drop(self) -> None:
        for conn in list(self._conns):
            await conn.ws.close()

    async def _send(self, conn: _Conn, message: dict[str, Any]) -> None:
        with suppress(ConnectionClosed):
            await conn.ws.send(json.dumps(message))

    async def _handle(self, ws: ServerConnection) -> None:
        conn: _Conn | None = None
        self._sockets.add(ws)
        try:
            async for raw in ws:
                assert isinstance(raw, str)
                for line in raw.strip().split("\n"):
                    command = json.loads(line)
                    with self._cond:
                        self.commands.append(command)
                        self._cond.notify_all()
                    conn = await self._command(ws, conn, command)
        except ConnectionClosed:
            pass
        finally:
            self._sockets.discard(ws)
            with self._cond:
                if conn in self._conns:
                    self._conns.remove(conn)
                self._cond.notify_all()

    async def _command(
        self, ws: ServerConnection, conn: _Conn | None, command: dict[str, Any]
    ) -> _Conn | None:
        cid = command.get("id")
        if "connect" in command:
            token = command["connect"].get("token", "")
            if token not in self.valid_tokens:
                await ws.send(
                    json.dumps({"id": cid, "error": {"code": 109, "message": "token expired"}})
                )
                return conn
            conn = _Conn(ws, token)
            with self._cond:
                self._conns.append(conn)
                self._cond.notify_all()
            reply: dict[str, Any] = {"client": "c1", "version": "6.6.0"}
            if self.connect_ttl is not None:
                reply.update(expires=True, ttl=self.connect_ttl)
            await ws.send(json.dumps({"id": cid, "connect": reply}))
        elif "refresh" in command:
            assert conn is not None
            token = command["refresh"]["token"]
            assert token in self.valid_tokens, "refreshed with an unknown token"
            conn.token = token
            reply = {"client": "c1", "version": "6.6.0"}
            if self.connect_ttl is not None:
                reply.update(expires=True, ttl=self.connect_ttl)
            await ws.send(json.dumps({"id": cid, "refresh": reply}))
        elif "subscribe" in command:
            assert conn is not None
            await self._subscribe(conn, command["id"], command["subscribe"])
        elif "unsubscribe" in command:
            assert conn is not None
            conn.channels.discard(command["unsubscribe"]["channel"])
            await ws.send(json.dumps({"id": cid, "unsubscribe": {}}))
        elif cid:
            await ws.send(
                json.dumps({"id": cid, "error": {"code": 108, "message": "not available"}})
            )
        return conn

    async def _subscribe(self, conn: _Conn, cid: int, sub: dict[str, Any]) -> None:
        name = sub["channel"]
        channel = self.channel(name)
        if channel.error is not None:
            code, message = channel.error
            await self._send(conn, {"id": cid, "error": {"code": code, "message": message}})
            return
        reply: dict[str, Any] = {}
        if channel.recoverable:
            reply.update(recoverable=True, epoch=channel.epoch, offset=len(channel.history))
            if sub.get("recover"):
                reply["was_recovering"] = True
                if self.recover and sub.get("epoch") == channel.epoch:
                    since = int(sub.get("offset", 0))
                    reply["recovered"] = True
                    reply["publications"] = [
                        _pub(offset, data) for offset, data in channel.history if offset > since
                    ]
        with self._cond:
            conn.channels.add(name)
            self._cond.notify_all()
        await self._send(conn, {"id": cid, "subscribe": reply})


def _pub(offset: int, data: Any) -> dict[str, Any]:
    return {"data": data, "offset": offset}
