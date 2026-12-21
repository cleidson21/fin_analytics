"""Read-only Planning interpretation with finite evidence-bound Portuguese output."""

from dataclasses import dataclass
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Mapping
from itertools import product
from uuid import uuid4

from backend.application.ai_runtime.contracts import (
    AICapability, AIContextEntry, AIRequest, AIResponse, AITask, CanonicalOutputSchema,
    CanonicalValue, CertifiedSourceReference, CostBudget, CostUsage, ExecutionMode, FactualValidationStatus,
    OutputProperty, OutputSchemaNode, OutputValueType, PolicyVersion, PrivacyClassification,
    ProviderLocality, RemoteProcessingConsent, ServerUserScope, TokenBudget, ToolBudget,
    ValidationSummary, freeze_canonical_value,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode, AIErrorMetadata
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.ai_tool_authorization import TrustedServerUserScopeResolver
from backend.application.services.planning_scenario_certification import (
    CertifiedPlanningContext, CertifiedPlanningScenario, PlanningScenarioCertification,
)

if TYPE_CHECKING:
    from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
    from backend.application.ports.ai_provider import AIProvider


TASK = "EXPLAIN_CERTIFIED_PLANNING_SCENARIO"
POLICY = (PolicyVersion("planning-explanation", "1"),)
BUDGET = TokenBudget(4096, 2048, 6144)
SIMULATION_BUDGET = TokenBudget(8192, 2048, 10240)


@dataclass(frozen=True)
class PlanningRemoteConsent:
    """Bind the existing R4 consent to principal, purpose, classification and expiry.

    None at the use case means ABSENT; granted=False is DENIED; granted=True
    becomes valid only after these checks. The SDK laboratory also requires an
    explicitly scoped one-use permit. Consent is never inferred from an API key.
    """

    scope: ServerUserScope
    decision: RemoteProcessingConsent
    purpose: str
    classification: PrivacyClassification
    expires_at: datetime

    def __post_init__(self):
        if (type(self.scope) is not ServerUserScope or type(self.decision) is not RemoteProcessingConsent
                or type(self.purpose) is not str or type(self.classification) is not PrivacyClassification
                or type(self.expires_at) is not datetime or self.expires_at.tzinfo is None):
            raise AIContractError(AIErrorCode.INVALID_REQUEST)

    def require_valid(self, principal: UserResponseDTO, *, now: datetime) -> None:
        if type(self.decision) is not RemoteProcessingConsent:
            raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
        TrustedServerUserScopeResolver().require_matches(
            self.scope, principal, request_id="planning-remote-consent")
        if not self.decision.granted:
            raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED,
                                  metadata=AIErrorMetadata(field="consent_denied"))
        if (self.purpose != TASK or self.classification is not PrivacyClassification.FINANCIAL
                or self.decision.policy_version != "planning-explanation-v1"
                or type(self.expires_at) is not datetime or self.expires_at.tzinfo is None
                or not self.scope.resolved_at <= self.decision.resolved_at <= now < self.expires_at):
            raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED,
                                  metadata=AIErrorMetadata(field="consent_invalid"))


def approved_representation(context: CertifiedPlanningContext) -> Mapping[str, CanonicalValue]:
    """Closed rendering: every number/date/premise comes from the backend receipt.

    No free narrative slots, numeric heuristics, new arithmetic or currency
    conversion. This conservative first use case intentionally sacrifices open
    phrasing so hallucinated advice/assumptions cannot reach a future frontend.
    """
    data = context.snapshot
    if data["completeness"] == "INCOMPLETE":
        summary = "O resultado do cenário está incompleto."
        meaning = "Não há evidências suficientes para explicar valores ou projeções."
        assumptions = ()
        limitations = ("Complete os dados e obtenha um resultado de Planning antes de interpretar valores.",)
    else:
        v, a = data["values"], data["assumptions"]
        summary = (f"No cenário hipotético, o patrimônio inicial de {v['initial_wealth']} {data['currency']} "
                   f"corresponde à projeção final de {v['final_wealth']} {data['currency']} "
                   f"no horizonte de {data['horizon_months']} meses.")
        meaning = (f"O resultado condicional inclui aportes de {v['total_contributions']} {data['currency']} "
                   f"e crescimento projetado de {v['total_projected_growth']} {data['currency']}, "
                   f"com referência em {data['as_of_date']} e último período em {data['period_end']}.")
        assumptions = (
            f"Aporte mensal assumido: {a['scenario_monthly_contribution']} {data['currency']}.",
            f"Retorno esperado assumido como fração anual: {a['expected_return_rate']}.",
            "O aporte e o retorno são premissas do cenário; não são observações ou garantias.",
            ("Os valores projetados são nominais." if a["output_mode"] == "NOMINAL"
             else "Os valores projetados estão na base real definida pelas premissas."),
            "Aportes considerados ao final de cada mês; taxa na base efetiva anual.",
        )
        if a["inflation_rate"] is not None:
            assumptions += (f"Inflação assumida como fração anual: {a['inflation_rate']}.",)
        limitations = ("Projeção condicionada às premissas; não garante resultado futuro.",
                       "Não inclui recomendação de compra ou venda nem conversão monetária.")
    return freeze_canonical_value({
        "scenario": data, "summary": summary, "financial_meaning": meaning,
        "important_assumptions": assumptions, "limitations": limitations,
        "source_reference_ids": tuple(s.reference_id for s in context.sources),
    }, "approved_planning_representation")


_DECIMAL_SCHEMA_KEYS = frozenset({
    "initial_wealth",
    "final_wealth",
    "total_contributions",
    "total_projected_growth",
    "scenario_monthly_contribution",
    "expected_return_rate",
    "inflation_rate",
})


def _schema(value, *, key: str | None = None) -> OutputSchemaNode:
    if isinstance(value, Mapping):
        return OutputSchemaNode(OutputValueType.OBJECT, properties=tuple(
            OutputProperty(k, _schema(v, key=k)) for k, v in value.items()))
    if type(value) is tuple:
        return OutputSchemaNode(OutputValueType.ARRAY, item_schema=OutputSchemaNode(OutputValueType.STRING))
    if value is None:
        return OutputSchemaNode(OutputValueType.NULL)
    if type(value) is int:
        return OutputSchemaNode(OutputValueType.INTEGER)
    if key in _DECIMAL_SCHEMA_KEYS and type(value) is str:
        return OutputSchemaNode(OutputValueType.DECIMAL_STRING)
    return OutputSchemaNode(OutputValueType.STRING)


def permitted_planning_summaries(context: CertifiedPlanningContext) -> frozenset[str]:
    """Finite evidence-derived phrasing, with no unchecked natural-language slot."""
    expected = approved_representation(context)
    data = context.snapshot
    summaries = {expected['summary']}
    if data['completeness'] != 'COMPLETE' or data['currency'] != 'BRL':
        return frozenset(summaries)

    def money_forms(value):
        amount = Decimal(value)
        localized = format(amount, ',f').replace(',', '_').replace('.', ',').replace('_', '.')
        forms = {f'{value} BRL', f'R$ {localized}'}
        # Alternate display scale only. No new financial fact is derived.
        if amount % Decimal('1000') == 0:
            scaled = format(amount / Decimal('1000'), 'f')
            if '.' in scaled:
                scaled = scaled.rstrip('0').rstrip('.')
            forms.add(f'R$ {scaled} mil')
        return forms

    values = data['values']
    months = data['horizon_months']
    finals = money_forms(values['final_wealth'])
    for final in finals:
        summaries.add(f'O patrimônio projetado alcança {final} ao final de {months} meses.')
        summaries.add(f'Após {months} meses, a projeção indica {final}.')
        summaries.add(f'Com as premissas informadas, a projeção termina em {final} após {months} meses.')
        if months == 12:
            summaries.add(f'Após um ano, a projeção indica {final}.')
    for initial, contribution, final in product(
            money_forms(values['initial_wealth']),
            money_forms(data['assumptions']['scenario_monthly_contribution']), finals):
        summaries.add(f'Partindo de {initial} e realizando aportes mensais de {contribution}, '
                      f'o cenário certificado apresenta {final} no encerramento do período.')
    return frozenset(summaries)


class PlanningExplanationFactualValidator:
    def __init__(self, context: CertifiedPlanningContext):
        self.expected = approved_representation(context)
        self.sources = context.sources
        self.summaries = permitted_planning_summaries(context)
        self.output_schema = CanonicalOutputSchema('planning-explanation', '1', _schema(self.expected), True)

    def validate(self, response: AIResponse) -> None:
        output = response.structured_output
        # Structured facts retain exact Decimal scale/provenance. Every prose
        # field also has a finite evidence-bound language. Unknown text fails.
        valid = (set(output) == set(self.expected)
                 and response.source_references == self.sources
                 and output.get('scenario') == self.expected['scenario']
                 and output.get('source_reference_ids') == self.expected['source_reference_ids']
                 and output.get('summary') in self.summaries
                 and output.get('financial_meaning') == self.expected['financial_meaning']
                 and Counter(output.get('important_assumptions', ())) == Counter(self.expected['important_assumptions'])
                 and Counter(output.get('limitations', ())) == Counter(self.expected['limitations']))
        if not valid:
            raise AIContractError(AIErrorCode.OUTPUT_SOURCE_INVALID,
                                  metadata=AIErrorMetadata(field="planning_evidence"))


def _display_decimal(value: Decimal) -> str:
    """Locale-independent display preserving every supplied decimal digit."""
    return format(value, ',f').replace(',', '_').replace('.', ',').replace('_', '.')


def _display_money(value: str, currency: str) -> str:
    if currency != 'BRL':
        return f'{value} {currency}'
    amount = Decimal(value)
    whole, _, fraction = _display_decimal(amount.copy_abs()).partition(',')
    prefix = '-R$' if amount < 0 else 'R$'
    return f'{prefix} {whole},{fraction.ljust(2, "0")}'


def _display_percent(value: str) -> str:
    # Exact unit presentation, independent of Decimal context precision.
    sign, digits, exponent = Decimal(value).as_tuple()
    percentage = Decimal((sign, digits, exponent + 2))
    whole, _, fraction = _display_decimal(percentage).partition(',')
    fraction = fraction.rstrip('0')
    return f'{whole}{"," + fraction if fraction else ""}%'


def _accessible_representation(content: Mapping[str, CanonicalValue]) -> Mapping[str, CanonicalValue]:
    """Application-authored display from already validated, immutable facts."""
    data = content['scenario']
    if data['completeness'] == 'INCOMPLETE':
        return content
    values, assumptions = data['values'], data['assumptions']
    currency = data['currency']
    months = data['horizon_months']
    horizon = '1 mês completo' if months == 1 else f'{months} meses completos'
    growth = values['total_projected_growth']
    growth_text = (
        'Neste cenário, a rentabilidade não acrescenta valor ao patrimônio.'
        if Decimal(growth) == 0 else
        f'O resultado da rentabilidade no período é de {_display_money(growth, currency)}.'
    )
    reference = date.fromisoformat(data['as_of_date'])
    period_end = date.fromisoformat(data['period_end'])
    as_of = f'{reference.day:02d}/{reference.month:02d}/{reference.year:04d}'
    last_month = f'{period_end.month:02d}/{period_end.year:04d}'
    premises = (
        f'Aporte mensal previsto de {_display_money(assumptions["scenario_monthly_contribution"], currency)}.',
        f'Rentabilidade {assumptions["return_type"].lower()} considerada de '
        f'{_display_percent(assumptions["expected_return_rate"])} ao ano.',
        'Os aportes estão previstos para o fim de cada mês.',
        ('Os valores são nominais, sem descontar a inflação.' if assumptions['output_mode'] == 'NOMINAL'
         else 'Os valores estão em poder de compra da data-base.'),
        f'Data-base de {as_of}. A projeção começa no mês completo seguinte '
        f'e termina na competência {last_month}.',
    )
    if assumptions['inflation_rate'] is not None:
        premises += (f'Inflação informada de {_display_percent(assumptions["inflation_rate"])} ao ano.',)
    return freeze_canonical_value({
        **content,
        'summary': f'Ao final de {horizon}, o patrimônio projetado é de '
                   f'{_display_money(values["final_wealth"], currency)}.',
        'financial_meaning': f'Você começa com {_display_money(values["initial_wealth"], currency)}. '
                             f'Os aportes previstos somam {_display_money(values["total_contributions"], currency)}. '
                             f'{growth_text}',
        'important_assumptions': premises,
        'limitations': (
            'Esta é uma projeção baseada nas premissas do cenário. O resultado futuro pode ser diferente.',
            'A explicação não recomenda a compra ou venda de investimentos e não faz conversão entre moedas.',
        ),
    }, 'local_planning_presentation')


@dataclass(frozen=True)
class PlanningScenarioExplanation:
    request_id: str
    content: Mapping[str, CanonicalValue]
    sources: tuple[CertifiedSourceReference, ...]
    validation: ValidationSummary
    provider_id: str
    model_id: str
    model_version: str | None
    status: str = "APPROVED"

    @property
    def presentation(self) -> Mapping[str, CanonicalValue]:
        """Local deterministic presentation. Original model text stays in content."""
        if self.status != 'APPROVED' or self.validation.factual is not FactualValidationStatus.VALIDATED:
            raise AIContractError(AIErrorCode.OUTPUT_SOURCE_INVALID)
        return _accessible_representation(self.content)


class ExplainCertifiedPlanningScenario:
    """Internal software use case, deliberately absent from HTTP/frontend wiring."""

    def __init__(self, *, source: PlanningScenarioCertification, runtime: "IsolatedAIRuntime",
                 provider: "AIProvider", model_id: str):
        from backend.integrations.ai.fake_provider import DeterministicFakeAIProvider
        from backend.integrations.ai.gemini_provider import GeminiAIProvider
        if type(provider) is GeminiAIProvider:
            provider.require_planning_laboratory()
            if getattr(runtime.sink, 'preservation', None) is None:
                raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)
        elif type(provider) is not DeterministicFakeAIProvider:
            raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)
        self.source, self.runtime, self.provider, self.model_id = source, runtime, provider, model_id

    async def explain(self, scenario: CertifiedPlanningScenario, *, principal: UserResponseDTO,
                      execution_mode: ExecutionMode = ExecutionMode.LOCAL_ONLY,
                      remote_consent: PlanningRemoteConsent | None = None) -> PlanningScenarioExplanation:
        context = self.source.resolve(scenario, principal=principal)
        now = self.runtime.guard.clock()
        from backend.integrations.ai.gemini_provider import GeminiAIProvider
        laboratory = type(self.provider) is GeminiAIProvider
        if laboratory:
            self.provider.require_planning_laboratory()
        if execution_mode is ExecutionMode.REMOTE_ONLY:
            if remote_consent is None:
                raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED,
                                      metadata=AIErrorMetadata(field="consent_absent"))
            if type(remote_consent) is not PlanningRemoteConsent:
                raise AIContractError(AIErrorCode.AUTHORIZATION_DENIED)
            remote_consent.require_valid(principal, now=now)
            if not laboratory:
                raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED,
                                      metadata=AIErrorMetadata(field="remote_planning_disabled"))
        elif execution_mode is not ExecutionMode.LOCAL_ONLY or laboratory:
            raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
        if not laboratory and self.provider.identity.locality is not ProviderLocality.LOCAL:
            raise AIContractError(AIErrorCode.PROVIDER_UNAVAILABLE)
        validator = PlanningExplanationFactualValidator(context)
        request = AIRequest(
            request_id=uuid4().hex, task=AITask(TASK, "1"), user_scope=context.scope,
            privacy_classification=PrivacyClassification.INTERNAL if laboratory else PrivacyClassification.FINANCIAL,
            remote_processing_consent=(remote_consent.decision if laboratory else
                RemoteProcessingConsent(False, "planning-explanation-v1", "not-requested", now)),
            required_capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
            context=(AIContextEntry("UNTRUSTED_DATA", validator.expected, tuple(s.reference_id for s in context.sources)),),
            source_references=context.sources,
            output_schema=validator.output_schema,
            tool_budget=ToolBudget(), token_budget=SIMULATION_BUDGET if laboratory else BUDGET,
            cost_budget=CostBudget(Decimal("0"), "USD" if laboratory else "BRL"),
            deadline_at=now + timedelta(seconds=30), policy_versions=POLICY,
            execution_mode=execution_mode,
        )
        if laboratory:
            self.provider.bind_planning_request(request, context)
        response = await self.runtime.execute(
            request, principal=principal, provider=self.provider, model_id=self.model_id,
            cost_bound=CostUsage(Decimal("0"), "USD" if laboratory else "BRL", False), factual_validator=validator.validate,
        )
        return PlanningScenarioExplanation(response.request_id, response.structured_output,
            response.source_references, response.validation, response.provider_id,
            response.model_id, response.model_version)
