"""A mock of the REST API built from the pinned OpenAPI document.

Every request the client sends is checked against the spec: a known operation,
a bearer key, declared and valid path, query and header parameters, and a body
that matches the request schema. Every response the mock sends is checked
against the response schema of its status. A violation raises AssertionError
in the test (through the client), or is recorded in `failures` when the mock
runs as an HTTP server.

Responses default to the operation's success status with the contract's
example for it; tests queue other responses per operationId.
"""

from __future__ import annotations

import json
import re
import threading
from collections import defaultdict, deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import httpx
from jsonschema import Draft202012Validator, FormatChecker

from . import spec

BASE_URL = "https://api.tesseractpro.io/v1"

Responder = Callable[[httpx.Request], httpx.Response]


@dataclass
class Call:
    operation_id: str
    request: httpx.Request
    path_params: dict[str, str]
    query: dict[str, Any]
    body: Any


@dataclass
class _Route:
    operation_id: str
    method: str
    pattern: re.Pattern[str]
    operation: dict[str, Any]


def _route_pattern(template: str) -> re.Pattern[str]:
    regex = re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>[^/]+)", re.escape(template))
    return re.compile(f"^{regex}$")


def _coerce(value: str, schema: dict[str, Any]) -> Any:
    kind = schema.get("type")
    if kind == "integer":
        try:
            return int(value)
        except ValueError:
            return value
    if kind == "boolean":
        return {"true": True, "false": False}.get(value, value)
    return value


@dataclass
class MockAPI:
    base_path: str = "/v1"
    calls: list[Call] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    _queued: dict[str, deque[Responder]] = field(default_factory=lambda: defaultdict(deque))
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def __post_init__(self) -> None:
        self._routes = [
            _Route(op_id, method, _route_pattern(path), operation)
            for op_id, (method, path, operation) in spec.operations().items()
        ]

    # Configuring responses.

    def queue(
        self,
        operation_id: str,
        status: int | None = None,
        body: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        """Queues one response for the next call of `operation_id`."""
        operation = spec.operations()[operation_id][2]
        status = status or self._success_status(operation)
        payload = body if body is not None else self._default_body(operation, status)
        extra = dict(headers or {})

        def respond(request: httpx.Request) -> httpx.Response:
            return self._response(operation, status, payload, extra)

        with self._lock:
            self._queued[operation_id].append(respond)

    def queue_raw(self, operation_id: str, responder: Responder) -> None:
        """Queues a hand-made response or an exception raised by the transport."""
        with self._lock:
            self._queued[operation_id].append(responder)

    def problem(
        self,
        operation_id: str,
        status: int,
        code: str,
        headers: dict[str, str] | None = None,
        **extra: Any,
    ) -> None:
        """Queues an RFC 9457 problem response."""
        body = {
            "type": f"https://api.tesseractpro.io/problems/{code}",
            "title": code.replace("-", " "),
            "status": status,
            "code": code,
            "request_id": "req_test",
            **extra,
        }
        self.queue(operation_id, status, body, headers)

    def calls_of(self, operation_id: str) -> list[Call]:
        return [c for c in self.calls if c.operation_id == operation_id]

    # Serving.

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def handle(self, request: httpx.Request) -> httpx.Response:
        route, path_params = self._match(request)
        operation = route.operation
        call = Call(
            route.operation_id,
            request,
            path_params,
            self._check_query(route, request),
            self._check_body(route, request),
        )
        self._check_headers(route, request)
        for name, value in path_params.items():
            self._check_param(route, "path", name, value)
        with self._lock:
            self.calls.append(call)
            queued = self._queued[route.operation_id]
            responder = queued.popleft() if queued else None
        if responder is None:
            status = self._success_status(operation)
            return self._response(operation, status, self._default_body(operation, status), {})
        return responder(request)

    @contextmanager
    def serve(self) -> Iterator[str]:
        """Runs the mock as an HTTP server on localhost; yields its base URL."""
        mock = self

        class Handler(BaseHTTPRequestHandler):
            def _serve(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                request = httpx.Request(
                    self.command,
                    f"http://{self.headers['Host']}{self.path}",
                    headers=list(self.headers.items()),
                    content=self.rfile.read(length) if length else b"",
                )
                try:
                    response = mock.handle(request)
                except AssertionError as error:
                    mock.failures.append(str(error))
                    response = httpx.Response(599, text=str(error))
                self.send_response(response.status_code)
                for name, value in response.headers.items():
                    if name.lower() not in {"content-length", "transfer-encoding"}:
                        self.send_header(name, value)
                self.send_header("Content-Length", str(len(response.content)))
                self.end_headers()
                self.wfile.write(response.content)

            do_GET = do_POST = do_PATCH = do_DELETE = _serve

            def log_message(self, fmt: str, *args: Any) -> None:
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_address[1]}{self.base_path}"
        finally:
            server.shutdown()
            server.server_close()

    # Checks.

    def _match(self, request: httpx.Request) -> tuple[_Route, dict[str, str]]:
        path = request.url.path
        assert path.startswith(self.base_path + "/"), f"request outside the API: {path}"
        path = path[len(self.base_path) :]
        for route in self._routes:
            match = route.pattern.match(path)
            if match and route.method == request.method:
                return route, {k: httpx.URL(f"/{v}").path[1:] for k, v in match.groupdict().items()}
        raise AssertionError(f"no operation in the spec for {request.method} {path}")

    def _params(self, route: _Route, location: str) -> dict[str, dict[str, Any]]:
        params = [spec.resolve(p) for p in route.operation.get("parameters", [])]
        return {p["name"]: p for p in params if p["in"] == location}

    def _check_param(self, route: _Route, location: str, name: str, value: Any) -> None:
        param = self._params(route, location)[name]
        errors = [e.message for e in _inline_validator(param["schema"]).iter_errors(value)]
        assert not errors, f"{route.operation_id}: {location} parameter {name}={value!r}: {errors}"

    def _check_query(self, route: _Route, request: httpx.Request) -> dict[str, Any]:
        declared = self._params(route, "query")
        query: dict[str, Any] = {}
        for name in request.url.params:
            assert name in declared, f"{route.operation_id}: undeclared query parameter {name}"
            values = request.url.params.get_list(name)
            assert len(values) == 1, f"{route.operation_id}: {name} given {len(values)} times"
            schema = declared[name]["schema"]
            if schema.get("type") == "array":
                value: Any = values[0].split(",")
            else:
                value = _coerce(values[0], spec.resolve(schema))
            self._check_param(route, "query", name, value)
            query[name] = value
        for name, param in declared.items():
            if param.get("required"):
                assert name in query, f"{route.operation_id}: missing query parameter {name}"
        return query

    def _check_headers(self, route: _Route, request: httpx.Request) -> None:
        auth = request.headers.get("Authorization", "")
        assert auth.startswith("Bearer tpro_"), f"{route.operation_id}: no bearer API key"
        for name in self._params(route, "header"):
            if name in request.headers:
                self._check_param(route, "header", name, request.headers[name])
        if request.method == "POST":
            assert "Idempotency-Key" in request.headers, f"{route.operation_id}: no Idempotency-Key"
        for name in ("If-Match", "Idempotency-Key"):
            if name in request.headers:
                assert name in self._params(route, "header") or (
                    name == "Idempotency-Key" and request.method == "POST"
                ), f"{route.operation_id}: {name} is not a parameter of this operation"

    def _check_body(self, route: _Route, request: httpx.Request) -> Any:
        body_spec = route.operation.get("requestBody")
        content = request.content
        if body_spec is None:
            assert not content, f"{route.operation_id}: takes no body"
            return None
        assert content, f"{route.operation_id}: body required"
        assert request.headers.get("Content-Type", "").startswith("application/json")
        body = json.loads(content)
        schema = body_spec["content"]["application/json"]["schema"]
        errors = [e.message for e in _inline_validator(schema).iter_errors(body)]
        assert not errors, f"{route.operation_id}: request body {body!r}: {errors}"
        return body

    # Responses.

    @staticmethod
    def _success_status(operation: dict[str, Any]) -> int:
        return min(int(s) for s in operation["responses"] if s.startswith("2"))

    @staticmethod
    def _default_body(operation: dict[str, Any], status: int) -> Any:
        """The response example the contract gives for this status."""
        response = spec.resolve(operation["responses"][str(status)])
        content = response.get("content")
        if not content:
            return None
        media = next(iter(content.values()))
        examples = media.get("examples")
        assert examples, f"{operation['operationId']}: the spec has no example for {status}"
        return spec.resolve(next(iter(examples.values())))["value"]

    def _response(
        self,
        operation: dict[str, Any],
        status: int,
        body: Any,
        headers: dict[str, str],
    ) -> httpx.Response:
        op_id = operation["operationId"]
        declared = operation["responses"].get(str(status))
        assert declared is not None, f"{op_id}: status {status} is not in the spec"
        response = spec.resolve(declared)
        out = {"Request-Id": "req_test", **headers}
        declared_headers = response.get("headers", {})
        if "RateLimit-Limit" in declared_headers:
            out.setdefault("RateLimit-Limit", "600")
            out.setdefault("RateLimit-Remaining", "599")
            out.setdefault("RateLimit-Reset", "1")
        if "ETag" in declared_headers and 200 <= status < 300:
            out.setdefault("ETag", '"d1766052902418000"')
        content = response.get("content")
        if not content:
            assert body is None, f"{op_id}: status {status} has no body"
            return httpx.Response(status, headers=out)
        media_type, media = next(iter(content.items()))
        errors = [e.message for e in _inline_validator(media["schema"]).iter_errors(body)]
        assert not errors, f"{op_id}: mock response {status} does not match the spec: {errors}"
        out["Content-Type"] = media_type
        return httpx.Response(status, headers=out, content=json.dumps(body).encode())


def _inline_validator(schema: dict[str, Any]) -> Draft202012Validator:
    """A validator for a schema written inline in the OpenAPI document."""
    return Draft202012Validator(
        _absolute_refs(schema), registry=spec.registry(), format_checker=FormatChecker()
    )


def _absolute_refs(node: Any) -> Any:
    """Local references of an inline schema point into the OpenAPI document."""
    if isinstance(node, dict):
        return {
            k: (spec.OPENAPI_URI + v if k == "$ref" and v.startswith("#") else _absolute_refs(v))
            for k, v in node.items()
        }
    if isinstance(node, list):
        return [_absolute_refs(item) for item in node]
    return node
