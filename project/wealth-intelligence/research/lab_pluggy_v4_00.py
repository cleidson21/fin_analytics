"""Standalone Passport observation pilot. Run only after explicit owner approval."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timezone
from getpass import GetPassWarning, getpass
import http.client
import json
from decimal import Decimal
import re
import sys
from time import monotonic
from urllib.parse import parse_qs, urlencode
from uuid import UUID
import warnings

from lab_open_finance_02 import LabError, money
from lab_open_finance_03 import utc_instant


MAX_REQUESTS = 32
MAX_PAGES = 2
MAX_BYTES = 2 * 1024 * 1024
APPROVAL = "AUTORIZO V4-00"
UUID_FORMAT = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
UUID_EDGE = r"[\s\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]"
UUID_EDGE_PADDING = re.compile(rf"^{UUID_EDGE}+|{UUID_EDGE}+\Z")
NUBANK_CONNECTOR_ID = 612
MEUPLUGGY_CONNECTOR_ID = 200
NU_PAGAMENTOS_COMPE = "260"
AVENUE_BR_COMPE = "508"
NUBANK_NAMES = frozenset({
    "nubank", "nubank [of]", "nubank (of)", "nubank (open finance)", "nubank open finance", "nubank pf",
    "nu pagamentos", "nu pagamentos - ip", "nu pagamentos s.a.", "nu pagamentos s.a. - instituição de pagamento",
})
CONNECTOR_PUBLIC_TYPES = frozenset({
    "PERSONAL_BANK", "BUSINESS_BANK", "INVESTMENT", "PAYMENT_ACCOUNT", "CREDIT_CARD", "DIGITAL_ECONOMY",
})
PUBLIC_CONNECTOR_NAME = re.compile(r"(?:[^\W\d_]|[0-9 &.()\[\]'’/+-]){1,64}")
BANK_TRANSFER_NUMBER = re.compile(r"([0-9]{3})/[0-9]+/[0-9]+(?:-[0-9Xx])?")
AVENUE_ACCOUNT_NUMBER = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{4,30}[A-Za-z0-9]")
AVENUE_ACCOUNT_NAMES = frozenset({
    "avenue", "avenue securities", "avenue securities llc", "avenue securities, llc",
    "avenue investments", "avenue investment account", "avenue brokerage",
    "conta investimento avenue", "conta de investimentos avenue",
})
POSITION_TYPES = ("EQUITY", "ETF", "FIXED_INCOME", "MUTUAL_FUND", "SECURITY", "COE", "TREASURY")
REPORT_CURRENCIES = ("USD", "BRL", "EUR", "GBP", "CHF", "CAD", "JPY")
MANUAL_ITEM_STATES = ("LOGIN_ERROR", "WAITING_USER_INPUT", "WAITING_USER_ACTION")

ACCOUNT = "balance currencyCode type subtype providerId creditData.creditLimit creditData.availableCreditLimit"
TRANSACTION = (
    "amount currencyCode date createdAt updatedAt type status providerId category categoryId "
    "creditCardMetadata.billId creditCardMetadata.installmentNumber "
    "creditCardMetadata.totalInstallments creditCardMetadata.totalAmount"
)
BILL = "dueDate billClosingDate totalAmount totalAmountCurrencyCode minimumPaymentAmount"
POSITION = "quantity amount balance value amountOriginal averagePrice currencyCode date type subtype status"
MOVEMENT = "date tradeDate type movementType quantity amount netAmount value currencyCode"
DECIMAL_FIELDS = frozenset({
    "balance", "amount", "value", "quantity", "amountOriginal", "averagePrice",
    "totalAmount", "minimumPaymentAmount", "netAmount", "creditLimit", "availableCreditLimit",
})


def uuid_text(value):
    try:
        return str(UUID(value))
    except (AttributeError, ValueError, TypeError):
        raise LabError("INVALID_ID") from None


def read_uuid(label):
    while True:
        raw = input(f"{label} do Passport: ")
        value = UUID_EDGE_PADDING.sub("", raw)
        if UUID_FORMAT.fullmatch(value):
            return uuid_text(value)
        print(
            f"{label}: UUID invalido. Comprimento recebido={len(raw)}, "
            f"apos remover bordas={len(value)}, formato UUID valido=False. "
            "Cole o UUID de 36 caracteres com hifens ou pressione Ctrl+C para cancelar.",
            file=sys.stderr,
        )


def read_windows_secret(prompt):
    """Read a console line with echo disabled, preserving native Windows paste."""
    import ctypes
    from ctypes import wintypes
    import msvcrt

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    get_mode = kernel32.GetConsoleMode
    get_mode.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    get_mode.restype = wintypes.BOOL
    set_mode = kernel32.SetConsoleMode
    set_mode.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    set_mode.restype = wintypes.BOOL

    handle = msvcrt.get_osfhandle(sys.stdin.fileno())
    mode = wintypes.DWORD()
    if not get_mode(handle, ctypes.byref(mode)):
        raise LabError("PRIVATE_SECRET_INPUT_UNAVAILABLE")

    enable_processed_input = 0x0001
    enable_line_input = 0x0002
    enable_echo_input = 0x0004
    private_mode = (mode.value | enable_processed_input | enable_line_input) & ~enable_echo_input
    if not set_mode(handle, private_mode):
        raise LabError("PRIVATE_SECRET_INPUT_UNAVAILABLE")

    try:
        print(prompt, end="", file=sys.stderr, flush=True)
        line = sys.stdin.readline()
        if not line:
            raise EOFError
        return line.rstrip("\r\n")
    finally:
        restored = set_mode(handle, mode.value)
        print(file=sys.stderr, flush=True)
        if not restored:
            raise LabError("PRIVATE_SECRET_INPUT_UNAVAILABLE")


def read_private_input(prompt):
    if sys.platform == "win32":
        return read_windows_secret(prompt).strip()
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        return getpass(prompt).strip()


def read_client_secret():
    while True:
        secret = read_private_input("Client Secret do Passport (entrada oculta): ")
        if secret:
            return secret
        print("Client Secret vazio. Tente novamente ou pressione Ctrl+C para cancelar.", file=sys.stderr)


def object_or_empty(value):
    return value if isinstance(value, dict) else {}


def avenue_account_number(value):
    if isinstance(value, str):
        number = value.strip()
        if (AVENUE_ACCOUNT_NUMBER.fullmatch(number) and any(char.isdigit() for char in number)
                and not re.search(r"[Xx]{2,}", number)):
            return number
    return None


def read_avenue_reference():
    while True:
        value = read_private_input("Numero completo da conta Clearing no extrato oficial Avenue (entrada oculta): ")
        if not value:
            return None
        number = avenue_account_number(value)
        if number is not None:
            return number
        print("Use o numero sem mascara, ou pressione Enter vazio para encerrar a verificacao.", file=sys.stderr)


def reject_nonfinite(_value):
    raise LabError("INVALID_JSON_NUMBER")


class PassportHTTP:
    """Only the pilot endpoints on the official HTTPS host, with no redirects."""

    read_paths = re.compile(
        r"/(?:items/[0-9a-f-]{36}(?:/resources)?|accounts|bills|categories|"
        r"v2/transactions|v2/investments(?:/[0-9a-f-]{36}/transactions)?)"
    )

    def __init__(self):
        self.calls = 0
        self.deadline = monotonic() + 120
        self.api_key = None
        self.http_status = {"auth": None, "item": None}

    def authorize(self, client_id, client_secret):
        if self.calls:
            raise LabError("AUTH_ALREADY_ATTEMPTED")
        if not client_id or not client_secret:
            raise LabError("CREDENTIALS_REQUIRED")
        data = json.dumps({"clientId": client_id, "clientSecret": client_secret})
        key = self._request("POST", "/auth", data).get("apiKey")
        if not isinstance(key, str) or not re.fullmatch(r"[!-~]+", key):
            raise LabError("INVALID_AUTH_RESPONSE")
        self.api_key = key

    def get(self, path):
        if not self.api_key or not self.read_paths.fullmatch(path.split("?", 1)[0]):
            raise LabError("PATH_NOT_ADMITTED")
        return self._request("GET", path)

    def _request(self, method, path, data=None):
        remaining = self.deadline - monotonic()
        if self.calls >= MAX_REQUESTS or remaining <= 0:
            raise LabError("REQUEST_BUDGET_EXCEEDED")
        self.calls += 1
        headers = {"Accept": "application/json"}
        if method == "POST":
            headers["Content-Type"] = "application/json"
        else:
            headers["X-API-KEY"] = self.api_key
        connection = http.client.HTTPSConnection("api.pluggy.ai", timeout=min(12, remaining))
        connection.set_debuglevel(0)
        try:
            connection.request(method, path, body=data, headers=headers)
            with connection.getresponse() as response:
                if method == "POST" and path == "/auth":
                    self.http_status["auth"] = response.status
                elif method == "GET" and path.startswith("/items/") and path.count("/") == 2:
                    self.http_status["item"] = response.status
                if response.status != 200:
                    raise LabError(f"HTTP_{response.status}")
                body = response.read(MAX_BYTES + 1)
        except (OSError, http.client.HTTPException, ValueError):
            raise LabError("TRANSPORT_ERROR") from None
        finally:
            connection.close()
        if len(body) > MAX_BYTES or monotonic() > self.deadline:
            raise LabError("RESPONSE_BUDGET_EXCEEDED")
        try:
            result = json.loads(body, parse_float=Decimal, parse_constant=reject_nonfinite)
        except (ValueError, RecursionError):
            raise LabError("INVALID_JSON") from None
        if not isinstance(result, dict):
            raise LabError("INVALID_RESPONSE")
        return result


def rows_from(page):
    rows = page.get("results")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise LabError("INVALID_RESULTS")
    return rows


def cursor_sample(get, path, **filters):
    query = "?" + urlencode(filters) if filters else ""
    expected = parse_qs(query[1:])
    rows, seen = [], set()
    for _ in range(MAX_PAGES):
        page = get(path + query)
        rows.extend(rows_from(page))
        if "next" not in page:
            raise LabError("CURSOR_MISSING")
        following = page["next"]
        if following is None:
            return rows, "API_SCOPE_END"
        if not isinstance(following, str) or not following.startswith("?") or "#" in following:
            raise LabError("INVALID_CURSOR")
        selectors = parse_qs(following[1:], keep_blank_values=True)
        after = selectors.pop("after", [])
        if selectors != expected or len(after) != 1 or not after[0] or after[0] in seen:
            raise LabError("CURSOR_SCOPE_OR_LOOP")
        seen.add(after[0])
        query = following
    return rows, "PAGE_LIMIT"


def numbered_sample(get, path, **filters):
    rows = []
    for number in range(1, MAX_PAGES + 1):
        page = get(f"{path}?{urlencode(dict(filters, page=number))}")
        rows.extend(rows_from(page))
        total = page.get("totalPages")
        if page.get("page") != number or type(total) is not int or total < 0:
            raise LabError("INVALID_PAGE")
        if number >= total:
            return rows, "API_SCOPE_END"
    return rows, "PAGE_LIMIT"


def scoped_ids(rows, parent_field=None, parent_id=None, *, optional_parent=False):
    ids = []
    for row in rows:
        if parent_field and (not optional_parent or parent_field in row):
            if uuid_text(row.get(parent_field)) != parent_id:
                raise LabError("PARENT_SCOPE_MISMATCH")
        ids.append(uuid_text(row.get("id")))
    if len(set(ids)) != len(ids):
        raise LabError("DUPLICATE_ID_IN_SAMPLE")
    return ids


def report_sample(rows, fields, boundary, *, group_field=None, allowed_groups=()):
    present, kinds = Counter(), Counter()
    dates = []
    for row in rows:
        for field in fields.split():
            parent, separator, key = field.partition(".")
            value = object_or_empty(row.get(parent)).get(key) if separator else row.get(parent)
            if value is not None and value != "":
                if (key if separator else parent) in DECIMAL_FIELDS:
                    money(value)
                present[field] += 1
        if group_field:
            value = row.get(group_field)
            kinds[value if value in allowed_groups else "OTHER_OR_MISSING"] += 1
        for field in ("date", "dueDate"):
            value = row.get(field)
            if isinstance(value, str):
                try:
                    dates.append(date.fromisoformat(value[:10]))
                except ValueError:
                    pass
    out = {"rows": len(rows), "boundary": boundary,
           "present": {field: present[field] for field in fields.split()}}
    if group_field:
        out["groups"] = dict(kinds)
    if dates:
        out["sample_span_days"] = (max(dates) - min(dates)).days
        out["oldest_sample_age_days"] = (datetime.now(timezone.utc).date() - min(dates)).days
    return out


def public_connector(connector):
    name = connector.get("name")
    connector_type = connector.get("type")
    connector_id = connector.get("id")
    if (not isinstance(name, str) or not PUBLIC_CONNECTOR_NAME.fullmatch(name.strip())
            or not any(char.isalpha() for char in name) or UUID_FORMAT.search(name)
            or sum(char.isdigit() for char in name) > 3 or re.search(r"[A-Za-z0-9]{24,}", name)):
        name = None
    if not isinstance(connector_type, str) or connector_type not in CONNECTOR_PUBLIC_TYPES:
        connector_type = None
    if type(connector_id) is not int or not 0 < connector_id <= 2_147_483_647:
        connector_id = None
    return {"name": name.strip() if name else None, "type": connector_type, "id": connector_id}


def reject_institution(diagnostic, reason):
    diagnostic["reason"] = reason
    raise LabError("ITEM_INSTITUTION_MISMATCH")


def validate_item_connector(item, item_id, institution, diagnostic):
    connector = object_or_empty(item.get("connector"))
    public = public_connector(connector)
    diagnostic["connector"] = public
    diagnostic["field"] = "item.id"
    try:
        returned_id = uuid_text(item.get("id"))
    except LabError:
        diagnostic["item_id_matches"] = False
        reject_institution(diagnostic, "RESPONSE_ITEM_ID_MISSING_OR_INVALID")
    diagnostic["item_id_matches"] = returned_id == item_id
    if not diagnostic["item_id_matches"]:
        reject_institution(diagnostic, "RESPONSE_ITEM_ID_DIFFERS")
    if not connector:
        diagnostic["field"] = "item.connector"
        reject_institution(diagnostic, "CONNECTOR_MISSING")
    diagnostic["field"] = "item.connector.isSandbox"
    sandbox = connector.get("isSandbox")
    if sandbox is True:
        reject_institution(diagnostic, "SANDBOX_CONNECTOR")
    if sandbox is not False:
        reject_institution(diagnostic, "SANDBOX_STATUS_UNVERIFIED")

    connector_id = public["id"]
    name = " ".join((public["name"] or "").casefold().split())
    regulated = connector.get("isOpenFinance")
    diagnostic["field"] = "item.connector.id"
    if connector_id is None:
        reject_institution(diagnostic, "CONNECTOR_ID_MISSING_OR_INVALID")
    if connector_id == MEUPLUGGY_CONNECTOR_ID:
        if institution not in ("Nubank", "Avenue"):
            reject_institution(diagnostic, "PROXY_ASSOCIATION_UNSUPPORTED_FOR_INSTITUTION")
        if name not in {"meupluggy", "meu pluggy", "pluggy passport"}:
            diagnostic["field"] = "item.connector.name"
            reject_institution(diagnostic, "PROXY_CONNECTOR_NAME_UNVERIFIED")
        expected_type, expected_regulated = "PERSONAL_BANK", False
        diagnostic["representation"] = "MEUPLUGGY_PROXY"
    elif institution == "Nubank":
        if connector_id != NUBANK_CONNECTOR_ID:
            reject_institution(diagnostic, "CONNECTOR_ID_NOT_NUBANK_PERSONAL")
        if connector.get("name") not in (None, "") and name not in NUBANK_NAMES:
            diagnostic["field"] = "item.connector.name"
            reject_institution(diagnostic, "NUBANK_CONNECTOR_NAME_CONFLICT")
        expected_type, expected_regulated = "PERSONAL_BANK", True
        diagnostic["representation"] = "NUBANK_OPEN_FINANCE"
    else:
        if institution != "Avenue" or connector_id == NUBANK_CONNECTOR_ID or name != "avenue":
            diagnostic["field"] = "item.connector.name"
            reject_institution(diagnostic, "CONNECTOR_NOT_AVENUE")
        expected_type, expected_regulated = "INVESTMENT", False
        diagnostic["representation"] = "AVENUE_DIRECT"

    if public["type"] != expected_type:
        diagnostic["field"] = "item.connector.type"
        reject_institution(diagnostic, "CONNECTOR_TYPE_MISMATCH")
    if regulated is not expected_regulated:
        diagnostic["field"] = "item.connector.isOpenFinance"
        reject_institution(diagnostic, "CONNECTOR_OPEN_FINANCE_FLAG_MISMATCH")
    diagnostic["field"] = (
        "item.connector.name" if diagnostic["representation"] == "AVENUE_DIRECT" else "item.connector.id"
    )
    diagnostic["reason"] = (
        "PROXY_REQUIRES_BANK_ACCOUNT_EVIDENCE"
        if connector_id == MEUPLUGGY_CONNECTOR_ID else "CONNECTOR_MATCHED"
    )
    return regulated


def bank_compe(account):
    number = object_or_empty(account.get("bankData")).get("transferNumber")
    match = BANK_TRANSFER_NUMBER.fullmatch(number.strip()) if isinstance(number, str) else None
    return match[1] if match else None


def verify_nubank_proxy(accounts, boundary, diagnostic):
    diagnostic["field"] = "accounts[].bankData.transferNumber.compe"
    if boundary != "API_SCOPE_END":
        reject_institution(diagnostic, "PROXY_ACCOUNT_LIST_TRUNCATED")
    codes = [bank_compe(account) for account in accounts if account.get("type") == "BANK"]
    if any(code is not None and code != NU_PAGAMENTOS_COMPE for code in codes):
        reject_institution(diagnostic, "PROXY_BANK_COMPE_MISMATCH")
    if NU_PAGAMENTOS_COMPE not in codes:
        reject_institution(diagnostic, "PROXY_BANK_COMPE_UNAVAILABLE")
    if None in codes:
        reject_institution(diagnostic, "PROXY_BANK_COMPE_INCOMPLETE")
    diagnostic["reason"] = "PROXY_MATCHED_BY_SCOPED_BANK_COMPE"


def verify_avenue_proxy(accounts, boundary, diagnostic, read_reference):
    if boundary != "API_SCOPE_END":
        reject_institution(diagnostic, "PROXY_ACCOUNT_LIST_TRUNCATED")
    bank_accounts = [account for account in accounts if account.get("type") == "BANK"]
    codes = [bank_compe(account) for account in bank_accounts]
    diagnostic["field"] = "accounts[].bankData.transferNumber.compe"
    if any(code not in (None, AVENUE_BR_COMPE) for code in codes):
        reject_institution(diagnostic, "PROXY_AVENUE_BANK_COMPE_CONFLICT")
    if codes and all(code == AVENUE_BR_COMPE for code in codes):
        diagnostic["reason"] = "PROXY_MATCHED_BY_AVENUE_BR_BANK_COMPE"
        return bank_accounts, "VERIFIED_AVENUE_BANK_ACCOUNTS_ONLY"

    diagnostic["field"] = "accounts[].{name,marketingName,number,currencyCode}"
    candidates = []
    for account in bank_accounts:
        if account.get("currencyCode") != "USD":
            continue
        labels = (account.get("name"), account.get("marketingName"))
        if not any(isinstance(label, str) and " ".join(label.casefold().split()) in AVENUE_ACCOUNT_NAMES
                   for label in labels):
            continue
        number = avenue_account_number(account.get("number"))
        if number is not None:
            candidates.append((number, account))
    if not candidates:
        reject_institution(diagnostic, "PROXY_AVENUE_BROKERAGE_METADATA_UNVERIFIED")
    reference = avenue_account_number(read_reference()) if read_reference is not None else None
    if reference is None:
        reject_institution(diagnostic, "PROXY_AVENUE_CLEARING_REFERENCE_REQUIRED")
    matching = [account for account in accounts if avenue_account_number(account.get("number")) == reference]
    if len(matching) > 1:
        reject_institution(diagnostic, "PROXY_AVENUE_CLEARING_REFERENCE_AMBIGUOUS")
    for number, account in candidates:
        if number == reference:
            diagnostic["reason"] = "PROXY_MATCHED_BY_AVENUE_CLEARING_ACCOUNT"
            return [account], "VERIFIED_CLEARING_ACCOUNT_ONLY"
    reject_institution(diagnostic, "PROXY_AVENUE_CLEARING_REFERENCE_MISMATCH")


def avenue_currency_counts(rows):
    return dict(Counter(code if code in REPORT_CURRENCIES else "OTHER_OR_MISSING"
                        for code in (row.get("currencyCode") for row in rows)))


def avenue_position_sample(positions, position_ids):
    first_per_type, remaining = {}, []
    for row, position_id in zip(positions, position_ids):
        kind = row.get("type")
        if kind not in POSITION_TYPES:
            kind = "OTHER_OR_MISSING"
        sample = (position_id, kind)
        if kind in first_per_type:
            remaining.append(sample)
        else:
            first_per_type[kind] = sample
    return [*first_per_type.values(), *remaining][:3]


def observe(get, item_id, institution, output, *, read_avenue_clearing=None):
    item_path = f"/items/{item_id}"
    diagnostic = {"item_id_matches": None, "connector": None, "field": None,
                  "representation": None, "reason": "ITEM_NOT_RETRIEVED"}
    output["institution_validation"] = diagnostic
    item = get(item_path)
    regulated = validate_item_connector(item, item_id, institution, diagnostic)
    proxy = diagnostic["representation"] == "MEUPLUGGY_PROXY"
    avenue = institution == "Avenue"
    execution = item.get("executionStatus")
    item_status = item.get("status")
    if avenue:
        output["avenue_connection_state"] = {
            "status": item_status if item_status in ("UPDATED", "UPDATING", "OUTDATED", *MANUAL_ITEM_STATES)
            else "OTHER_OR_MISSING",
            "manual_intervention_signaled": item_status in MANUAL_ITEM_STATES or bool(item.get("userAction")),
            "next_auto_sync_present": bool(item.get("nextAutoSyncAt")),
        }
    if item_status != "UPDATED" or execution not in ("SUCCESS", "PARTIAL_SUCCESS"):
        raise LabError("ITEM_NOT_READY")
    now = datetime.now(timezone.utc)
    expiry = item.get("consentExpiresAt")
    if (regulated or proxy) and not expiry:
        raise LabError("CONSENT_UNVERIFIED")
    if expiry is not None and (not isinstance(expiry, str) or utc_instant(expiry) <= now):
        raise LabError("CONSENT_INVALID_OR_EXPIRED")
    if proxy:
        diagnostic["field"] = "accounts[].itemId"
        try:
            accounts, boundary = numbered_sample(get, "/accounts", itemId=item_id)
            account_ids = scoped_ids(accounts, "itemId", item_id)
        except LabError as error:
            diagnostic["reason"] = str(error)
            raise
        if avenue:
            accounts, boundary = verify_avenue_proxy(accounts, boundary, diagnostic, read_avenue_clearing)
        else:
            verify_nubank_proxy(accounts, boundary, diagnostic)
    sync = item.get("lastUpdatedAt")
    detail = object_or_empty(item.get("statusDetail"))
    output["item"] = {
        "execution": execution, "open_finance": regulated, "consent_expiry_present": bool(expiry),
        "resource_pending": item.get("hasResourcesPendingAuthorization") is True,
        "resources_collected": bool(item.get("resourcesCollectedAt")),
        "last_sync_age_hours": int((now - utc_instant(sync)).total_seconds() // 3600) if sync else None,
        "next_auto_sync_present": bool(item.get("nextAutoSyncAt")),
        "product_warning_or_failure": [key for key in (
            "accounts", "creditCards", "transactions", "investments", "investmentsTransactions"
        ) if detail.get(key)],
    }
    if regulated:
        rows, boundary = numbered_sample(get, f"{item_path}/resources")
        output["consent_resources"] = report_sample(
            rows, "type", boundary, group_field="status",
            allowed_groups=("AVAILABLE", "UNAVAILABLE", "PENDING_AUTHORISATION", "TEMPORARILY_UNAVAILABLE"),
        )

    if not proxy:
        accounts, boundary = numbered_sample(get, "/accounts", itemId=item_id)
        account_ids = scoped_ids(accounts, "itemId", item_id)
    output["accounts"] = report_sample(
        accounts, ACCOUNT, boundary,
        group_field="type", allowed_groups=("BANK", "CREDIT"),
    )
    if avenue:
        output["accounts"]["currencies"] = avenue_currency_counts(accounts)
    else:
        output["account_samples"] = []
        for account_id, account in zip(account_ids, accounts):
            kind = account.get("type")
            if kind not in ("BANK", "CREDIT"):
                continue
            sample = {"type": kind}
            output["account_samples"].append(sample)
            rows, boundary = cursor_sample(get, "/v2/transactions", accountId=account_id)
            scoped_ids(rows, "accountId", account_id)
            sample["transactions"] = report_sample(
                rows, TRANSACTION, boundary, group_field="status", allowed_groups=("POSTED", "PENDING"),
            )
            if kind == "CREDIT" and account.get("subtype") == "CREDIT_CARD":
                rows, boundary = numbered_sample(get, "/bills", accountId=account_id)
                scoped_ids(rows, "accountId", account_id, optional_parent=True)
                sample["bills"] = report_sample(rows, BILL, boundary)

    rows, boundary = cursor_sample(get, "/v2/investments", itemId=item_id)
    position_ids = scoped_ids(rows, "itemId", item_id)
    if avenue:
        output["positions"] = report_sample(rows, POSITION, boundary, group_field="type", allowed_groups=POSITION_TYPES)
        output["positions"]["currencies"] = avenue_currency_counts(rows)
        sampled_positions = avenue_position_sample(rows, position_ids)
    else:
        output["positions"] = report_sample(rows, POSITION, boundary)
        sampled_positions = [(position_id, None) for position_id in position_ids[:3]]
    output["investment_samples"] = []
    for position_id, kind in sampled_positions:
        rows, boundary = cursor_sample(get, f"/v2/investments/{position_id}/transactions")
        scoped_ids(rows, "investmentId", position_id, optional_parent=True)
        sample = report_sample(
            rows, MOVEMENT, boundary, group_field="type",
            allowed_groups=("BUY", "SELL", "TAX", "TRANSFER", "INTEREST", "AMORTIZATION"),
        )
        if avenue:
            sample["position_type"] = kind
            sample["reported_currencies"] = avenue_currency_counts(rows)
        output["investment_samples"].append(sample)
    output["positions_sampled_for_movements"] = len(output["investment_samples"])
    if avenue:
        return
    try:
        rows, boundary = numbered_sample(get, "/categories")
    except LabError as error:
        if str(error) not in ("HTTP_403", "HTTP_404"):
            raise
        output["category_catalog"] = str(error)
    else:
        output["category_catalog"] = report_sample(rows, "id", boundary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("institution", choices=("Nubank", "Avenue"))
    args = parser.parse_args()
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        print("INTERACTIVE_PRIVATE_TERMINAL_REQUIRED", file=sys.stderr)
        return 1

    output = {"institution": args.institution, "authority": "EXTERNAL_OBSERVATION"}
    try:
        if input(f"Confirme autorização de leitura para {args.institution} ({APPROVAL}): ") != APPROVAL:
            raise LabError("APPROVAL_REQUIRED")
        item_id = read_uuid("itemId autorizado")
        client_id = read_uuid("Client ID")
        client_secret = read_client_secret()
        transport = PassportHTTP()
        output["http"] = transport.http_status
        try:
            transport.authorize(client_id, client_secret)
        finally:
            del client_id, client_secret
        observe(transport.get, item_id, args.institution, output, read_avenue_clearing=read_avenue_reference)
    except (KeyboardInterrupt, EOFError, GetPassWarning):
        output["result"] = "CANCELLED_OR_PRIVATE_INPUT_UNAVAILABLE"
    except LabError as error:
        output["result"] = str(error)
    except Exception:
        output["result"] = "UNEXPECTED_PILOT_ERROR"
    else:
        output["result"] = "SAMPLE_COLLECTED"
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0 if output["result"] == "SAMPLE_COLLECTED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
