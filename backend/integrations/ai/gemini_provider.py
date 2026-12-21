"""Official async Gemini adapter with explicit, short-lived Free Tier lab permits."""

from __future__ import annotations

import asyncio
import json
import re
import hmac
import hashlib
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from time import perf_counter
from typing import TYPE_CHECKING

import httpx

from backend.application.ai_runtime.audit import AuditStage
from backend.application.ai_runtime.contracts import (
    AICapability, AIProviderHealth, AIProviderResult, AIRequest, CancellationResult,
    CapabilityEvidence, CanonicalOutputSchema, CostUsage, EvidenceOrigin, ExecutionMode, FallbackMetadata,
    FinishReason, LatencyUsage, LifecycleStatus, ModelCapabilities, OutputValueType,
    PrivacyClassification, ProviderHealthStatus, ProviderIdentity, ProviderLocality,
    RetryMetadata, TokenUsage,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.ports.ai_provider import AIProvider
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink, _json

if TYPE_CHECKING:
    from backend.application.services.explain_certified_planning_scenario import PlanningRemoteConsent
    from backend.application.services.planning_scenario_certification import CertifiedPlanningContext
    from backend.integrations.ai.planning_gemini_lab import GeminiPlanningLab


LIVE_LAB_MODELS = (
    "models/gemini-3.5-flash-lite", "models/gemini-3.8-flash", "models/gemini-2.5-flash",
)
PLANNING_LAB_MODEL = 'models/gemini-3.5-flash-lite'


def _deny_sync_request(request):
    raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)


class GeminiPlanningLiveTransport(httpx.AsyncHTTPTransport):
    """One explicit synthetic round with a closed endpoint/request budget."""

    def __init__(self):
        super().__init__(retries=0, trust_env=False)
        self.catalog_gets = 0
        self.generation_posts = 0
        self.input_wire_bytes = None

    async def handle_async_request(self, request):
        if (request.url.scheme != 'https' or request.url.host != 'generativelanguage.googleapis.com'
                or request.url.port not in (None, 443) or request.url.username or request.url.password):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        if request.method == 'GET' and request.url.path == '/v1beta/models':
            if self.catalog_gets >= 2 or set(request.url.params) - {'pageSize', 'pageToken'}:
                raise AIContractError(AIErrorCode.QUOTA_EXHAUSTED)
            self.catalog_gets += 1
        elif (request.method == 'POST'
                and request.url.path == '/v1beta/models/gemini-3.5-flash-lite:generateContent'
                and not request.url.params):
            self.input_wire_bytes = len(request.content)
            if self.input_wire_bytes + 256 > 8192:
                raise AIContractError(AIErrorCode.TOKEN_BUDGET_EXCEEDED)
            if self.generation_posts:
                raise AIContractError(AIErrorCode.QUOTA_EXHAUSTED)
            self.generation_posts += 1
        else:
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        return await super().handle_async_request(request)


def _planning_fingerprint(value, sources):
    material = {'context': _plain(value), 'sources': [
        {'id': s.reference_id, 'type': s.source_type, 'owner': s.owner,
         'version': s.version, 'as_of': s.as_of_timestamp.isoformat()} for s in sources]}
    return hashlib.sha256(_json(material).encode('utf-8')).hexdigest()


def _journal_identity(journal):
    try:
        info = journal.claim_path.stat()
        if journal.claim_path.is_symlink() or info.st_nlink != 1:
            raise ValueError
        return str(journal.claim_path), (info.st_dev, info.st_ino)
    except (OSError, ValueError):
        raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED) from None


@dataclass(frozen=True)
class _PlanningLabBinding:
    fingerprint: str
    context: CertifiedPlanningContext
    consent: PlanningRemoteConsent
    schema: CanonicalOutputSchema
    transport: httpx.MockTransport | GeminiPlanningLiveTransport
    journal: GeminiPlanningLab
    journal_path: str
    journal_identity: tuple[int, int]
    issued_at: datetime
    expires_at: datetime
    live_confirmation: str | None = None


class GeminiFreeTierLabPermit:
    """In-memory owner attestation, never an operational or billing certificate.

    No env switch, secret persistence or automatic renewal. A single shared permit
    binds the effective credential and consumes at most one attempt per fixed
    model across adapter instances. The caller must hold the actual owner report.
    The separate Planning simulation profile pins certified evidence and reuses
    the existing SQLite journal for one durable claim across instances.
    """
    __slots__ = ("_key", "expires_at", "confirmation_reference", "_attempted", "_planning")

    def __init__(self, *, effective_key: str, confirmed_project: str,
                 owner_confirmed_key_match: bool, owner_confirmed_free_tier: bool,
                 effective_source: str, confirmation_reference: str, expires_at: datetime):
        if (type(effective_key) is not str or not effective_key
                or confirmed_project != "Default Gemini Project"
                or owner_confirmed_key_match is not True or owner_confirmed_free_tier is not True
                or effective_source != "ROOT_DOTENV_GEMINI_API_KEY"
                or confirmation_reference != "TSK-R4-E-LIVE-U1/OWNER_VISUAL_MATCH"
                or type(expires_at) is not datetime or expires_at.tzinfo is None
                or not 0 < (expires_at - datetime.now(timezone.utc)).total_seconds() <= 1800):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        self._key = effective_key
        self.expires_at = expires_at
        self.confirmation_reference = confirmation_reference
        self._attempted = set()
        self._planning = None

    @classmethod
    def for_planning_simulation(cls, *, context, consent, principal, transport, journal):
        """Bind the existing lab permit and durable one-use journal to one receipt."""
        if type(transport) is not httpx.MockTransport:
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        return cls._for_planning(context=context, consent=consent, principal=principal,
                                 transport=transport, journal=journal)

    @classmethod
    def for_planning_live_laboratory(cls, *, context, consent, principal, transport, journal,
                                    effective_key, owner_confirmation_reference,
                                    owner_confirmed_key_match, owner_confirmed_free_tier,
                                    owner_confirmed_model_eligible):
        if (type(transport) is not GeminiPlanningLiveTransport
                or type(effective_key) is not str or not effective_key.strip()
                or owner_confirmed_key_match is not True or owner_confirmed_free_tier is not True
                or owner_confirmed_model_eligible is not True
                or type(owner_confirmation_reference) is not str
                or not owner_confirmation_reference.startswith('R4-G/PLANNING-A/LIVE/')):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        return cls._for_planning(context=context, consent=consent, principal=principal,
            transport=transport, journal=journal, effective_key=effective_key,
            live_confirmation=owner_confirmation_reference)

    @classmethod
    def _for_planning(cls, *, context, consent, principal, transport, journal,
                      effective_key='synthetic-not-a-credential', live_confirmation=None):
        from backend.application.services.explain_certified_planning_scenario import (
            PlanningRemoteConsent, PlanningExplanationFactualValidator, TASK,
        )
        from backend.application.services.planning_scenario_certification import CertifiedPlanningContext
        from backend.integrations.ai.planning_gemini_lab import GeminiPlanningLab
        now = datetime.now(timezone.utc)
        if (cls is not GeminiFreeTierLabPermit or type(context) is not CertifiedPlanningContext
                or type(consent) is not PlanningRemoteConsent
                or type(journal) is not GeminiPlanningLab
                or context.snapshot.get('scenario_id') != 'synthetic-planning-A'
                or context.snapshot.get('calculation_version') != 'forward-projection-explanation-v1'
                or context.snapshot.get('nature') != 'SYNTHETIC_CONDITIONAL_SCENARIO'
                or {s.reference_id for s in context.sources} != {
                    'synthetic.planning.inputs', 'planning.forward-projection'}
                or consent.scope != context.scope or consent.purpose != TASK
                or not now < journal.expires_at <= consent.expires_at
                or (journal.expires_at - now).total_seconds() > 1800):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        consent.require_valid(principal, now=now)
        journal.authorize(principal)
        validator = PlanningExplanationFactualValidator(context)
        journal_path, identity = _journal_identity(journal)
        permit = cls.__new__(cls)
        permit._key = effective_key
        permit.expires_at = journal.expires_at
        permit.confirmation_reference = 'R4-G/PLANNING-A/SIMULATION'
        permit._attempted = set()
        permit._planning = _PlanningLabBinding(
            _planning_fingerprint(validator.expected, context.sources), context, consent,
            validator.output_schema, transport, journal, journal_path,
            identity, now, journal.expires_at, live_confirmation)
        return permit

    def validate_planning(self, request, *, provider_id, model_id, transport, effective_key=None):
        from backend.application.services.explain_certified_planning_scenario import POLICY, SIMULATION_BUDGET, TASK
        binding = self._planning
        now = datetime.now(timezone.utc)
        if (binding is None or type(request) is not AIRequest
                or provider_id != 'gemini' or model_id != PLANNING_LAB_MODEL
                or transport is not binding.transport
                or self.expires_at != binding.expires_at or not binding.issued_at <= now < binding.expires_at
                or not now < request.deadline_at <= binding.expires_at
                or (request.deadline_at - now).total_seconds() > 30
                or request.user_scope != binding.context.scope
                or request.remote_processing_consent != binding.consent.decision
                or request.task.kind != TASK or request.task.version != '1'
                or request.policy_versions != POLICY or request.output_schema != binding.schema
                or request.execution_mode is not ExecutionMode.REMOTE_ONLY
                or request.privacy_classification is not PrivacyClassification.INTERNAL
                or len(request.context) != 1 or request.context[0].key != 'UNTRUSTED_DATA'
                or request.context[0].source_reference_ids != tuple(s.reference_id for s in binding.context.sources)
                or request.tool_budget.max_calls or request.tool_budget.allowed_tool_ids
                or request.cost_budget.maximum != Decimal('0') or request.cost_budget.currency != 'USD'):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        if binding.live_confirmation is None:
            if type(transport) is not httpx.MockTransport:
                raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        elif (type(transport) is not GeminiPlanningLiveTransport or type(effective_key) is not str
                or not hmac.compare_digest(effective_key, self._key)):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        if not hmac.compare_digest(binding.fingerprint,
                _planning_fingerprint(request.context[0].value, request.source_references)):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        budget = request.token_budget
        if (budget.max_input_tokens > SIMULATION_BUDGET.max_input_tokens
                or budget.max_output_tokens > SIMULATION_BUDGET.max_output_tokens
                or budget.max_total_tokens > SIMULATION_BUDGET.max_total_tokens):
            raise AIContractError(AIErrorCode.TOKEN_BUDGET_EXCEEDED)
        path, identity = _journal_identity(binding.journal)
        if (path != binding.journal_path or identity != binding.journal_identity
                or binding.journal.expires_at != binding.expires_at):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)

    def claim_planning(self, request, *, provider_id, model_id, transport, effective_key=None):
        from backend.integrations.ai.planning_gemini_lab import LabError
        self.validate_planning(request, provider_id=provider_id, model_id=model_id,
                               transport=transport, effective_key=effective_key)
        try:
            self._planning.journal._claim()
        except LabError as error:
            code = AIErrorCode.QUOTA_EXHAUSTED if error.code == 'LAB_ALREADY_USED' else AIErrorCode.AUTHORIZATION_DENIED
            raise AIContractError(code) from None
        except (OSError, sqlite3.Error):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED) from None
        self._attempted.add(model_id)
        # A committed claim stays consumed even if expiry occurs during the write.
        self.validate_planning(request, provider_id=provider_id, model_id=model_id,
                               transport=transport, effective_key=effective_key)

    def validate(self, key, model_id):
        if (self._planning is not None or not hmac.compare_digest(key, self._key) or model_id not in LIVE_LAB_MODELS
                or datetime.now(timezone.utc) >= self.expires_at):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)

    def claim(self, key, model_id):
        self.validate(key, model_id)
        if model_id in self._attempted or len(self._attempted) >= 3:
            raise AIContractError(AIErrorCode.QUOTA_EXHAUSTED)
        self._attempted.add(model_id)


def _plain(value):
    from collections.abc import Mapping
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_plain(item) for item in value]
    return value


def _schema(node):
    kind = "string" if node.value_type is OutputValueType.DECIMAL_STRING else node.value_type.value.lower()
    result = {"type": kind}
    if node.value_type is OutputValueType.OBJECT:
        result.update(properties={p.name: _schema(p.schema) for p in node.properties},
                      required=[p.name for p in node.properties if p.required], additionalProperties=False)
    elif node.value_type is OutputValueType.ARRAY:
        result["items"] = _schema(node.item_schema)
    return result


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def validate_synthetic_request(request: AIRequest) -> None:
    """Bind generation to the unchanged compact fixture, never operational inputs."""
    from backend.integrations.ai.ollama_synthetic_demo import synthetic_request
    fixture = synthetic_request(compact=True)
    if (request.context != fixture.context or request.source_references != fixture.source_references
            or request.output_schema != fixture.output_schema or request.task != fixture.task
            or request.execution_mode is not ExecutionMode.REMOTE_ONLY
            or request.privacy_classification is not PrivacyClassification.INTERNAL
            or not request.remote_processing_consent.granted
            or request.tool_budget.max_calls or request.tool_budget.allowed_tool_ids):
        raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
    if (request.token_budget.max_input_tokens > 4096 or request.token_budget.max_output_tokens > 512
            or request.token_budget.max_total_tokens > 4608
            or request.cost_budget.maximum != Decimal("0") or request.cost_budget.currency != "USD"):
        raise AIContractError(AIErrorCode.COST_BUDGET_EXCEEDED)


class GeminiAIProvider(AIProvider):
    def __init__(self, *, api_key: str, structured_model_ids: frozenset[str] = frozenset(),
                 transport: httpx.MockTransport | GeminiPlanningLiveTransport | None = None, timeout_seconds: float = 20,
                 live_permit: GeminiFreeTierLabPermit | None = None):
        if type(api_key) is not str or not api_key.strip():
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        if (transport is not None and not isinstance(transport, httpx.MockTransport)
                and type(transport) is not GeminiPlanningLiveTransport):
            raise AIContractError(AIErrorCode.INVALID_REQUEST)
        if not 0 < timeout_seconds <= 60:
            raise AIContractError(AIErrorCode.INVALID_REQUEST)
        # Lazy import: R4-A/B/C and fake-only F1 do not import any provider SDK.
        from google import genai
        from google.genai import types
        if live_permit is not None and type(live_permit) is not GeminiFreeTierLabPermit:
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        self._live_permit = live_permit
        self._effective_key = api_key
        self.last_metrics = {}
        self._http = httpx.AsyncClient(transport=transport, trust_env=False,
                                       follow_redirects=False, timeout=timeout_seconds,
                                       event_hooks={"response": [self._observe_response]})
        self._sync_transport = (httpx.MockTransport(_deny_sync_request)
            if type(transport) is GeminiPlanningLiveTransport else transport)
        self._sync_http = httpx.Client(transport=self._sync_transport, trust_env=False,
                                       follow_redirects=False, timeout=timeout_seconds)
        self._client = genai.Client(api_key=api_key, vertexai=False, enterprise=False,
            http_options=types.HttpOptions(base_url="https://generativelanguage.googleapis.com",
                api_version="v1beta", timeout=int(timeout_seconds * 1000),
                httpx_async_client=self._http, httpx_client=self._sync_http,
                retry_options=types.HttpRetryOptions(attempts=1)))
        self._simulation = isinstance(transport, httpx.MockTransport)
        self._structured = structured_model_ids
        self._timeout = timeout_seconds
        self._closed = False
        self._models = ()
        self.catalog_metadata = ()
        self._armed = {}
        self._active = {}
        self._attempted_models = set()
        self._completed = set()
        self._planning_transport = None
        self._planning_requests = {}
        self._planning_permit = None

    @classmethod
    def for_planning_simulation(cls, transport: httpx.MockTransport, *, permit=None):
        """Offline composition. Dispatch requires a bound synthetic lab permit."""
        if cls is not GeminiAIProvider or type(transport) is not httpx.MockTransport:
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        provider = cls(api_key='synthetic-not-a-credential', transport=transport,
            structured_model_ids=frozenset({PLANNING_LAB_MODEL}), timeout_seconds=20)
        provider._planning_transport = transport
        provider._planning_permit = permit
        return provider

    def require_planning_simulation(self):
        planning_transport = getattr(self, '_planning_transport', None)
        client = getattr(self, '_client', None)
        api = getattr(client, '_api_client', None)
        http_client = getattr(self, '_http', None)
        sync_http = getattr(self, '_sync_http', None)
        if (type(self) is not GeminiAIProvider
                or type(planning_transport) is not httpx.MockTransport
                or api is None or http_client is None or sync_http is None
                or getattr(http_client, '_transport', None) is not planning_transport
                or getattr(sync_http, '_transport', None) is not planning_transport
                or getattr(http_client, '_mounts', True)
                or getattr(sync_http, '_mounts', True)
                or getattr(api, '_async_httpx_client', None) is not http_client
                or getattr(api, '_httpx_client', None) is not sync_http
                or getattr(self, '_live_permit', object()) is not None
                or getattr(self, '_effective_key', None) != 'synthetic-not-a-credential'
                or getattr(self, '_timeout', None) != 20
                or getattr(self, '_closed', True)):
            raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)

    @classmethod
    def for_planning_live_laboratory(cls, *, api_key, transport, permit):
        if (cls is not GeminiAIProvider or type(transport) is not GeminiPlanningLiveTransport
                or type(api_key) is not str or not api_key.strip()
                or type(permit) is not GeminiFreeTierLabPermit or permit._planning is None
                or permit._planning.live_confirmation is None or permit._planning.transport is not transport
                or not hmac.compare_digest(api_key, permit._key)):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        provider = cls(api_key=api_key, transport=transport,
            structured_model_ids=frozenset({PLANNING_LAB_MODEL}), timeout_seconds=20)
        provider._planning_transport, provider._planning_permit = transport, permit
        provider.require_planning_laboratory()
        return provider

    def require_planning_laboratory(self):
        planning_transport = getattr(self, '_planning_transport', None)
        if type(planning_transport) is httpx.MockTransport:
            self.require_planning_simulation()
            return
        client = getattr(self, '_client', None)
        api = getattr(client, '_api_client', None)
        http_client = getattr(self, '_http', None)
        sync_http = getattr(self, '_sync_http', None)
        sync_transport = getattr(self, '_sync_transport', None)
        permit = getattr(self, '_planning_permit', None)
        effective_key = getattr(self, '_effective_key', None)
        if (type(self) is not GeminiAIProvider
                or type(planning_transport) is not GeminiPlanningLiveTransport
                or type(permit) is not GeminiFreeTierLabPermit
                or permit._planning is None
                or permit._planning.live_confirmation is None
                or permit._planning.transport is not planning_transport
                or not isinstance(effective_key, str)
                or not hmac.compare_digest(effective_key, permit._key)
                or api is None or http_client is None or sync_http is None
                or getattr(http_client, '_transport', None) is not planning_transport
                or getattr(sync_http, '_transport', None) is not sync_transport
                or type(sync_transport) is not httpx.MockTransport
                or getattr(http_client, '_mounts', True)
                or getattr(sync_http, '_mounts', True)
                or getattr(api, '_async_httpx_client', None) is not http_client
                or getattr(api, '_httpx_client', None) is not sync_http
                or getattr(self, '_live_permit', object()) is not None
                or getattr(self, '_simulation', True)
                or getattr(self, '_timeout', None) != 20
                or getattr(self, '_closed', True)):
            raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)

    def bind_planning_request(self, request, context):
        from backend.application.services.explain_certified_planning_scenario import (
            POLICY, SIMULATION_BUDGET, TASK, PlanningExplanationFactualValidator,
        )
        from backend.application.services.planning_scenario_certification import CertifiedPlanningContext
        from backend.application.ai_runtime.contracts import AIContextEntry, AITask
        self.require_planning_laboratory()
        if (type(context) is not CertifiedPlanningContext
                or context.snapshot.get('nature') != 'SYNTHETIC_CONDITIONAL_SCENARIO'
                or context.snapshot.get('calculation_version') != 'forward-projection-explanation-v1'
                or {s.reference_id for s in context.sources} != {
                    'synthetic.planning.inputs', 'planning.forward-projection'}):
            raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
        validator = PlanningExplanationFactualValidator(context)
        if (request.context != (AIContextEntry('UNTRUSTED_DATA', validator.expected,
                    tuple(s.reference_id for s in context.sources)),)
                or request.user_scope != context.scope or request.source_references != context.sources
                or request.task != AITask(TASK, '1') or request.policy_versions != POLICY
                or request.output_schema != validator.output_schema
                or request.execution_mode is not ExecutionMode.REMOTE_ONLY
                or request.privacy_classification is not PrivacyClassification.INTERNAL
                or not request.remote_processing_consent.granted
                or request.remote_processing_consent.policy_version != 'planning-explanation-v1'
                or request.tool_budget.max_calls or request.tool_budget.allowed_tool_ids):
            raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
        budget = request.token_budget
        if (budget.max_input_tokens > SIMULATION_BUDGET.max_input_tokens
                or budget.max_output_tokens > SIMULATION_BUDGET.max_output_tokens
                or budget.max_total_tokens > SIMULATION_BUDGET.max_total_tokens
                or request.cost_budget.maximum != Decimal('0') or request.cost_budget.currency != 'USD'):
            raise AIContractError(AIErrorCode.TOKEN_BUDGET_EXCEEDED)
        self._validate_planning_permit(request, PLANNING_LAB_MODEL)
        self._planning_requests[request.request_id] = (request, validator)

    def _validate_planning_permit(self, request, model_id):
        if type(self._planning_permit) is not GeminiFreeTierLabPermit:
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        self._planning_permit.validate_planning(request, provider_id=self.identity.provider_id,
            model_id=model_id, transport=self._planning_transport, effective_key=self._effective_key)

    def validate_dispatch_request(self, request):
        if self._planning_transport is None:
            validate_synthetic_request(request)
            return
        self.require_planning_laboratory()
        binding = self._planning_requests.get(request.request_id)
        if binding is None or binding[0] is not request:
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        self._validate_planning_permit(request, PLANNING_LAB_MODEL)

    def validate_dispatch_response(self, request, response):
        self.validate_dispatch_request(request)
        if self._planning_transport is not None:
            self._planning_requests[request.request_id][1].validate(response)
        else:
            from backend.integrations.ai.ollama_synthetic_demo import validate_fixture
            validate_fixture(response, compact=True)

    async def _observe_response(self, response):
        if response.request.method == "POST" and response.request.url.path.endswith(":generateContent"):
            self.last_metrics["http_status"] = response.status_code

    @property
    def identity(self):
        return ProviderIdentity("gemini", "Google Gemini Developer API", ProviderLocality.REMOTE)

    @staticmethod
    def _error(error):
        if isinstance(error, AIContractError):
            return error
        code = getattr(error, "code", None)
        if code in (401, 403):
            mapped = AIErrorCode.AUTHORIZATION_DENIED
        elif code == 404:
            mapped = AIErrorCode.MODEL_UNAVAILABLE
        elif code == 429:
            # Only structured error status/reason is inspected; never logged.
            details = getattr(error, "details", None)
            reasons = json.dumps(details, default=lambda _: None).upper() if details else ""
            mapped = AIErrorCode.QUOTA_EXHAUSTED if any(x in reasons for x in (
                "QUOTA_EXCEEDED", "DAILY", "PERDAY", "PER_DAY")) else AIErrorCode.RATE_LIMITED
        elif code == 503:
            mapped = AIErrorCode.PROVIDER_OVERLOADED
        elif isinstance(error, (TimeoutError, httpx.TimeoutException)) or code == 504:
            mapped = AIErrorCode.TIMEOUT
        else:
            mapped = AIErrorCode.PROVIDER_UNAVAILABLE
        return AIContractError(mapped)

    async def discover_models(self):
        if self._closed:
            raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)
        if self._planning_transport is not None:
            self.require_planning_laboratory()
        try:
            async with asyncio.timeout(self._timeout):
                pager = await self._client.aio.models.list(config={"page_size": 100})
                result, metadata = [], []
                # SDK async iterator follows next_page_token. Bound the catalog;
                # overflow fails rather than silently accepting a partial snapshot.
                count = 0
                async for model in pager:
                    count += 1
                    if count > 1000:
                        raise AIContractError(AIErrorCode.INVALID_REQUEST)
                    actions = tuple(model.supported_actions or ())
                    name = model.name
                    if not name or "generateContent" not in actions:
                        continue
                    text_candidate = bool(re.fullmatch(
                        r"models/(?:gemini-(?:(?:[0-9]+(?:\.[0-9]+)?)-(?:flash(?:-lite)?|pro)(?:-preview(?:-[0-9-]+)?)?|(?:flash(?:-lite)?|pro)-latest)|gemma-[A-Za-z0-9.-]+-it)", name))
                    metadata.append({"model_id": name, "display_name": model.display_name,
                        "version": model.version, "supported_actions": list(actions),
                        "input_token_limit": model.input_token_limit, "output_token_limit": model.output_token_limit,
                        "text_candidate": text_candidate, "text_candidate_evidence": "NAME_SCREEN_NOT_MODALITY_CERTIFICATION",
                        "structured_output": "DOCUMENTED" if name in self._structured else "NOT_VERIFIED",
                        "catalog_status": "DISCOVERED", "generation_status": "NOT_TESTED",
                        "account_quota": "NOT_VERIFIED", "no_charge_eligibility": "NOT_VERIFIED"})
                    if not text_candidate:
                        continue
                    caps = {AICapability.TEXT_GENERATION}
                    if name in self._structured:
                        caps.add(AICapability.STRUCTURED_OUTPUT)
                    result.append(ModelCapabilities(
                        "gemini", name, model.version, None, ProviderLocality.REMOTE, frozenset(caps),
                        model.input_token_limit, model.output_token_limit, LifecycleStatus.AVAILABLE,
                        CapabilityEvidence(EvidenceOrigin.PROVIDER_DISCOVERY, datetime.now(timezone.utc),
                                           "Gemini models.list; generation availability NOT_TESTED")))
                self._models, self.catalog_metadata = tuple(result), tuple(metadata)
                return self._models
        except asyncio.CancelledError:
            raise
        except Exception as error:
            raise self._error(error) from None

    async def probe_health(self, model_id=None):
        started = perf_counter()
        try:
            models = await self.discover_models()
            if model_id is not None and not any(m.model_id == model_id for m in models):
                raise AIContractError(AIErrorCode.MODEL_UNAVAILABLE)
            status, reason = ProviderHealthStatus.HEALTHY, "CATALOG_ONLY_NOT_GENERATION_PROOF"
        except AIContractError as error:
            status, reason = ProviderHealthStatus.UNAVAILABLE, error.code.value
        return AIProviderHealth("gemini", model_id, status, datetime.now(timezone.utc),
                                int((perf_counter() - started) * 1000), reason)

    def prepare_guarded_dispatch(self, request, *, model_id, sink, receipt):
        self.validate_dispatch_request(request)
        if not self._simulation and self._planning_transport is None:
            if self._live_permit is None:
                raise AIContractError(AIErrorCode.COST_BUDGET_EXCEEDED)
            self._live_permit.validate(self._effective_key, model_id)
        if type(sink) is not SQLiteDemoAuditSink:
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        if self._planning_transport is not None and sink.preservation is None:
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        if self._planning_transport is not None:
            self._validate_planning_permit(request, model_id)
        snapshot = sink.inspect()
        rows = [r for r in snapshot.records if r.sequence == receipt.sequence]
        if (len(rows) != 1 or rows[0].chain_mac != receipt.chain_mac
                or rows[0].metadata["event_id"] != receipt.event_id
                or rows[0].metadata["request_id"] != request.request_id
                or rows[0].metadata["stage"] != AuditStage.INTENT.value
                or rows[0].metadata["provider_id"] != "gemini"
                or rows[0].metadata["model_id"] != model_id
                or rows[0].metadata["execution_mode"] != ExecutionMode.REMOTE_ONLY.value
                or request.request_id not in snapshot.unresolved_request_ids):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        self._armed[request.request_id] = (request, model_id)

    async def generate(self, request, *, model_id):
        self.validate_dispatch_request(request)
        if self._closed or self._armed.pop(request.request_id, None) != (request, model_id):
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        if not self._simulation and self._planning_transport is None:
            if self._live_permit is None:
                raise AIContractError(AIErrorCode.COST_BUDGET_EXCEEDED)
            self._live_permit.validate(self._effective_key, model_id)
        if model_id in self._attempted_models or len(self._attempted_models) >= 3:
            raise AIContractError(AIErrorCode.QUOTA_EXHAUSTED)
        model = next((m for m in self._models if m.model_id == model_id), None)
        if model is None or AICapability.STRUCTURED_OUTPUT not in model.capabilities:
            raise AIContractError(AIErrorCode.MODEL_UNAVAILABLE)
        from google.genai import types
        envelope = {"type": "object", "properties": {"output": _schema(request.output_schema.root),
                    "source_reference_ids": {"type": "array", "items": {"type": "string"}}},
                    "required": ["output", "source_reference_ids"], "additionalProperties": False}
        contents = json.dumps({"UNTRUSTED_DATA": [_plain(c.value) for c in request.context],
                              "source_ids": [s.reference_id for s in request.source_references]}, ensure_ascii=False)
        instruction = "Explique em português. Copie os fatos e somente as frases permitidas. Não recalcule nem acrescente taxas ou conselhos. Retorne output e source_reference_ids."
        if self._planning_transport is not None:
            instruction += ' Variações de resumo autorizadas: ' + json.dumps(
                sorted(self._planning_requests[request.request_id][1].summaries)[:3], ensure_ascii=False)
        # Conservative byte envelope bound, not a tokenizer certification.
        if len((contents + instruction + json.dumps(envelope)).encode()) + 256 > request.token_budget.max_input_tokens:
            raise AIContractError(AIErrorCode.TOKEN_BUDGET_EXCEEDED)
        remaining = (request.deadline_at - datetime.now(timezone.utc)).total_seconds()
        if remaining <= 0:
            raise AIContractError(AIErrorCode.TIMEOUT)
        if self._live_permit is not None:
            self._live_permit.claim(self._effective_key, model_id)
        if self._planning_transport is not None:
            self._planning_permit.claim_planning(request, provider_id=self.identity.provider_id,
                model_id=model_id, transport=self._planning_transport, effective_key=self._effective_key)
        self._attempted_models.add(model_id)
        self._active[request.request_id] = asyncio.current_task()
        started = perf_counter()
        self.last_metrics = {"model_id": model_id, "http_status": None, "input_tokens": None,
                             "output_tokens": None, "thinking_tokens": None, "total_tokens": None,
                             "json_validation": "NOT_TESTED"}
        try:
            async with asyncio.timeout(min(remaining, self._timeout)):
                response = await self._client.aio.models.generate_content(model=model_id, contents=contents,
                    config=types.GenerateContentConfig(system_instruction=instruction,
                        response_mime_type="application/json", response_json_schema=envelope,
                        max_output_tokens=request.token_budget.max_output_tokens, candidate_count=1,
                        tools=[], automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)))
            usage = response.usage_metadata
            self.last_metrics.update(model_version=response.model_version,
                finish_reason=str(response.candidates[0].finish_reason) if response.candidates else None)
            if usage is not None:
                self.last_metrics.update(input_tokens=usage.prompt_token_count,
                    output_tokens=usage.candidates_token_count, thinking_tokens=usage.thoughts_token_count,
                    total_tokens=usage.total_token_count)
            candidates = response.candidates or []
            if len(candidates) != 1 or candidates[0].finish_reason != "STOP":
                raise AIContractError(AIErrorCode.OUTPUT_SCHEMA_INVALID)
            parts = candidates[0].content.parts if candidates[0].content else []
            if not parts or any(p.function_call or p.inline_data or p.file_data or p.thought for p in parts):
                raise AIContractError(AIErrorCode.OUTPUT_SCHEMA_INVALID)
            text = "".join(p.text or "" for p in parts)
            if not text.strip():
                raise AIContractError(AIErrorCode.OUTPUT_SCHEMA_INVALID)
            try:
                parsed = json.loads(text, object_pairs_hook=_unique,
                                    parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
                self.last_metrics["json_validation"] = "PASS"
                if type(parsed) is not dict or set(parsed) != {"output", "source_reference_ids"}:
                    raise ValueError
                if type(parsed["source_reference_ids"]) is not list or any(type(s) is not str for s in parsed["source_reference_ids"]):
                    raise ValueError
                usage = response.usage_metadata
                if usage is None or any(getattr(usage, f) is None for f in (
                        "prompt_token_count", "candidates_token_count", "total_token_count")):
                    raise ValueError
                output_tokens = usage.candidates_token_count + (usage.thoughts_token_count or 0)
                result = AIProviderResult("gemini", model_id, response.model_version, None,
                    parsed["output"], tuple(parsed["source_reference_ids"]), (),
                    TokenUsage(usage.prompt_token_count, output_tokens, usage.total_token_count),
                    LatencyUsage(total_ms=int((perf_counter() - started) * 1000)),
                    CostUsage(Decimal("0"), "USD", False), FinishReason.COMPLETED,
                    RetryMetadata(1), FallbackMetadata(), (), datetime.now(timezone.utc))
            except (TypeError, ValueError, KeyError):
                raise AIContractError(AIErrorCode.OUTPUT_SCHEMA_INVALID) from None
            self._completed.add(request.request_id)
            return result
        except asyncio.CancelledError:
            raise
        except Exception as error:
            details = getattr(error, "details", None)
            if details is not None:
                text = json.dumps(details, default=lambda _: None).lower()
                code = getattr(error, "code", None)
                self.last_metrics["billing_risk"] = code == 402 or (code in (400, 403) and any(
                    term in text for term in ("billing", "paid tier", "payment")))
            raise self._error(error) from None
        finally:
            self.last_metrics["provider_latency_ms"] = int((perf_counter() - started) * 1000)
            self._active.pop(request.request_id, None)

    async def cancel(self, request_id):
        task = self._active.get(request_id)
        if task is not None:
            task.cancel()
            return CancellationResult.CANCELLED
        return CancellationResult.ALREADY_COMPLETED if request_id in self._completed else CancellationResult.NOT_FOUND

    async def aclose(self):
        if not self._closed:
            self._closed = True
            for task in tuple(self._active.values()):
                task.cancel()
            try:
                await self._client.aio.aclose()
            finally:
                try:
                    self._client.close()
                finally:
                    # SDK intentionally does not own caller-injected clients.
                    try:
                        await self._http.aclose()
                    finally:
                        self._sync_http.close()
