import type { PlanningInputState } from "./planningForm";
import { seedProjectionInput, type AcceptedProjection } from "./projectionTransfer";
import { createScenarioComparisonSharedContext, type ScenarioComparisonSharedContext } from "./scenarioComparisonForm";

export type ProjectionComparisonSeed = { input: PlanningInputState; sharedContext: ScenarioComparisonSharedContext };

export function seedProjectionComparison(accepted: AcceptedProjection): ProjectionComparisonSeed | null {
  const input = seedProjectionInput(accepted);
  if (!input) return null;
  return {
    input: { ...input, asOfDate: "", horizonMonths: undefined, outputMode: "NOMINAL" },
    sharedContext: {
      ...createScenarioComparisonSharedContext(),
      asOfDate: input.asOfDate,
      horizonMonths: input.horizonMonths,
      outputMode: input.outputMode,
    },
  };
}
