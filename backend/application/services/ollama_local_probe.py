"""Explicit, on-demand loopback probe for local Ollama availability.

Strict security invariants:
- Never accepts caller-supplied URLs; reads only server-configured loopback endpoint.
- Allows strictly http://127.0.0.1:<port> or http://[::1]:<port> (no credentials, paths, query, fragments).
- Disables proxies (trust_env=False) and HTTP redirects (follow_redirects=False).
- Enforces short timeout, bounded response bytes, and zero inference execution.
- Identifies Qwen 3.5 4B as the planned priority local model without assuming presence.
- Strictly separates four orthogonal states:
  1. service_available (local Ollama loopback responding)
  2. model_installed / priority_model.detected (local model installed)
  3. configured_policy_state (OLLAMA_EXECUTION_ENABLED flag)
  4. inference_authorization (effective inference permission: NEVER granted by an isolated flag)
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

import httpx

PRIORITY_MODEL_ID = "qwen3.5:4b"
PRIORITY_MODEL_LABEL = "Qwen 3.5 4B"
_PRIORITY_MODEL_RE = re.compile(r"^qwen3\.5(?::|-)4b(?:[:\-_.].*)?$", re.IGNORECASE)
_MAX_RESPONSE_BYTES = 128 * 1024  # 128 KiB hard cap
_MAX_MODELS = 50
_DEFAULT_TIMEOUT_SECONDS = 2.5


def validate_loopback_ollama_endpoint(endpoint: str) -> str:
    """Validate strictly configured loopback HTTP URL without path, auth, or query."""
    if not isinstance(endpoint, str) or not endpoint.strip():
        raise ValueError("OLLAMA_ENDPOINT_INVALID")
    parsed = urlsplit(endpoint.strip())
    try:
        port = parsed.port
    except ValueError:
        raise ValueError("OLLAMA_ENDPOINT_INVALID") from None
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "::1"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
        or port == 0
    ):
        raise ValueError("OLLAMA_ENDPOINT_NOT_LOOPBACK")
    host = f"[{parsed.hostname}]" if ":" in parsed.hostname else parsed.hostname
    port_suffix = f":{port}" if port is not None else ""
    return f"http://{host}{port_suffix}"


async def _read_bounded_json(client: httpx.AsyncClient, path: str) -> tuple[dict[str, Any] | None, str | None]:
    """Fetch JSON from loopback with redirect rejection and strict byte ceiling."""
    async with client.stream("GET", path) as response:
        if 300 <= response.status_code < 400:
            return None, "REDIRECT_BLOCKED"
        if response.status_code < 200 or response.status_code >= 300:
            return None, f"HTTP_{response.status_code}"
        buf = bytearray()
        async for chunk in response.aiter_bytes():
            buf.extend(chunk)
            if len(buf) > _MAX_RESPONSE_BYTES:
                return None, "RESPONSE_TOO_LARGE"
    try:
        parsed = json.loads(buf.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None, "INVALID_JSON"
    if not isinstance(parsed, dict):
        return None, "INVALID_PAYLOAD"
    return parsed, None


def _is_priority_model(model_id: str) -> bool:
    return bool(_PRIORITY_MODEL_RE.match(model_id.strip()))


def _build_authorization_breakdown(
    *,
    local_flag_enabled: bool,
    r4_gate_open: bool,
    durable_audit_ready: bool,
    service_available: bool,
    priority_model_installed: bool,
) -> tuple[str, str, dict[str, Any]]:
    """Compute configured policy vs effective inference authorization.

    An isolated config flag NEVER proves effective inference authorization:
    R4 gate, durable audit, live loopback service, and priority model presence
    must all be satisfied simultaneously.
    """
    configured_policy_state = "LOCAL_FLAG_ENABLED" if local_flag_enabled else "EXECUTION_SUSPENDED"
    unmet: list[str] = []
    if not local_flag_enabled:
        unmet.append("LOCAL_EXECUTION_FLAG_DISABLED")
    if not r4_gate_open:
        unmet.append("R4_GATE_CLOSED")
    if not durable_audit_ready:
        unmet.append("DURABLE_AUDIT_NOT_PROVISIONED")
    if not service_available:
        unmet.append("SERVICE_UNAVAILABLE")
    if not priority_model_installed:
        unmet.append("PRIORITY_MODEL_NOT_INSTALLED")

    effective_authorized = len(unmet) == 0
    if effective_authorized:
        execution_policy_state = "EXECUTION_AUTHORIZED"
    elif local_flag_enabled:
        execution_policy_state = "POLICY_ENABLED_GATES_CLOSED"
    else:
        execution_policy_state = "EXECUTION_SUSPENDED"

    inference_authorization = {
        "authorized": effective_authorized,
        "state": "INFERENCE_AUTHORIZED" if effective_authorized else "BLOCKED_BY_GATES",
        "local_flag_enabled": local_flag_enabled,
        "r4_gate_open": r4_gate_open,
        "durable_audit_ready": durable_audit_ready,
        "unmet_requirements": unmet,
    }
    return configured_policy_state, execution_policy_state, inference_authorization


async def probe_local_ollama(
    *,
    endpoint: str,
    local_flag_enabled: bool = False,
    r4_gate_open: bool = False,
    durable_audit_ready: bool = False,
    execution_authorized: bool | None = None,
    timeout_seconds: float = _DEFAULT_TIMEOUT_SECONDS,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Run one bounded on-demand probe against the configured loopback Ollama server."""
    probed_at = datetime.now(timezone.utc).isoformat()
    flag_enabled = bool(local_flag_enabled or execution_authorized)

    def _finalize(
        *,
        probe_state: str,
        service_version: str | None = None,
        models: list[dict[str, Any]] | None = None,
        matched_priority: str | None = None,
        redirect_blocked: bool = False,
        reason: str | None = None,
    ) -> dict[str, Any]:
        model_list = models or []
        service_available = probe_state in {"SERVICE_FOUND", "SERVICE_FOUND_MODELS_IDENTIFIED"}
        model_installed = len(model_list) > 0
        priority_detected = matched_priority is not None
        configured_policy_state, execution_policy_state, inference_auth = _build_authorization_breakdown(
            local_flag_enabled=flag_enabled,
            r4_gate_open=bool(r4_gate_open),
            durable_audit_ready=bool(durable_audit_ready),
            service_available=service_available,
            priority_model_installed=priority_detected,
        )
        return {
            "probe_state": probe_state,
            "service_available": service_available,
            "model_installed": model_installed,
            "configured_policy_state": configured_policy_state,
            "execution_policy_state": execution_policy_state,
            "execution_policy": "LOCAL_ONLY" if inference_auth["authorized"] else "LIVE_GATED",
            "inference_authorization": inference_auth,
            "service_version": service_version,
            "models": model_list,
            "model_count": len(model_list),
            "priority_model": {
                "id": PRIORITY_MODEL_ID,
                "label": PRIORITY_MODEL_LABEL,
                "detected": priority_detected,
                "matched_model_id": matched_priority,
            },
            "redirect_blocked": redirect_blocked,
            "inference_executed": False,
            "reason": reason,
            "probed_at": probed_at,
        }

    try:
        safe_endpoint = validate_loopback_ollama_endpoint(endpoint)
    except ValueError as err:
        return _finalize(probe_state="MISCONFIGURED_ENDPOINT", reason=str(err))

    bounded_timeout = max(0.2, min(float(timeout_seconds), 5.0))
    async with httpx.AsyncClient(
        base_url=safe_endpoint,
        trust_env=False,
        follow_redirects=False,
        timeout=bounded_timeout,
        transport=transport,
    ) as client:
        try:
            version_payload, version_err = await _read_bounded_json(client, "/api/version")
        except (httpx.TimeoutException, httpx.HTTPError):
            return _finalize(probe_state="SERVICE_UNAVAILABLE", reason="CONNECTION_UNAVAILABLE")

        if version_err == "REDIRECT_BLOCKED":
            return _finalize(
                probe_state="SERVICE_UNAVAILABLE",
                redirect_blocked=True,
                reason="REDIRECT_BLOCKED",
            )
        if version_err is not None or version_payload is None:
            return _finalize(
                probe_state="SERVICE_UNAVAILABLE",
                reason=version_err or "SERVICE_UNAVAILABLE",
            )

        service_version = (
            str(version_payload.get("version")).strip()
            if version_payload.get("version") is not None
            else None
        )

        try:
            tags_payload, tags_err = await _read_bounded_json(client, "/api/tags")
        except (httpx.TimeoutException, httpx.HTTPError):
            return _finalize(
                probe_state="SERVICE_FOUND",
                service_version=service_version,
                reason="TAGS_UNAVAILABLE",
            )

        if tags_err == "REDIRECT_BLOCKED":
            return _finalize(
                probe_state="SERVICE_UNAVAILABLE",
                redirect_blocked=True,
                reason="REDIRECT_BLOCKED",
            )
        if tags_err is not None or tags_payload is None:
            return _finalize(
                probe_state="SERVICE_FOUND",
                service_version=service_version,
                reason=tags_err,
            )

        raw_models = tags_payload.get("models")
        if not isinstance(raw_models, list):
            return _finalize(
                probe_state="SERVICE_FOUND",
                service_version=service_version,
                reason="TAGS_LIST_INVALID",
            )

        discovered: list[dict[str, Any]] = []
        matched_priority: str | None = None
        for entry in raw_models:
            if len(discovered) >= _MAX_MODELS:
                break
            if not isinstance(entry, dict):
                continue
            name = entry.get("name")
            if not isinstance(name, str) or not name.strip():
                continue
            clean_name = name.strip()
            # Exclude remote/cloud Ollama proxies just like OllamaAIProvider
            if entry.get("remote_host") or entry.get("remote_model") or clean_name.endswith("-cloud"):
                continue
            details = entry.get("details") if isinstance(entry.get("details"), dict) else {}
            digest = entry.get("digest") if isinstance(entry.get("digest"), str) else None
            discovered.append(
                {
                    "model_id": clean_name,
                    "digest_prefix": digest[:19] if digest else None,
                    "family": details.get("family") if isinstance(details.get("family"), str) else None,
                    "parameter_size": (
                        details.get("parameter_size")
                        if isinstance(details.get("parameter_size"), str)
                        else None
                    ),
                    "quantization_level": (
                        details.get("quantization_level")
                        if isinstance(details.get("quantization_level"), str)
                        else None
                    ),
                }
            )
            if matched_priority is None and _is_priority_model(clean_name):
                matched_priority = clean_name

        probe_state = (
            "SERVICE_FOUND_MODELS_IDENTIFIED" if discovered else "SERVICE_FOUND"
        )
        return _finalize(
            probe_state=probe_state,
            service_version=service_version,
            models=discovered,
            matched_priority=matched_priority,
            reason=None if discovered else "NO_LOCAL_MODELS_INSTALLED",
        )
