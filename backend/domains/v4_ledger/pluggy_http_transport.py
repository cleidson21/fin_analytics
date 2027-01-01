"""FinAnalytics V4-02B — Real Pluggy Read-Only HTTP Transport & Investment Coverage Diagnostic Probe.

Security & Governance invariants:
- FAIL-CLOSED BY DEFAULT: `PLUGGY_LIVE_READ_ENABLED` defaults to `false`. Any attempt to issue
  live network requests without explicit server authorization raises `V4PluggyLiveDisabledError`.
- Read-only path allowlist strictly limited to `api.pluggy.ai` (`POST /auth` + approved GETs).
  Zero redirects, 2 MiB max response size, finite exact `Decimal` JSON parsing, strict timeout,
  per-sync call budget, wall-clock deadline, and controlled retry only on transient `429`/`5xx`/timeout.
- Token lifecycle: exchanges DPAPI-stored credentials for a 2h `apiKey` kept strictly in memory
  with proactive expiry refresh margin (`120s`) and single automatic re-auth on `401`.
- Preserves Nubank Open Finance (`connector.id=612`) AND MeuPluggy proxy (`connector.id=200`,
  `isOpenFinance=false` + bank COMPE `260` verification).
- Investment Coverage Diagnostic Probe (P2): read-only analysis of `GET /items/{id}`,
  `GET /items/{id}/resources` (gracefully handling MeuPluggy proxy unavailability), and full
  paginated `GET /v2/investments` — NEVER interprets an empty list as proof of absence of
  investments or consent, and NEVER blocks banking integration.
"""
from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
import os
import re
import time
from typing import Any, Callable, Protocol
from urllib.parse import parse_qs, urlencode
from uuid import UUID

import httpx

from backend.domains.v4_ledger.authorization import V4ConsentError
from backend.domains.v4_ledger.pluggy_adapter import (
    PluggyTransactionsPage,
    PluggyTransientTransportError,
    V4PluggyLiveDisabledError,
)
from backend.domains.v4_ledger.pluggy_credentials import (
    PluggyCredentialError,
    PluggyCredentialStoreProtocol,
)

PLUGGY_API_HOST = "api.pluggy.ai"
PLUGGY_TOKEN_TTL_SECONDS = 7200  # Official Pluggy apiKey validity: 2 hours
PLUGGY_TOKEN_REFRESH_MARGIN_SECONDS = 120
NUBANK_OF_CONNECTOR_ID = 612
MEUPLUGGY_PROXY_CONNECTOR_ID = 200
NU_PAGAMENTOS_COMPE = "260"
_BANK_TRANSFER_NUMBER_RE = re.compile(r"([0-9]{3})/[0-9]+/[0-9]+(?:-[0-9Xx])?")
_ALLOWED_GET_PATH_RE = re.compile(
    r"^/(?:items/[0-9a-f-]{36}(?:/resources)?|accounts|bills|v2/transactions|v2/investments)$"
)
_RETRYABLE_HTTP_STATUSES = frozenset({429, 500, 502, 503, 504})
_VARIABLE_INCOME_TYPES = frozenset({"EQUITY", "ETF"})
_INVESTMENT_SUBTYPES = frozenset({
    "CRI", "CRA", "LCI", "LCA", "LC", "TREASURY", "DEBENTURES", "CDB", "LIG", "LF",
    "RETIREMENT", "PGBL", "VGBL", "INVESTMENT_FUND", "STOCK_FUND", "MULTIMARKET_FUND",
    "EXCHANGE_FUND", "FIXED_INCOME_FUND", "FIP_FUND", "OFFSHORE_FUND", "ETF_FUND", "STOCK",
    "BDR", "REAL_ESTATE_FUND", "DERIVATIVES", "OPTION", "ETF", "STRUCTURED_NOTE",
})
_FIXED_INCOME_TYPES = frozenset({"FIXED_INCOME", "TREASURY", "COE"})


def is_pluggy_live_read_enabled() -> bool:
    return os.environ.get("PLUGGY_LIVE_READ_ENABLED", "false").strip().lower() == "true"


@dataclass(frozen=True)
class PluggyTransportPolicy:
    timeout_seconds: float = 12.0
    max_calls: int = 40
    max_wall_seconds: float = 90.0
    max_response_bytes: int = 2 * 1024 * 1024
    max_retries: int = 2
    base_backoff_seconds: float = 0.25
    max_retry_after_seconds: float = 5.0
    max_pages_per_account: int = 10
    max_investment_pages: int = 10
    tx_window_days: int = 90
    expected_institution: str = "Nubank"
    authorized_resources: tuple[str, ...] = ()


@dataclass(frozen=True)
class HttpRawResponse:
    status: int
    headers: dict[str, str] = field(repr=False)
    body: bytes = field(repr=False)


class HttpRequesterProtocol(Protocol):
    def request(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpRawResponse: ...


class _PluggyHttpsRequester:
    """Fixed HTTPS origin with a per-request deadline covering the entire response stream."""

    def __init__(self, max_bytes: int = 2 * 1024 * 1024) -> None:
        self._max_bytes = max_bytes

    def request(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpRawResponse:
        async def receive() -> HttpRawResponse:
            async with asyncio.timeout(timeout):
                async with httpx.AsyncClient(
                    base_url=f"https://{PLUGGY_API_HOST}", timeout=timeout,
                    follow_redirects=False, trust_env=False,
                ) as client:
                    async with client.stream(
                        method, path, headers={**headers, "Accept-Encoding": "identity"}, content=body,
                    ) as response:
                        safe_headers = {"retry-after": response.headers.get("retry-after", "")}
                        contents = bytearray()
                        if response.status_code == 200:
                            async for block in response.aiter_raw(chunk_size=65536):
                                contents.extend(block)
                                if len(contents) > self._max_bytes:
                                    raise PluggyTransientTransportError(
                                        "PLUGGY_RESPONSE_TOO_LARGE", "Resposta acima do limite admitido.",
                                    )
                        return HttpRawResponse(response.status_code, safe_headers, bytes(contents))

        # The synchronous adapter runs in the FastAPI worker thread. Closing its own
        # loop avoids waiting for a system DNS task after the async request is cancelled.
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(receive())
        except (OSError, httpx.HTTPError, TimeoutError):
            raise PluggyTransientTransportError("PLUGGY_NETWORK_ERROR", "Falha ou timeout no HTTP Pluggy.") from None
        finally:
            loop.close()


def _reject_nonfinite(_value: str) -> Any:
    raise PluggyTransientTransportError("PLUGGY_INVALID_JSON_NUMBER", "Número JSON não finito recusado.")


def _validate_uuid(raw: str, code: str) -> str:
    try:
        clean = str(raw).strip()
        canonical = str(UUID(clean))
        if clean.lower() != canonical:
            raise ValueError
        return canonical
    except (ValueError, TypeError, AttributeError):
        raise V4ConsentError(code, status_code=403) from None


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _extract_bank_compe(account: dict[str, Any]) -> str | None:
    bank_data = account.get("bankData")
    if not isinstance(bank_data, dict):
        return None
    transfer_number = bank_data.get("transferNumber")
    if not isinstance(transfer_number, str):
        return None
    match = _BANK_TRANSFER_NUMBER_RE.fullmatch(transfer_number.strip())
    return match.group(1) if match else None


def _map_pluggy_item_consent_state(raw_item: dict[str, Any], *, now: datetime) -> str:
    """Conservatively map Pluggy item status + consentExpiresAt into V4 consent_state."""
    raw_exp = raw_item.get("consentExpiresAt")
    exp = _parse_iso_utc(raw_exp)
    if raw_exp is not None and exp is None:
        return "UNVERIFIED"
    if exp is not None and exp <= now:
        return "EXPIRED"

    raw_explicit = str(raw_item.get("consent_state") or "").strip().upper()
    if raw_explicit in {"REVOKED", "EXPIRED", "LOGIN_ERROR", "UNVERIFIED"}:
        return raw_explicit

    status = str(raw_item.get("status") or "").strip().upper()
    exec_status = str(raw_item.get("executionStatus") or "").strip().upper()
    error = raw_item.get("error")
    err_code = str(error.get("code") or "").strip().upper() if isinstance(error, dict) else ""

    if "REVOKED" in status or "REVOKED" in exec_status or "REVOKED" in err_code or "CONSENT_REVOKED" in err_code:
        return "REVOKED"
    if "EXPIRED" in status or "EXPIRED" in exec_status or "CONSENT_EXPIRED" in err_code:
        return "EXPIRED"
    if status in {"LOGIN_ERROR", "WAITING_USER_INPUT", "WAITING_USER_ACTION"}:
        return "LOGIN_ERROR"
    if status == "UPDATED" and exec_status in {"SUCCESS", "PARTIAL_SUCCESS"} and not err_code:
        return "ACTIVE"
    return "UNVERIFIED"


class PluggyHttpReadTransport:
    """Read-only Pluggy API V2 HTTP transport compatible with `PluggyTransportProtocol`.

    When `http_requester` is `None` (live network mode), EVERY method fails closed with
    `V4PluggyLiveDisabledError` unless `PLUGGY_LIVE_READ_ENABLED=true`.
    When `http_requester` is injected in unit/integration tests, runs offline against synthetic
    HTTP responses exercising the full auth, token TTL, retry, budget, cursor, and consent paths.
    """

    def __init__(
        self,
        *,
        credential_store: PluggyCredentialStoreProtocol,
        policy: PluggyTransportPolicy | None = None,
        authorized_item_id: str | None = None,
        http_requester: HttpRequesterProtocol | None = None,
        live_enabled: bool | None = None,
        clock: Callable[[], float] = time.monotonic,
        utc_now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        sleep_fn: Callable[[float], None] = time.sleep,
        as_of_date: date | None = None,
    ) -> None:
        self._credential_store = credential_store
        self.policy = policy or PluggyTransportPolicy()
        self._authorized_item_id = (
            _validate_uuid(authorized_item_id, "PLUGGY_INVALID_ITEM_ID") if authorized_item_id is not None else None
        )
        self._injected_requester = http_requester
        if policy is None and http_requester is not None:
            self.policy = PluggyTransportPolicy(
                authorized_resources=("ACCOUNTS", "BALANCES", "TRANSACTIONS", "BILLS", "INVESTMENTS")
            )
        self._live_enabled = is_pluggy_live_read_enabled() and live_enabled is not False
        self._clock = clock
        self._utc_now = utc_now
        self._sleep = sleep_fn
        self._as_of_date = as_of_date

        # Mode marker consumed by pluggy_adapter.py:
        # - Live network mode (`http_requester is None`): "LIVE_READ" ONLY when env gate is open, else "LIVE_DISABLED".
        # - Injected offline HTTP requester: "LIVE_READ" when BOTH `live_enabled is True` AND env gate is open
        #   (enabling full end-to-end LIVE_READ path validation with zero network!), else "SIMULATED" for V4-02A/B tests.
        if self._injected_requester is not None:
            self.transport_mode = (
                ("LIVE_READ" if self._live_enabled else "LIVE_DISABLED") if live_enabled is True else "SIMULATED"
            )
        else:
            self.transport_mode = "LIVE_READ" if self._live_enabled else "LIVE_DISABLED"

        self.before_request: Callable[[], None] | None = None
        self._api_key: str | None = None
        self._api_key_expires_monotonic: float = 0.0
        self.calls_made: int = 0
        self._deadline_monotonic: float = self._clock() + self.policy.max_wall_seconds
        self._raw_items: dict[str, dict[str, Any]] = {}
        self._verified_items: dict[str, dict[str, Any]] = {}
        self._verified_accounts: dict[str, dict[str, str]] = {}
        self._transaction_page_counts: dict[str, int] = {}
        self._seen_cursors: dict[str, set[str]] = {}

    def reset_budget(self) -> None:
        self.calls_made = 0
        self._deadline_monotonic = self._clock() + self.policy.max_wall_seconds
        self._seen_cursors.clear()
        self._raw_items.clear()
        self._verified_items.clear()
        self._verified_accounts.clear()
        self._transaction_page_counts.clear()

    def _check_selected_item(self, item_uuid: str) -> None:
        self._ensure_transport_allowed()
        if self._authorized_item_id != item_uuid and (
            self._authorized_item_id is not None or self._injected_requester is None
        ):
            raise V4ConsentError("PLUGGY_ITEM_OUTSIDE_AUTHORIZED_SELECTION", status_code=403)

    def _require_product_scope(
        self, item_uuid: str, resources: set[str], *, account_id: str | None = None, card: bool = False,
    ) -> dict[str, Any]:
        self._check_selected_item(item_uuid)
        item = self._verified_items.get(item_uuid)
        expires = _parse_iso_utc(item.get("consent_expires_at")) if item else None
        if not item or item["consent_state"] != "ACTIVE" or (expires and expires <= self._utc_now()):
            raise V4ConsentError("PLUGGY_ITEM_CONSENT_INACTIVE", status_code=403)
        if not resources.issubset(item["authorized_resources"]):
            raise V4ConsentError("PLUGGY_RESOURCE_OUTSIDE_AUTHORIZED_SCOPE", status_code=403)
        accounts = self._verified_accounts.get(item_uuid, {})
        if account_id is not None and (account_id not in accounts or (card and accounts[account_id] != "CREDIT")):
            raise V4ConsentError("PLUGGY_ACCOUNT_IDENTITY_UNVERIFIED", status_code=403)
        if item["representation"] == "MEUPLUGGY_PROXY" and resources != {"ACCOUNTS", "BALANCES"} and not accounts:
            raise V4ConsentError("PLUGGY_ACCOUNT_IDENTITY_UNVERIFIED", status_code=403)
        return item

    def _ensure_transport_allowed(self) -> HttpRequesterProtocol:
        if self.transport_mode != "SIMULATED" and (
            not self._live_enabled or not is_pluggy_live_read_enabled()
        ):
            raise V4PluggyLiveDisabledError("V4_PLUGGY_LIVE_TRANSPORT_DISABLED")
        if self._injected_requester is not None:
            return self._injected_requester
        return _PluggyHttpsRequester(max_bytes=self.policy.max_response_bytes)

    def _remaining_wall(self) -> float:
        remaining = self._deadline_monotonic - self._clock()
        if remaining <= 0:
            raise PluggyTransientTransportError("PLUGGY_DEADLINE_EXCEEDED", "Tempo limite total da sincronização excedido.")
        return remaining

    def _consume_call_budget(self) -> None:
        if self.calls_made >= self.policy.max_calls:
            raise PluggyTransientTransportError(
                "PLUGGY_CALL_BUDGET_EXCEEDED",
                f"Limite máximo de {self.policy.max_calls} chamadas por sincronização atingido.",
            )
        self.calls_made += 1

    def _parse_json(self, raw: HttpRawResponse) -> dict[str, Any]:
        if len(raw.body) > self.policy.max_response_bytes:
            raise PluggyTransientTransportError("PLUGGY_RESPONSE_TOO_LARGE", "Resposta acima do limite de 2 MiB.")
        try:
            parsed = json.loads(raw.body, parse_float=Decimal, parse_constant=_reject_nonfinite)
        except (ValueError, RecursionError):
            raise PluggyTransientTransportError("PLUGGY_INVALID_JSON", "Resposta JSON inválida da Pluggy.") from None
        if not isinstance(parsed, dict):
            raise PluggyTransientTransportError("PLUGGY_INVALID_RESPONSE", "Payload JSON inesperado da Pluggy.")
        return parsed

    def _authenticate(self, *, force: bool = False) -> str:
        requester = self._ensure_transport_allowed()
        self._remaining_wall()
        if self.before_request is not None:
            self.before_request()
        now_m = self._clock()
        if not force and self._api_key and (self._api_key_expires_monotonic - now_m) > PLUGGY_TOKEN_REFRESH_MARGIN_SECONDS:
            return self._api_key

        try:
            creds = self._credential_store.load()
        except PluggyCredentialError as err:
            raise V4ConsentError(f"PLUGGY_CREDENTIAL_ERROR:{err.code}", status_code=403) from None

        self._ensure_transport_allowed()
        if self.before_request is not None:
            self.before_request()
        remaining = self._remaining_wall()
        self._consume_call_budget()
        body = json.dumps({"clientId": creds.client_id, "clientSecret": creds.client_secret}).encode("utf-8")
        raw = requester.request(
            "POST",
            "/auth",
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            body=body,
            timeout=min(self.policy.timeout_seconds, remaining),
        )
        self._remaining_wall()
        if 300 <= raw.status < 400:
            raise V4ConsentError("PLUGGY_REDIRECT_FORBIDDEN", status_code=403)
        if raw.status == 401 or raw.status == 403:
            raise V4ConsentError("PLUGGY_AUTH_REJECTED", status_code=403)
        if raw.status in _RETRYABLE_HTTP_STATUSES:
            raise PluggyTransientTransportError(f"PLUGGY_AUTH_HTTP_{raw.status}", "Falha temporária na autenticação Pluggy.")
        if raw.status != 200:
            raise PluggyTransientTransportError(f"PLUGGY_AUTH_HTTP_{raw.status}", "Autenticação Pluggy recusada.")

        data = self._parse_json(raw)
        api_key = data.get("apiKey")
        if not isinstance(api_key, str) or not re.fullmatch(r"[A-Za-z0-9_.~+/=-]{1,8192}", api_key):
            raise PluggyTransientTransportError("PLUGGY_INVALID_AUTH_RESPONSE", "Token apiKey ausente na resposta.")

        ttl = PLUGGY_TOKEN_TTL_SECONDS
        expiry = _parse_iso_utc(creds.expires_at)
        if expiry is not None:
            ttl = min(ttl, (expiry - self._utc_now()).total_seconds())
        if ttl <= 0:
            raise V4ConsentError("PLUGGY_CREDENTIALS_EXPIRED", status_code=403)
        self._api_key = api_key
        self._api_key_expires_monotonic = self._clock() + ttl
        return self._api_key

    def _get_json(self, path: str, *, allow_not_found: bool = False) -> tuple[int, dict[str, Any] | None]:
        requester = self._ensure_transport_allowed()
        base_path = path.split("?", 1)[0]
        if not _ALLOWED_GET_PATH_RE.fullmatch(base_path):
            raise V4ConsentError("PLUGGY_PATH_NOT_ADMITTED", status_code=403)

        reauthed_on_401 = False
        attempt = 0
        while True:
            api_key = self._authenticate(force=False)
            if self.before_request is not None:
                self.before_request()
            self._ensure_transport_allowed()
            remaining = self._remaining_wall()
            self._consume_call_budget()

            try:
                raw = requester.request(
                    "GET",
                    path,
                    headers={"Accept": "application/json", "X-API-KEY": api_key},
                    body=None,
                    timeout=min(self.policy.timeout_seconds, remaining),
                )
            except PluggyTransientTransportError:
                if attempt < self.policy.max_retries:
                    attempt += 1
                    self._wait_to_retry(self.policy.base_backoff_seconds * (2 ** (attempt - 1)))
                    continue
                raise

            self._remaining_wall()
            if raw.status == 200:
                return 200, self._parse_json(raw)

            if raw.status == 401 and not reauthed_on_401:
                reauthed_on_401 = True
                self._api_key = None
                self._authenticate(force=True)
                continue

            if 300 <= raw.status < 400:
                raise V4ConsentError("PLUGGY_REDIRECT_FORBIDDEN", status_code=403)

            if raw.status == 404 and allow_not_found:
                return 404, None

            if raw.status == 403:
                if allow_not_found:
                    return 403, None
                raise V4ConsentError("PLUGGY_HTTP_403_FORBIDDEN", status_code=403)

            if raw.status == 423:
                raise PluggyTransientTransportError(
                    "PLUGGY_INSTITUTION_QUOTA_423",
                    "Instituição atingiu limite mensal Open Finance (HTTP 423).",
                )

            if raw.status in _RETRYABLE_HTTP_STATUSES and attempt < self.policy.max_retries:
                attempt += 1
                retry_after_raw = raw.headers.get("retry-after")
                delay = self.policy.base_backoff_seconds * (2 ** (attempt - 1))
                if retry_after_raw:
                    try:
                        delay = float(retry_after_raw)
                    except ValueError:
                        pass
                self._wait_to_retry(max(0.0, delay))
                continue

            if raw.status in _RETRYABLE_HTTP_STATUSES:
                raise PluggyTransientTransportError(
                    f"PLUGGY_HTTP_{raw.status}",
                    f"Indisponibilidade temporária Pluggy (HTTP {raw.status}).",
                )

            raise PluggyTransientTransportError(f"PLUGGY_HTTP_{raw.status}", f"Resposta inesperada Pluggy (HTTP {raw.status}).")

    def _wait_to_retry(self, delay: float) -> None:
        if delay > self.policy.max_retry_after_seconds or delay >= self._remaining_wall():
            raise PluggyTransientTransportError("PLUGGY_RETRY_DEFERRED", "Retomada necessária após o intervalo da Pluggy.")
        self._sleep(delay)

    def _validate_and_classify_connector(self, raw_item: dict[str, Any]) -> tuple[str, str, str]:
        """Return (representation, connector_kind, institution_name); fail closed on sandbox/mismatch."""
        connector = raw_item.get("connector")
        if not isinstance(connector, dict):
            raise V4ConsentError("PLUGGY_CONNECTOR_MISSING", status_code=403)
        if connector.get("isSandbox") is not False:
            raise V4ConsentError("PLUGGY_SANDBOX_OR_UNVERIFIED_CONNECTOR", status_code=403)

        cid = connector.get("id")
        is_of = connector.get("isOpenFinance")
        cname = str(connector.get("name") or "").strip()

        if self.policy.expected_institution.casefold() != "nubank":
            raise V4ConsentError("PLUGGY_CONNECTOR_INSTITUTION_MISMATCH", status_code=403)
        if cid == MEUPLUGGY_PROXY_CONNECTOR_ID:
            if is_of is not False:
                raise V4ConsentError("PLUGGY_PROXY_OPEN_FINANCE_FLAG_MISMATCH", status_code=403)
            return ("MEUPLUGGY_PROXY", "OPEN_FINANCE", f"{self.policy.expected_institution} (MeuPluggy Proxy)")

        if cid != NUBANK_OF_CONNECTOR_ID or is_of is not True:
            raise V4ConsentError("PLUGGY_CONNECTOR_INSTITUTION_MISMATCH", status_code=403)
        return ("NUBANK_OPEN_FINANCE", "OPEN_FINANCE", cname or "Nubank")

    def fetch_raw_item(self, external_item_id: str) -> dict[str, Any]:
        item_uuid = _validate_uuid(external_item_id, "PLUGGY_INVALID_ITEM_ID")
        self._check_selected_item(item_uuid)
        self._raw_items.pop(item_uuid, None)
        self._verified_items.pop(item_uuid, None)
        self._verified_accounts.pop(item_uuid, None)
        _, raw_item = self._get_json(f"/items/{item_uuid}")
        assert raw_item is not None
        returned_id = raw_item.get("id")
        if not returned_id or str(returned_id).strip().lower() != item_uuid.lower():
            raise V4ConsentError("V4_CONSENT_ITEM_MISMATCH", status_code=403)
        self._raw_items[item_uuid] = raw_item
        return raw_item

    def fetch_item(self, external_item_id: str) -> dict[str, Any]:
        return self._verify_raw_item(self.fetch_raw_item(external_item_id))

    def _verify_raw_item(self, raw_item: dict[str, Any]) -> dict[str, Any]:
        representation, connector_kind, inst_name = self._validate_and_classify_connector(raw_item)

        consent_state = _map_pluggy_item_consent_state(raw_item, now=self._utc_now())
        raw_resources = raw_item.get("authorized_resources")
        auth_resources = set(self.policy.authorized_resources)
        if isinstance(raw_resources, list):
            auth_resources.intersection_update(r for r in raw_resources if isinstance(r, str))
        elif "authorized_resources" in raw_item:
            auth_resources.clear()
        # Item products describe collection. They can narrow the local permission,
        # but connector capabilities and collected products never grant permission.
        products = raw_item.get("products")
        if isinstance(products, list):
            provider_products = {product for product in products if isinstance(product, str)}
            adapter_products = provider_products & {"ACCOUNTS", "TRANSACTIONS", "INVESTMENTS"}
            if "ACCOUNTS" in provider_products:
                adapter_products.add("BALANCES")
            if "CREDIT_CARDS" in provider_products:
                adapter_products.add("BILLS")
            auth_resources.intersection_update(adapter_products)
        elif "products" in raw_item:
            auth_resources.clear()
        item_uuid = _validate_uuid(raw_item["id"], "PLUGGY_INVALID_ITEM_ID")
        item = {
            "id": item_uuid,
            "institution_name": inst_name,
            "institution_code": NU_PAGAMENTOS_COMPE if self.policy.expected_institution.casefold() == "nubank" else None,
            "connector_kind": connector_kind,
            "transport_mode": self.transport_mode,
            "representation": representation,
            "consent_state": consent_state,
            "consent_granted_at": raw_item.get("createdAt"),
            "consent_expires_at": raw_item.get("consentExpiresAt"),
            "last_updated_at": raw_item.get("lastUpdatedAt"),
            "authorized_resources": sorted(auth_resources),
            "status": raw_item.get("status"),
            "execution_status": raw_item.get("executionStatus"),
        }
        self._verified_items[item_uuid] = item
        return {**item, "authorized_resources": list(item["authorized_resources"])}

    def fetch_accounts(self, external_item_id: str) -> list[dict[str, Any]]:
        item_uuid = _validate_uuid(external_item_id, "PLUGGY_INVALID_ITEM_ID")
        item = self._require_product_scope(item_uuid, {"ACCOUNTS", "BALANCES"})
        self._verified_accounts.pop(item_uuid, None)
        accounts: list[dict[str, Any]] = []
        page = 1
        while True:
            self._require_product_scope(item_uuid, {"ACCOUNTS", "BALANCES"})
            _, data = self._get_json(f"/accounts?{urlencode({'itemId': item_uuid, 'page': page})}")
            assert data is not None
            rows = data.get("results")
            if not isinstance(rows, list):
                raise PluggyTransientTransportError("PLUGGY_INVALID_ACCOUNTS_RESPONSE", "Lista de contas inválida.")
            for row in rows:
                if not isinstance(row, dict) or str(row.get("itemId")).lower() != item_uuid:
                    raise V4ConsentError("V4_CONSENT_ACCOUNT_MISMATCH", status_code=403)
                account_id = _validate_uuid(row.get("id"), "PLUGGY_INVALID_ACCOUNT_ID")
                accounts.append({**row, "id": account_id, "itemId": item_uuid})
            total_pages = data.get("totalPages", 1)
            if not isinstance(total_pages, int) or total_pages < 0:
                raise PluggyTransientTransportError("PLUGGY_INVALID_ACCOUNTS_RESPONSE", "Paginação de contas inválida.")
            if page >= total_pages:
                break
            if page >= self.policy.max_pages_per_account:
                raise PluggyTransientTransportError("PLUGGY_ACCOUNT_PAGE_LIMIT", "Listagem de contas incompleta.")
            page += 1

        # Verify MeuPluggy Nubank proxy identity by scoped BANK account COMPE 260
        if item["representation"] == "MEUPLUGGY_PROXY":
            bank_accts = [a for a in accounts if str(a.get("type") or "").upper() == "BANK"]
            compes = [_extract_bank_compe(a) for a in bank_accts]
            if not bank_accts or any(c != NU_PAGAMENTOS_COMPE for c in compes):
                raise V4ConsentError("PROXY_BANK_COMPE_MISMATCH", status_code=403)

        by_id = {a["id"]: str(a.get("type") or "").upper() for a in accounts}
        if len(by_id) != len(accounts) or any(kind not in {"BANK", "CREDIT"} for kind in by_id.values()):
            raise V4ConsentError("V4_CONSENT_ACCOUNT_MISMATCH", status_code=403)
        self._verified_accounts[item_uuid] = by_id
        return accounts

    def _validate_opaque_next_cursor(
        self,
        *,
        scope_key: str,
        next_cursor: str,
        expected_selectors: dict[str, list[str]],
        consume: bool = True,
    ) -> str:
        if (
            not isinstance(next_cursor, str) or len(next_cursor) > 4096
            or not re.fullmatch(r"\?[A-Za-z0-9_.~%+=&/-]+", next_cursor)
            or re.search(r"%(?![0-9A-Fa-f]{2})", next_cursor)
        ):
            raise PluggyTransientTransportError("PLUGGY_INVALID_CURSOR", "Cursor de paginação inválido.")
        try:
            parsed = parse_qs(next_cursor[1:], keep_blank_values=True, strict_parsing=True, max_num_fields=6)
        except ValueError:
            raise PluggyTransientTransportError("PLUGGY_INVALID_CURSOR", "Cursor de paginação inválido.") from None
        after_vals = parsed.pop("after", [])
        if len(after_vals) != 1 or not after_vals[0] or not after_vals[0].isascii() or not after_vals[0].isprintable():
            raise PluggyTransientTransportError("PLUGGY_CURSOR_MISSING_AFTER", "Parâmetro after ausente no cursor.")
        if parsed != expected_selectors:
            raise V4ConsentError("PLUGGY_CURSOR_SCOPE_MISMATCH", status_code=403)
        seen = self._seen_cursors.setdefault(scope_key, set())
        if after_vals[0] in seen:
            raise PluggyTransientTransportError("PLUGGY_CURSOR_LOOP_DETECTED", "Loop de cursor detectado na paginação.")
        if consume:
            seen.add(after_vals[0])
        return next_cursor

    def fetch_transactions_page(
        self,
        external_item_id: str,
        external_account_id: str,
        *,
        page: int,
        cursor_token: str | None = None,
        window_from_date: str | None = None,
    ) -> PluggyTransactionsPage:
        item_uuid = _validate_uuid(external_item_id, "PLUGGY_INVALID_ITEM_ID")
        acct_uuid = _validate_uuid(external_account_id, "PLUGGY_INVALID_ACCOUNT_ID")
        self._require_product_scope(item_uuid, {"ACCOUNTS", "TRANSACTIONS"}, account_id=acct_uuid)
        if self._transaction_page_counts.get(acct_uuid, 0) >= self.policy.max_pages_per_account:
            raise PluggyTransientTransportError(
                "PLUGGY_PAGE_LIMIT_EXCEEDED",
                f"Limite de {self.policy.max_pages_per_account} páginas por conta excedido.",
            )

        ref_date = self._as_of_date or self._utc_now().date()
        window_from = window_from_date or (ref_date - timedelta(days=self.policy.tx_window_days)).isoformat()
        base_params = {
            "accountId": acct_uuid,
            "dateFrom": window_from,
        }
        expected_selectors = {k: [v] for k, v in base_params.items()}
        scope_key = f"tx:{acct_uuid}"

        if page == 1 and not cursor_token:
            query = "?" + urlencode(base_params)
        else:
            if not cursor_token:
                raise PluggyTransientTransportError("PLUGGY_MISSING_RESUME_CURSOR", "Cursor opaco ausente para retomada.")
            query = self._validate_opaque_next_cursor(
                scope_key=scope_key,
                next_cursor=cursor_token,
                expected_selectors=expected_selectors,
            )

        self._transaction_page_counts[acct_uuid] = self._transaction_page_counts.get(acct_uuid, 0) + 1
        _, data = self._get_json(f"/v2/transactions{query}")
        assert data is not None
        rows = data.get("results")
        if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
            raise PluggyTransientTransportError("PLUGGY_INVALID_TX_RESULTS", "Lista de transações inválida.")
        if "next" not in data:
            raise PluggyTransientTransportError("PLUGGY_MISSING_NEXT_KEY", "Campo next ausente na resposta V2.")

        raw_next = data["next"]
        if raw_next is not None:
            self._validate_opaque_next_cursor(
                scope_key=scope_key, next_cursor=raw_next, expected_selectors=expected_selectors, consume=False,
            )

        # Ensure every transaction carries the expected accountId (normalizer requires it)
        normalized_rows: list[dict[str, Any]] = []
        for row in rows:
            tx_acct = row.get("accountId")
            if str(tx_acct).lower() != acct_uuid or str(row.get("itemId", item_uuid)).lower() != item_uuid:
                raise V4ConsentError("V4_CONSENT_TRANSACTION_MISMATCH", status_code=403)
            normalized_rows.append({**row, "accountId": external_account_id})

        return PluggyTransactionsPage(
            page=page,
            total_pages=page + (1 if raw_next is not None else 0),
            transactions=tuple(normalized_rows),
            next_cursor=raw_next,
        )

    def fetch_bills(self, external_item_id: str, external_account_id: str) -> list[dict[str, Any]]:
        item_uuid = _validate_uuid(external_item_id, "PLUGGY_INVALID_ITEM_ID")
        acct_uuid = _validate_uuid(external_account_id, "PLUGGY_INVALID_ACCOUNT_ID")
        self._require_product_scope(item_uuid, {"ACCOUNTS", "BILLS"}, account_id=acct_uuid, card=True)
        bills: list[dict[str, Any]] = []
        page = 1
        while True:
            self._require_product_scope(item_uuid, {"ACCOUNTS", "BILLS"}, account_id=acct_uuid, card=True)
            status, data = self._get_json(f"/bills?{urlencode({'accountId': acct_uuid, 'page': page})}", allow_not_found=True)
            if status in {403, 404}:
                raise PluggyTransientTransportError(f"PLUGGY_BILLS_HTTP_{status}", "Faturas indisponíveis.")
            assert data is not None
            rows = data.get("results")
            if not isinstance(rows, list):
                raise PluggyTransientTransportError("PLUGGY_INVALID_BILLS_RESPONSE", "Lista de faturas inválida.")
            for row in rows:
                if not isinstance(row, dict):
                    raise PluggyTransientTransportError("PLUGGY_INVALID_BILLS_RESPONSE", "Fatura inválida.")
                if (row.get("accountId") and str(row["accountId"]).lower() != acct_uuid
                    or "itemId" in row and str(row["itemId"]).lower() != item_uuid):
                    raise V4ConsentError("V4_CONSENT_BILL_MISMATCH", status_code=403)
                bills.append({**row, "accountId": external_account_id})
            total_pages = data.get("totalPages", 1)
            if not isinstance(total_pages, int) or total_pages < 0:
                raise PluggyTransientTransportError("PLUGGY_INVALID_BILLS_RESPONSE", "Paginação de faturas inválida.")
            if page >= total_pages:
                break
            if page >= self.policy.max_pages_per_account:
                raise PluggyTransientTransportError("PLUGGY_BILLS_PAGE_LIMIT", "Listagem de faturas incompleta.")
            page += 1
        return bills

    def fetch_investments_paginated(self, external_item_id: str) -> tuple[list[dict[str, Any]], bool]:
        """Paginate `GET /v2/investments` via opaque cursor `next`; returns `(rows, truncated)`."""
        item_uuid = _validate_uuid(external_item_id, "PLUGGY_INVALID_ITEM_ID")
        self._require_product_scope(item_uuid, {"INVESTMENTS"})
        base_params = {"itemId": item_uuid}
        expected_selectors = {k: [v] for k, v in base_params.items()}
        query = "?" + urlencode(base_params)
        scope_key = f"inv:{item_uuid}"

        rows_out: list[dict[str, Any]] = []
        for _ in range(self.policy.max_investment_pages):
            self._require_product_scope(item_uuid, {"INVESTMENTS"})
            _, data = self._get_json(f"/v2/investments{query}")
            assert data is not None
            rows = data.get("results")
            if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
                raise PluggyTransientTransportError("PLUGGY_INVALID_INVESTMENTS_RESPONSE", "Lista de investimentos inválida.")
            for row in rows:
                if row.get("itemId") and str(row["itemId"]).lower() != item_uuid.lower():
                    raise V4ConsentError("V4_CONSENT_INVESTMENT_MISMATCH", status_code=403)
                rows_out.append(row)
            if "next" not in data:
                raise PluggyTransientTransportError("PLUGGY_MISSING_NEXT_KEY", "Campo next ausente na resposta V2.")
            nxt = data["next"]
            if nxt is None:
                return rows_out, False
            query = self._validate_opaque_next_cursor(
                scope_key=scope_key,
                next_cursor=nxt,
                expected_selectors=expected_selectors,
            )
        return rows_out, True

    def fetch_investments(self, external_item_id: str) -> list[dict[str, Any]]:
        rows, truncated = self.fetch_investments_paginated(external_item_id)
        if truncated:
            raise PluggyTransientTransportError("PLUGGY_INVESTMENT_PAGE_LIMIT", "Listagem de investimentos incompleta.")
        return rows

    def fetch_item_resources(self, external_item_id: str) -> tuple[str, list[dict[str, Any]]]:
        """Read `GET /items/{id}/resources` with explicit handling for MeuPluggy proxy unavailability."""
        item_uuid = _validate_uuid(external_item_id, "PLUGGY_INVALID_ITEM_ID")
        self._require_product_scope(item_uuid, {"INVESTMENTS"})
        resources: list[dict[str, Any]] = []
        page = 1
        while True:
            status, data = self._get_json(f"/items/{item_uuid}/resources?{urlencode({'page': page})}", allow_not_found=True)
            if status in {403, 404}:
                return (f"HTTP_{status}_UNAVAILABLE", [])
            assert data is not None
            rows = data.get("results")
            if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                return ("INVALID_RESPONSE", [])
            resources.extend(rows)
            total_pages = data.get("totalPages", 1)
            if not isinstance(total_pages, int) or total_pages < 0:
                return ("INVALID_RESPONSE", [])
            if page >= total_pages:
                break
            if page >= self.policy.max_pages_per_account:
                return ("PARTIAL", resources)
            page += 1
        return ("AVAILABLE", resources)


def _known_value(raw: Any, allowed: set[str] | frozenset[str]) -> str:
    return raw if isinstance(raw, str) and raw in allowed else "UNKNOWN"


def run_investment_coverage_probe(
    transport: PluggyHttpReadTransport,
    *,
    external_item_id: str,
) -> dict[str, Any]:
    """P2 Read-Only Investment Coverage Diagnostic Probe (sanitized aggregates only, zero PII/values).

    Inspects:
    - GET /items/{id} (connector, open_finance, statusDetail.investments, resourcesCollectedAt,
      hasResourcesPendingAuthorization)
    - GET /items/{id}/resources (VARIABLE_INCOME / INVESTMENTS resources; explicitly handles proxy 403/404)
    - GET /v2/investments with complete cursor pagination (aggregate counts by type, subtype, status)

    The original transport keeps its token and budget. Refresh provider consent and
    proxy identity before the probe even when the banking sync just finished.
    """
    item_uuid = _validate_uuid(external_item_id, "PLUGGY_INVALID_ITEM_ID")
    raw_item = transport.fetch_raw_item(external_item_id)
    item = transport._verify_raw_item(raw_item)
    if item["consent_state"] == "REVOKED":
        raise V4ConsentError("PLUGGY_INVESTMENT_CONSENT_REVOKED", status_code=403)
    if item["consent_state"] != "ACTIVE" or "INVESTMENTS" not in item["authorized_resources"]:
        raise V4ConsentError("PLUGGY_INVESTMENT_CONSENT_INACTIVE_OR_OUT_OF_SCOPE", status_code=403)
    if item["representation"] == "MEUPLUGGY_PROXY" and item_uuid not in transport._verified_accounts:
        transport.fetch_accounts(external_item_id)
    connector = raw_item.get("connector") if isinstance(raw_item.get("connector"), dict) else {}
    connector_id = connector.get("id")
    is_open_finance = connector.get("isOpenFinance")
    is_meupluggy_proxy = connector_id == MEUPLUGGY_PROXY_CONNECTOR_ID and is_open_finance is False

    status_detail = raw_item.get("statusDetail") if isinstance(raw_item.get("statusDetail"), dict) else {}
    inv_detail = status_detail.get("investments") if isinstance(status_detail.get("investments"), dict) else None
    now_collected = _parse_iso_utc(raw_item.get("resourcesCollectedAt"))
    resources_collected_at = now_collected.isoformat() if now_collected else None
    has_pending_auth = raw_item.get("hasResourcesPendingAuthorization")
    if not isinstance(has_pending_auth, bool):
        has_pending_auth = None

    # 1. Inspect /items/{id}/resources (explicitly handle proxy unavailability without failing probe)
    resource_error = None
    try:
        res_status, raw_resources = transport.fetch_item_resources(external_item_id)
    except PluggyTransientTransportError as err:
        resource_error = err.code
        res_status, raw_resources = "FAILED", []
    if is_meupluggy_proxy and (res_status in {"HTTP_403_UNAVAILABLE", "HTTP_404_UNAVAILABLE"}
                              or (res_status == "AVAILABLE" and not raw_resources)):
        resources_endpoint_state = "UNAVAILABLE_ON_MEUPLUGGY_PROXY"
    else:
        resources_endpoint_state = res_status

    investment_types = {"BANK_FIXED_INCOME", "CREDIT_FIXED_INCOME", "VARIABLE_INCOME", "TREASURE_TITLE", "FUND"}
    resource_statuses = {"AVAILABLE", "PENDING_AUTHORISATION", "UNAVAILABLE", "TEMPORARILY_UNAVAILABLE"}
    variable_income_resources: list[dict[str, Any]] = []
    resource_type_counts: Counter[str] = Counter()
    investment_resource_statuses: Counter[str] = Counter()
    for res in raw_resources:
        rtype = _known_value(res.get("type"), investment_types | {"ACCOUNT", "CREDIT_CARD_ACCOUNT"})
        status = res.get("status")
        if status == "PENDING_AUTHORIZATION":
            status = "PENDING_AUTHORISATION"
        rstatus = _known_value(status, resource_statuses)
        resource_type_counts[f"{rtype}:{rstatus}"] += 1
        if rtype in investment_types:
            investment_resource_statuses[rstatus] += 1
        if rtype == "VARIABLE_INCOME":
            variable_income_resources.append({"type": rtype, "status": rstatus})

    collection_error = None
    investments, truncated = [], False
    if res_status == "HTTP_403_UNAVAILABLE" or resource_error:
        collection_error = resource_error or "PLUGGY_RESOURCES_HTTP_403"
    else:
        try:
            investments, truncated = transport.fetch_investments_paginated(external_item_id)
        except V4ConsentError as err:
            if err.code != "PLUGGY_HTTP_403_FORBIDDEN":
                raise
            collection_error = err.code
        except PluggyTransientTransportError as err:
            collection_error = err.code

    by_type: Counter[str] = Counter()
    by_subtype: Counter[str] = Counter()
    by_status: Counter[str] = Counter()
    by_type_subtype_status: Counter[str] = Counter()

    active_count = 0
    historical_count = 0
    unknown_status_count = 0
    active_variable_income_count = 0
    active_fixed_income_count = 0

    for inv in investments:
        itype = _known_value(
            inv.get("type"), _VARIABLE_INCOME_TYPES | _FIXED_INCOME_TYPES | {"MUTUAL_FUND", "SECURITY", "OTHER"}
        )
        isubtype = _known_value(inv.get("subtype"), _INVESTMENT_SUBTYPES)
        istatus = _known_value(inv.get("status"), {"ACTIVE", "PENDING", "TOTAL_WITHDRAWAL"})
        by_type[itype] += 1
        by_subtype[isubtype] += 1
        by_status[istatus] += 1
        by_type_subtype_status[f"{itype}|{isubtype}|{istatus}"] += 1

        if istatus == "ACTIVE":
            active_count += 1
            if itype in _VARIABLE_INCOME_TYPES:
                active_variable_income_count += 1
            elif itype in _FIXED_INCOME_TYPES:
                active_fixed_income_count += 1
        elif istatus in {"TOTAL_WITHDRAWAL", "CLOSED", "HISTORICAL", "INACTIVE"}:
            historical_count += 1
        else:
            unknown_status_count += 1

    # 3. Honest coverage verdict (NEVER equate empty list with proof of zero holdings or revoked consent!)
    warnings: list[str] = []
    if is_meupluggy_proxy:
        warnings.append(
            "Conexão via proxy MeuPluggy (conector 200, open_finance=false): endpoint /resources pode não estar disponível e a cobertura de renda variável depende do compartilhamento original no Passport."
        )
    if truncated:
        warnings.append("Paginação atingiu o limite configurado; contagem agregada pode estar parcial.")
    if has_pending_auth is True:
        warnings.append("Item sinaliza hasResourcesPendingAuthorization=true; há recursos aguardando autorização.")

    if collection_error:
        coverage_verdict = "COVERAGE_UNKNOWN_COLLECTION_FAILED"
    elif not investments:
        coverage_verdict = "COVERAGE_UNKNOWN_EMPTY_NOT_PROOF"
        warnings.append(
            "Lista vazia retornada pela API NÃO comprova ausência de investimentos nem ausência de consentimento."
        )
    elif truncated or has_pending_auth is True or (inv_detail and inv_detail.get("isUpdated") is False):
        coverage_verdict = "PARTIAL_COVERAGE"
    elif active_count == 0 and historical_count == len(investments):
        coverage_verdict = "HISTORICAL_ONLY_NO_ACTIVE_POSITIONS"
    elif active_fixed_income_count > 0 and active_variable_income_count == 0:
        coverage_verdict = "PARTIAL_VARIABLE_INCOME_MISSING"
        warnings.append(
            "Renda fixa ativa observada, mas nenhuma posição ativa de renda variável (ações/FIIs/ETFs/BDRs) retornada; preservar MyProfit como fonte complementar."
        )
    elif active_count == 0:
        coverage_verdict = "COVERAGE_UNKNOWN_NO_CONFIRMED_ACTIVE_POSITIONS"
    else:
        coverage_verdict = "ACTIVE_POSITIONS_OBSERVED"

    return {
        "contract": "FINANALYTICS_V4_INVESTMENT_COVERAGE_PROBE.v1",
        "read_only": True,
        "blocks_banking_sync": False,
        "item_diagnostics": {
            "connector_id": connector_id,
            "connector_open_finance": is_open_finance,
            "representation": "MEUPLUGGY_PROXY" if is_meupluggy_proxy else "OPEN_FINANCE_OR_DIRECT",
            "item_status": _known_value(raw_item.get("status"), {"UPDATED"}),
            "execution_status": _known_value(raw_item.get("executionStatus"), {"SUCCESS", "PARTIAL_SUCCESS"}),
            "investments_status_detail": (
                {"is_updated": inv_detail["isUpdated"]} if inv_detail
                and isinstance(inv_detail.get("isUpdated"), bool) else None
            ),
            "resources_collected_at": resources_collected_at,
            "has_resources_pending_authorization": has_pending_auth,
        },
        "resources_diagnostics": {
            "endpoint_state": resources_endpoint_state,
            "request_status": res_status,
            "failure_code": resource_error,
            "local_investments_scope_authorized": True,
            "provider_scope_evidence": (
                "DECLARED_RESOURCE_SNAPSHOT" if not is_meupluggy_proxy
                and resources_endpoint_state == "AVAILABLE" and resources_collected_at
                else "UNKNOWN"
            ),
            "investment_resources_by_status": dict(sorted(investment_resource_statuses.items())),
            "total_resources_listed": len(raw_resources) if res_status in {"AVAILABLE", "PARTIAL"} else None,
            "variable_income_resources": variable_income_resources,
            "counts_by_type_and_status": dict(sorted(resource_type_counts.items())),
        },
        "investments_aggregates": {
            "collection_state": ("FAILED" if collection_error else "PARTIAL" if truncated else "COLLECTED"),
            "failure_code": collection_error,
            "total_records": None if collection_error else len(investments),
            "pagination_complete": not truncated and collection_error is None,
            "active_positions_count": None if collection_error else active_count,
            "historical_positions_count": None if collection_error else historical_count,
            "unknown_status_positions_count": None if collection_error else unknown_status_count,
            "active_fixed_income_count": None if collection_error else active_fixed_income_count,
            "active_variable_income_count": None if collection_error else active_variable_income_count,
            "counts_by_type": dict(sorted(by_type.items())),
            "counts_by_subtype": dict(sorted(by_subtype.items())),
            "counts_by_status": dict(sorted(by_status.items())),
            "counts_by_type_subtype_status": dict(sorted(by_type_subtype_status.items())),
        },
        "coverage_verdict": coverage_verdict,
        "complementary_source_recommendation": "MYPROFIT",
        "warnings": warnings,
        "http_calls_used": transport.calls_made,
    }
