import { fetchFromAPI, requestFromAPI } from "@/lib/api";

export interface GeminiLabResult {
  simulation?: boolean; expires_at?: string; approved_at?: string; operation_id?: string; audit_reference?: string;
  status: "APPROVED"; validation: "VALIDATED"; model_id: string; provider_id: string;
  output: { initial_wealth: string; monthly_contribution: string; hypothetical_final_wealth: string; horizon_months: number; explanation: string[] };
  sources: string[];
  metrics: { provider_latency_ms?: number; input_tokens?: number; output_tokens?: number; thinking_tokens?: number };
}
export function getGeminiLab(signal: AbortSignal) {
  return requestFromAPI<{ enabled: boolean; used: boolean; model_id: string }>("/planning/ai-lab/gemini-explanation", { signal });
}
export function generateGeminiLab(signal: AbortSignal) {
  return requestFromAPI<GeminiLabResult>("/planning/ai-lab/gemini-explanation", { method: "POST", signal,
    body: JSON.stringify({ explanation_requested: true, consent: true, consent_version: "planning-gemini-synthetic-v1" }) });
}

/** Planning API contracts. Financial values remain exact JSON decimal strings. */
export type DecimalString = string;
export type ISODateString = string;
export type ISODatetimeString = string;

/** The authenticated Planning API exposes only certified initial-wealth origins. */
export type InitialWealthSource =
  | "USER_PROVIDED_SCENARIO"
  | "GOAL_CURRENT_AMOUNT"
  | "INVESTMENT_PORTFOLIO_SNAPSHOT";
export type InitialWealthScope =
  | "USER_PROVIDED_SCENARIO"
  | "GOAL"
  | "INVESTMENT_PORTFOLIO";
export type RateBasis = "EFFECTIVE_ANNUAL";
export type ReturnType = "NOMINAL" | "REAL";
export type OutputMode = "NOMINAL" | "REAL";
export type ContributionTiming = "END_OF_MONTH";
export type TargetValueBasis = "NOMINAL" | "REAL";
export type ScenarioArchetype = "CONSERVATIVE" | "BASE" | "OPTIMISTIC";
export type TargetAchievementStatus =
  | "ALREADY_ACHIEVED"
  | "ACHIEVED"
  | "UNREACHABLE"
  | "NOT_REACHED_WITHIN_HORIZON";
export type RequiredContributionStatus =
  | "ALREADY_ACHIEVED"
  | "ZERO_CONTRIBUTION_REQUIRED"
  | "SOLVED"
  | "IMPOSSIBLE_HORIZON"
  | "OUT_OF_SUPPORTED_RANGE";
export type GoalPlanningStatus =
  | "PROJECTED_EARLY"
  | "PROJECTED_ON_TIME"
  | "PROJECTED_LATE"
  | "ALREADY_ACHIEVED"
  | "NOT_REACHED_WITHIN_HORIZON"
  | "INSUFFICIENT_DATA"
  | "NOT_APPLICABLE";
export type GoalStatus = "ACTIVE" | "ACHIEVED" | "PAUSED" | "CANCELLED";
export type GoalType =
  | "EMERGENCY_RESERVE"
  | "RETIREMENT"
  | "TRAVEL"
  | "PURCHASE"
  | "CUSTOM"
  | "WEALTH_TARGET"
  | "INVESTMENT_TARGET"
  | "DIVIDEND_INCOME"
  | "FINANCIAL_INDEPENDENCE";

export interface PlanningFactAsOf {
  reference_month: string | null;
  observed_at: ISODatetimeString | null;
}

export interface PlanningFactProvenance {
  source_type: string | null;
  goal_id: string | null;
  account_id: string | null;
  reference_month: string | null;
  run_id: string | null;
  created_at: ISODatetimeString | null;
  updated_at: ISODatetimeString | null;
}

export interface InitialWealthFact {
  source: InitialWealthSource;
  amount: DecimalString;
  scope: InitialWealthScope;
  as_of: PlanningFactAsOf;
  provenance: PlanningFactProvenance;
}

export interface PortfolioSourcePreview {
  availability: "AVAILABLE";
  source: "INVESTMENT_PORTFOLIO_SNAPSHOT";
  scope: "INVESTMENT_PORTFOLIO";
  amount: DecimalString;
  currency: "BRL";
  as_of_date: ISODateString;
  reference_month: string;
  source_type: "MYPROFIT_EVOLUCAO";
  snapshot_version_updated_at: ISODatetimeString;
}

export async function getPortfolioSourcePreview(asOfDate: ISODateString, signal: AbortSignal) {
  const preview = await requestFromAPI<PortfolioSourcePreview>(
    `/planning/portfolio-source-preview?as_of_date=${encodeURIComponent(asOfDate)}`, { signal },
  );
  if (preview?.availability !== "AVAILABLE" || preview.source !== "INVESTMENT_PORTFOLIO_SNAPSHOT"
    || preview.scope !== "INVESTMENT_PORTFOLIO" || preview.currency !== "BRL"
    || preview.source_type !== "MYPROFIT_EVOLUCAO" || preview.as_of_date !== asOfDate
    || typeof preview.amount !== "string" || !/^-?\d+(?:\.\d+)?$/.test(preview.amount)
    || !/^\d{4}-(0[1-9]|1[0-2])$/.test(preview.reference_month)
    || typeof preview.snapshot_version_updated_at !== "string") {
    throw new Error("Invalid portfolio preview contract");
  }
  return preview;
}

type PlanningReferenceStatus = "AVAILABLE" | "NO_OBSERVATION" | "UNCONFIRMED_FRESHNESS"
  | "DATE_OUT_OF_SCOPE" | "TEMPORALLY_INCOMPATIBLE" | "INVALID_OBSERVATION";

export interface PlanningSelicReference {
  status: PlanningReferenceStatus;
  as_of_date: ISODateString;
  consulted_at: ISODatetimeString;
  freshness: "CURRENT" | "UNKNOWN" | "STALE" | null;
  observation: {
    provider: "BCB_SGS";
    series_id: "432";
    unit: "PERCENT_PER_YEAR";
    value: DecimalString;
    observation_date: ISODateString;
    known_from: ISODatetimeString;
    source_url: string;
    license_id: string;
  } | null;
}

export function getPlanningSelicReference(asOfDate: ISODateString, signal: AbortSignal) {
  return requestFromAPI<PlanningSelicReference>(
    `/planning/selic-reference?as_of_date=${encodeURIComponent(asOfDate)}`, { signal },
  );
}

export interface PlanningIpcaReference {
  status: PlanningReferenceStatus;
  as_of_date: ISODateString;
  consulted_at: string;
  freshness: "CURRENT" | "UNKNOWN" | "STALE" | null;
  observation: {
    provider: "BCB_SGS";
    series_id: "433";
    unit: "PERCENT_MONTHLY_CHANGE";
    source_name: "IBGE";
    value: string;
    reference_period_end: ISODateString;
    known_from: string;
    source_url: string;
    license_id: string;
  } | null;
}

export function getPlanningIpcaReference(asOfDate: ISODateString, signal: AbortSignal) {
  return requestFromAPI<PlanningIpcaReference>(
    `/planning/ipca-reference?as_of_date=${encodeURIComponent(asOfDate)}`, { signal },
  );
}

export interface UserProvidedInitialWealthSelector {
  source: "USER_PROVIDED_SCENARIO";
  amount: DecimalString;
  observed_at: ISODatetimeString;
}

export interface GoalCurrentAmountInitialWealthSelector {
  source: "GOAL_CURRENT_AMOUNT";
  goal_id: string;
}

/** The backend resolves the authenticated MyProfit portfolio; clients supply no facts. */
export interface InvestmentPortfolioSnapshotInitialWealthSelector {
  source: "INVESTMENT_PORTFOLIO_SNAPSHOT";
}

export type InitialWealthSelector =
  | UserProvidedInitialWealthSelector
  | GoalCurrentAmountInitialWealthSelector
  | InvestmentPortfolioSnapshotInitialWealthSelector;

export interface GoalPathCurrentAmountInitialWealthSelector {
  source: "GOAL_CURRENT_AMOUNT";
}

export type GoalPlanningInitialWealthSelector =
  | UserProvidedInitialWealthSelector
  | GoalPathCurrentAmountInitialWealthSelector
  | InvestmentPortfolioSnapshotInitialWealthSelector;

export interface ProjectionAssumptions {
  as_of_date: ISODateString;
  scenario_monthly_contribution: DecimalString;
  expected_return_rate: DecimalString;
  return_type: ReturnType;
  output_mode: OutputMode;
  inflation_rate: DecimalString | null;
  horizon_months: number | null;
  target_date: ISODateString | null;
  rate_basis: RateBasis;
  contribution_timing: ContributionTiming;
}

export interface ProjectionPeriod {
  period: number;
  period_end: ISODateString;
  opening_wealth: DecimalString;
  contribution: DecimalString;
  projected_return: DecimalString;
  ending_wealth: DecimalString;
  cumulative_contributions: DecimalString;
  cumulative_projected_growth: DecimalString;
}

export interface ForwardProjectionResponse {
  explanation_reference?: PlanningExplanationReference;
  initial_wealth_fact: InitialWealthFact;
  assumptions: ProjectionAssumptions;
  effective_projection_annual_rate: DecimalString;
  monthly_equivalent_rate: DecimalString;
  periods: ProjectionPeriod[];
  initial_wealth: DecimalString;
  final_wealth: DecimalString;
  total_contributions: DecimalString;
  total_projected_growth: DecimalString;
  as_of_date: ISODateString;
  horizon_months: number;
}

export interface ProjectionRequest {
  initial_wealth: InitialWealthSelector;
  assumptions: ProjectionAssumptions;
}

export interface TargetAchievementResult {
  status: TargetAchievementStatus;
  target_amount: DecimalString;
  initial_wealth_fact: InitialWealthFact;
  assumptions: ProjectionAssumptions;
  achievement_period: number | null;
  achievement_date: ISODateString | null;
  months_required: number | null;
  achieved_wealth: DecimalString | null;
  projection_result: ForwardProjectionResponse | null;
}

export interface TargetAchievementRequest extends ProjectionRequest {
  target_amount: DecimalString;
  target_value_basis: TargetValueBasis;
}

export interface TargetAchievementResponse extends TargetAchievementResult {
  target_value_basis: TargetValueBasis;
}

export interface RequiredContributionRequest extends ProjectionRequest {
  target_amount: DecimalString;
  target_value_basis: TargetValueBasis;
}

export interface RequiredContributionResponse {
  status: RequiredContributionStatus;
  target_amount: DecimalString;
  target_value_basis: TargetValueBasis;
  initial_wealth_fact: InitialWealthFact;
  assumptions_template: ProjectionAssumptions;
  required_monthly_contribution: DecimalString;
  solved_assumptions: ProjectionAssumptions;
  target_achievement_result: TargetAchievementResult;
}

export interface GoalPlanningFact {
  goal_id: string;
  name: string;
  description: string | null;
  goal_type: GoalType;
  status: GoalStatus;
  target_amount: DecimalString;
  target_date: ISODateString | null;
  current_amount: DecimalString | null;
  goal_planned_monthly_contribution: DecimalString | null;
  priority: number | null;
  linked_account_id: string | null;
  created_at: ISODatetimeString;
  updated_at: ISODatetimeString;
}

export interface PlanningGoalContext {
  goal_id: string;
  name: string;
  goal_type: GoalType;
  status: GoalStatus;
  target_amount: DecimalString;
  current_amount: DecimalString | null;
  planned_monthly_contribution: DecimalString | null;
  planned_contribution_basis?: {
    currency: "BRL";
    periodicity: "MONTHLY";
    source: "GOAL_PLANNED_CONTRIBUTION";
  };
  target_date: ISODateString | null;
}

export interface GoalPlanningRequest {
  initial_wealth: GoalPlanningInitialWealthSelector;
  assumptions: ProjectionAssumptions;
  target_value_basis: TargetValueBasis | null;
}

export interface GoalPlanningResponse {
  status: GoalPlanningStatus;
  goal_fact: GoalPlanningFact;
  initial_wealth_fact: InitialWealthFact | null;
  assumptions: ProjectionAssumptions;
  target_value_basis: TargetValueBasis | null;
  target_achievement_result: TargetAchievementResult | null;
}

export interface ScenarioDefinitionRequest {
  scenario_id: string;
  initial_wealth: InitialWealthSelector;
  assumptions: ProjectionAssumptions;
  label: string | null;
  archetype: ScenarioArchetype | null;
}

export interface ScenarioComparisonRequest {
  scenarios: ScenarioDefinitionRequest[];
  reference_scenario_id: string;
  target_amount: DecimalString | null;
  target_value_basis: TargetValueBasis | null;
}

export interface ScenarioComparisonEntry {
  scenario_id: string;
  label: string | null;
  archetype: ScenarioArchetype | null;
  initial_wealth_fact: InitialWealthFact;
  assumptions: ProjectionAssumptions;
  projection_result: ForwardProjectionResponse;
  target_achievement_result: TargetAchievementResult | null;
  final_wealth_delta: DecimalString;
  total_contributions_delta: DecimalString;
  total_projected_growth_delta: DecimalString;
  months_saved_or_lost: number | null;
}

export interface ScenarioComparisonResponse {
  reference_scenario_id: string;
  entries: ScenarioComparisonEntry[];
  as_of_date: ISODateString;
  horizon_months: number;
  output_mode: OutputMode;
  contribution_timing: ContributionTiming;
  target_amount: DecimalString | null;
  target_value_basis: TargetValueBasis | null;
}

export type GoalBudgetScenarioId = "A" | "B";
export type GoalBudgetImpediment =
  | "TARGET_MISSING"
  | "TARGET_NONPOSITIVE"
  | "CURRENT_AMOUNT_MISSING"
  | "CURRENT_AMOUNT_NEGATIVE";

export interface GoalBudgetAssumptions {
  as_of_date: ISODateString;
  expected_return_rate: DecimalString;
  return_type: "NOMINAL";
  output_mode: "NOMINAL";
  horizon_months: number;
  rate_basis: RateBasis;
  contribution_timing: ContributionTiming;
}

export interface GoalBudgetAllocation {
  goal_id: string;
  scenario_monthly_contribution: DecimalString;
}

export interface GoalBudgetScenario {
  scenario_id: GoalBudgetScenarioId;
  allocations: GoalBudgetAllocation[];
}

export interface GoalBudgetPreviewRequest {
  goal_ids: string[];
  monthly_budget: DecimalString;
  assumptions: GoalBudgetAssumptions;
  target_value_basis: "NOMINAL";
  scenarios: [GoalBudgetScenario, GoalBudgetScenario];
}

export interface GoalBudgetScenarioSummary extends GoalBudgetScenario {
  allocated_total: DecimalString;
  unallocated_amount: DecimalString;
  exceeded_amount: DecimalString;
}

export interface GoalBudgetItem {
  goal_id: string;
  name: string;
  target_amount: DecimalString | null;
  current_amount: DecimalString | null;
  source_type: "USER_GOVERNED_GOAL";
  goal_updated_at: ISODatetimeString | null;
  initial_wealth_fact: InitialWealthFact | null;
  availability: "AVAILABLE" | "UNAVAILABLE";
  impediment_code: GoalBudgetImpediment | null;
  comparison: ScenarioComparisonResponse | null;
}

export interface GoalBudgetPreviewResponse {
  monthly_budget: DecimalString;
  assumptions: GoalBudgetAssumptions & { inflation_rate: null };
  target_value_basis: "NOMINAL";
  reference_scenario_id: "A";
  scenarios: [GoalBudgetScenarioSummary, GoalBudgetScenarioSummary];
  results: GoalBudgetItem[];
}

function postPlanning<T>(path: string, payload: unknown): Promise<T | null> {
  return fetchFromAPI<T>(path, { method: "POST", body: JSON.stringify(payload) });
}

export function projectPlanning(request: ProjectionRequest, signal?: AbortSignal) {
  if (signal) return requestFromAPI<ForwardProjectionResponse>("/planning/projection", { method: "POST", body: JSON.stringify(request), signal });
  return postPlanning<ForwardProjectionResponse>("/planning/projection", request);
}

export interface PlanningExplanationReference {
  reference: string;
  issued_at: string;
  expires_at: string;
}

export interface PlanningExplanationResponse {
  status: "APPROVED";
  demonstration: true;
  provider_id: "planning.fake";
  model_id: string;
  validation: { structure: "VALID"; factual: "VALIDATED" };
  content: PlanningExplanationContent;
  presentation?: PlanningExplanationContent | null;
}

export interface PlanningExplanationContent {
    summary: string;
    financial_meaning: string;
    important_assumptions: string[];
    limitations: string[];
    source_reference_ids: string[];
    scenario: {
      as_of_date: string;
      period_end: string;
      horizon_months: number;
      currency: "BRL";
      scenario_id?: string;
      nature?: string;
      completeness?: string;
      values: { initial_wealth: string; final_wealth: string; total_contributions: string; total_projected_growth: string };
      assumptions: { scenario_monthly_contribution: string; expected_return_rate: string; inflation_rate: string | null; output_mode: OutputMode };
    };
}

export function explainPlanningProjection(reference: string, signal?: AbortSignal) {
  return requestFromAPI<PlanningExplanationResponse>("/planning/projection/explanation", {
    method: "POST", body: JSON.stringify({ reference, explanation_requested: true }), signal,
  });
}

export function solveTargetAchievement(request: TargetAchievementRequest) {
  return postPlanning<TargetAchievementResponse>("/planning/target-achievement", request);
}

export function solveRequiredContribution(request: RequiredContributionRequest, signal?: AbortSignal) {
  if (signal) return requestFromAPI<RequiredContributionResponse>("/planning/required-contribution", { method: "POST", body: JSON.stringify(request), signal });
  return postPlanning<RequiredContributionResponse>("/planning/required-contribution", request);
}

export function projectGoal(goalId: string, request: GoalPlanningRequest) {
  return postPlanning<GoalPlanningResponse>(`/planning/goals/${goalId}/projection`, request);
}

export function getPlanningGoalContext(goalId: string) {
  return requestFromAPI<PlanningGoalContext>(
    `/planning/goals/${encodeURIComponent(goalId)}/context`,
  );
}

export function comparePlanningScenarios(request: ScenarioComparisonRequest, signal?: AbortSignal) {
  if (signal) return requestFromAPI<ScenarioComparisonResponse>("/planning/scenarios/compare", { method: "POST", body: JSON.stringify(request), signal });
  return postPlanning<ScenarioComparisonResponse>("/planning/scenarios/compare", request);
}

export function previewGoalBudget(request: GoalBudgetPreviewRequest, signal?: AbortSignal) {
  return requestFromAPI<GoalBudgetPreviewResponse>("/planning/goals/budget-preview", {
    method: "POST",
    body: JSON.stringify(request),
    signal,
  });
}

export type GoalProgressState =
  | "UNAVAILABLE"
  | "NEGATIVE_CURRENT"
  | "NOT_STARTED"
  | "IN_PROGRESS"
  | "ACHIEVED"
  | "EXCEEDED";

export type GoalDataFlag =
  | "TARGET_MISSING"
  | "TARGET_NONPOSITIVE"
  | "CURRENT_MISSING"
  | "CURRENT_NEGATIVE"
  | "MONTHLY_CONTRIBUTION_MISSING"
  | "MONTHLY_CONTRIBUTION_ZERO";

export interface GoalMonitoringSummary {
  total_goals: number;
  not_started: number;
  in_progress: number;
  achieved: number;
  exceeded: number;
  negative_current: number;
  unavailable: number;
}

export interface GoalMonitoringItem {
  goal_id: string;
  name: string;
  goal_type: string;
  status: string;
  target_amount: DecimalString | null;
  current_amount: DecimalString | null;
  planned_monthly_contribution: DecimalString | null;
  target_date: string | null;
  gap_amount: DecimalString | null;
  completion_percent: DecimalString | null;
  progress_state: GoalProgressState;
  data_flags: GoalDataFlag[];
}

export interface GoalMonitoringOverviewResponse {
  summary: GoalMonitoringSummary;
  goals: GoalMonitoringItem[];
}

export interface GoalBatchContributionAssumptions {
  as_of_date: string;
  expected_return_rate: DecimalString;
  return_type: ReturnType;
  output_mode: OutputMode;
  inflation_rate?: DecimalString | null;
  horizon_months: number;
  rate_basis: "EFFECTIVE_ANNUAL";
  contribution_timing: "END_OF_MONTH";
}

export interface GoalBatchContributionPreviewRequest {
  goal_ids: string[];
  assumptions: GoalBatchContributionAssumptions;
  target_value_basis: TargetValueBasis;
}

export interface GoalBatchContributionItem {
  goal_id: string;
  name: string;
  target_amount: DecimalString | null;
  current_amount: DecimalString | null;
  target_value_basis: TargetValueBasis;
  availability: "CALCULATED" | "UNAVAILABLE";
  impediment_code: string | null;
  calculation_status: RequiredContributionStatus | null;
  required_monthly_contribution: DecimalString | null;
}

export interface GoalBatchContributionPreviewResponse {
  results: GoalBatchContributionItem[];
}

export function getGoalMonitoringOverview(signal?: AbortSignal) {
  return requestFromAPI<GoalMonitoringOverviewResponse>("/planning/goals/overview", { signal });
}

export function previewGoalBatchContribution(
  request: GoalBatchContributionPreviewRequest,
  signal?: AbortSignal,
) {
  return requestFromAPI<GoalBatchContributionPreviewResponse>(
    "/planning/goals/batch-contribution-preview",
    {
      method: "POST",
      body: JSON.stringify(request),
      signal,
    },
  );
}

export function getLatestGeminiLab(signal?: AbortSignal) {
  return requestFromAPI<GeminiLabResult>("/planning/ai-lab/gemini-explanation/latest", { signal });
}


export interface GoalBudgetContext {
  reference_type: "HEALTH_SAVINGS_AMOUNT";
  value: string | null;
  currency: "BRL";
  reference_period: string;
  as_of_date: string;
  source_as_of_date: string;
  source: "FINANCIAL_HEALTH";
  semantic_type: "DERIVED";
  scope: "CONSOLIDATED_HEALTH";
  availability: string;
  freshness: string | null;
  eligible: boolean;
  ineligibility_reason: string | null;
}
