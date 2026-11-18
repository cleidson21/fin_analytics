"""Fixed synthetic HTTP pilot; composition of R4, never personal Planning context."""
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from backend.application.ai_runtime.contracts import CostUsage
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.integrations.ai.gemini_provider import GeminiAIProvider, GeminiFreeTierLabPermit
from backend.integrations.ai.gemini_synthetic_demo import laboratory_runtime, laboratory_request
from backend.integrations.ai.ollama_synthetic_demo import FACTS, SOURCE_ID, validate_fixture

MODEL = "models/gemini-3.5-flash-lite"
CONSENT = "planning-gemini-synthetic-v1"


def provision_synthetic_journal(directory):
    """Explicit one-time provisioning only; never called by HTTP/config loading."""
    path = Path(directory) / "planning-gemini-one-use.sqlite"
    from backend.database.disposable import require_disposable_sqlite_path
    require_disposable_sqlite_path(path)
    # Refuse replacement, including an already consumed authorization.
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("CREATE TABLE claim (id INTEGER PRIMARY KEY CHECK(id=1), claimed_at TEXT)")
        connection.execute("INSERT INTO claim VALUES (1, NULL)")
        connection.commit()


class LabError(Exception):
    def __init__(self, code, status=403):
        self.code, self.status = code, status


class GeminiPlanningLab:
    def __init__(self, *, provider_factory, audit_configuration, directory, allowed_users, expires_at):
        self.provider_factory = provider_factory
        self.audit_configuration = Path(audit_configuration)
        self.directory = Path(directory)
        self.allowed_users = frozenset(allowed_users)
        self.expires_at = expires_at
        # Explicit pre-existing private directory: never silently reset a permit.
        if not self.directory.is_dir() or self.directory.is_symlink():
            raise LabError("LAB_UNAVAILABLE", 503)
        self.claim_path = self.directory / "planning-gemini-one-use.sqlite"
        from backend.database.disposable import require_disposable_sqlite_path
        require_disposable_sqlite_path(self.claim_path)
        require_disposable_sqlite_path(self.directory / "planning-gemini-audit.sqlite")

    def authorize(self, principal):
        if str(principal.id) not in self.allowed_users or datetime.now(timezone.utc) >= self.expires_at:
            raise LabError("AUTHORIZATION_DENIED")

    def consumed(self):
        try:
            with closing(sqlite3.connect(self.claim_path.as_uri() + "?mode=ro", uri=True)) as connection:
                row = connection.execute("SELECT claimed_at FROM claim WHERE id=1").fetchone()
                if row is None:
                    raise ValueError
                return row[0] is not None
        except Exception:
            raise LabError("LAB_UNAVAILABLE", 503) from None

    def _claim(self):
        # Cross-worker/process transaction. Claim is never cleared, even on failure.
        if not self.claim_path.is_file() or self.claim_path.is_symlink():
            raise LabError("LAB_UNAVAILABLE", 503)
        with closing(sqlite3.connect(self.claim_path.as_uri() + "?mode=rw", uri=True, timeout=2)) as connection:
            connection.execute("PRAGMA synchronous=FULL")
            cursor = connection.execute("UPDATE claim SET claimed_at=? WHERE id=1 AND claimed_at IS NULL", (datetime.now(timezone.utc).isoformat(),))
            if cursor.rowcount != 1:
                raise LabError("LAB_ALREADY_USED", 409) from None
            connection.commit()

    async def execute(self, principal, *, consent):
        self.authorize(principal)
        if consent != CONSENT:
            raise LabError("CONSENT_REQUIRED")
        self._claim()
        provider = self.provider_factory()
        runtime = None
        try:
            runtime, _, _ = await laboratory_runtime(provider, model_id=MODEL,
                private_configuration=self.audit_configuration,
                audit_path=self.directory / "planning-gemini-audit.sqlite")
            request = laboratory_request(principal, request_id="planning.lab." + uuid4().hex)
            result = await runtime.execute(request, principal=principal, provider_id="gemini", model_id=MODEL,
                cost_bound=CostUsage(Decimal("0"), "USD", False),
                factual_validator=lambda response: validate_fixture(response, compact=True))
            payload = {"status": "APPROVED", "fixture_version": "synthetic.planning.fixture-v1",
                "simulation": provider._simulation,
                "model_id": result.model_id, "provider_id": "gemini", "validation": "VALIDATED",
                "output": dict(result.structured_output), "sources": [SOURCE_ID],
                "metrics": dict(provider.last_metrics), "cost_condition": "OWNER_ATTESTED_FREE_TIER_NOT_INVOICE_VERIFIED"}
            from backend.application.services.approved_lab_responses import approved_lab_responses
            final = runtime.sink.inspect().records[-1]
            if final.metadata['request_id'] != request.request_id or final.metadata['stage'] != 'RESULT':
                raise LabError('AUDIT_UNAVAILABLE', 503)
            return approved_lab_responses.put(str(principal.id), payload,
                operation_id=request.request_id, audit_reference=final.metadata['event_id'])
        finally:
            await provider.aclose()


def configured_lab(private_file):
    """Private owner attestation, user allowlist and audit config; no secret output."""
    try:
        config_path = Path(private_file).resolve(strict=True)
        config = json.loads(config_path.read_text(encoding="utf-8"))
        expiry = datetime.fromisoformat(config["expires_at"])
        if (config["project"] != "Default Gemini Project" or config["model_id"] != MODEL
                or config["key_match_confirmed"] is not True or config["free_tier_confirmed"] is not True
                or config["billing_unchanged_confirmed"] is not True or config["free_model_eligible"] is not True
                or expiry.tzinfo is None or not 0 < (expiry-datetime.now(timezone.utc)).total_seconds() <= 1800
                or not isinstance(config["allowed_user_ids"], list) or not config["allowed_user_ids"]):
            raise ValueError
        from backend.integrations.ai.gemini_lab_credentials import load_root_gemini_lab_credential
        credential = load_root_gemini_lab_credential()
        credential.require_current_source()
        key = credential.api_key
        permit = GeminiFreeTierLabPermit(effective_key=key, confirmed_project=config["project"],
            owner_confirmed_key_match=True, owner_confirmed_free_tier=True,
            effective_source="ROOT_DOTENV_GEMINI_API_KEY",
            confirmation_reference="TSK-R4-E-LIVE-U1/OWNER_VISUAL_MATCH", expires_at=expiry)

        def provider_factory():
            credential.require_current_source()
            return GeminiAIProvider(api_key=credential.api_key,
                structured_model_ids=frozenset({MODEL}), live_permit=permit, timeout_seconds=20)

        return GeminiPlanningLab(provider_factory=provider_factory,
            audit_configuration=config_path.parent / "audit-private.json", directory=config_path.parent,
            allowed_users=config["allowed_user_ids"], expires_at=expiry)
    except Exception:
        raise LabError("LAB_UNAVAILABLE", 503) from None
