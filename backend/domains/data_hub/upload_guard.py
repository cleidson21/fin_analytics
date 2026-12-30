"""ASGI ingress upload-size guard for Data Hub 01 multipart routes.

Enforces hard request-body size limits BEFORE Starlette parses multipart form data
into memory or temporary spool files:
1. Checks Content-Length up front (fails closed with 413 without reading the body).
2. Wraps the ASGI `receive` channel to cap cumulative streamed bytes even when
   Transfer-Encoding: chunked or missing/dishonest Content-Length is used.
3. Scoped strictly to `/api/v1/governance/data-hub/` routes; never logs body content.
"""
from __future__ import annotations

import json
from typing import Any

from backend.domains.data_hub.adapters import MAX_FILE_BYTES
from backend.domains.data_hub.contracts import DataHubErrorCode

# 2 MiB file limit + 64 KiB envelope budget for multipart boundaries & form metadata fields
MAX_MULTIPART_ENVELOPE_OVERHEAD_BYTES = 64 * 1024
MAX_DATA_HUB_MULTIPART_BODY_BYTES = MAX_FILE_BYTES + MAX_MULTIPART_ENVELOPE_OVERHEAD_BYTES

_PROTECTED_PREFIX = "/api/v1/governance/data-hub/"
_ERROR_BODY = json.dumps(
    {"detail": {"code": DataHubErrorCode.FILE_TOO_LARGE.value}},
    separators=(",", ":"),
).encode("utf-8")


class _MultipartBodyTooLargeError(Exception):
    """Internal signal raised when streamed request bytes exceed the ingress budget."""


async def _send_413(send: Any) -> None:
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(_ERROR_BODY)).encode("ascii")),
            ],
        }
    )
    await send(
        {
            "type": "http.response.body",
            "body": _ERROR_BODY,
            "more_body": False,
        }
    )


class DataHubMultipartLimitMiddleware:
    """Pure ASGI middleware bounding multipart ingress bytes before form parsing."""

    def __init__(
        self,
        app: Any,
        *,
        max_body_bytes: int = MAX_DATA_HUB_MULTIPART_BODY_BYTES,
    ) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http" or scope.get("method") != "POST":
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path", ""))
        if not path.startswith(_PROTECTED_PREFIX):
            await self.app(scope, receive, send)
            return

        # 1. Early Content-Length header check (0 body bytes read)
        for header_name, header_value in scope.get("headers", ()):
            if header_name.lower() == b"content-length":
                try:
                    declared_len = int(header_value.decode("ascii").strip())
                except (UnicodeDecodeError, ValueError):
                    await _send_413(send)
                    return
                if declared_len > self.max_body_bytes:
                    await _send_413(send)
                    return
                break

        # 2. Streaming byte cap for chunked / omitted Content-Length requests
        total_received = 0
        response_started = False

        async def guarded_receive() -> dict[str, Any]:
            nonlocal total_received
            message = await receive()
            if message.get("type") == "http.request":
                chunk = message.get("body", b"")
                total_received += len(chunk)
                if total_received > self.max_body_bytes:
                    raise _MultipartBodyTooLargeError()
            return message

        async def tracked_send(message: dict[str, Any]) -> None:
            nonlocal response_started
            if message.get("type") == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, guarded_receive, tracked_send)
        except _MultipartBodyTooLargeError:
            if not response_started:
                await _send_413(send)
