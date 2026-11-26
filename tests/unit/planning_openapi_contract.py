"""Expected Planning OpenAPI operations, shared by the focused API suites."""

# Keep this inventory explicit so unexpected routes and methods still fail the tests.
APPROVED_PLANNING_OPERATIONS = {
    "/api/v1/planning/saved-scenarios": ["get", "post"],
    "/api/v1/planning/saved-scenarios/{scenario_id}": ["delete", "get", "put"],
    "/api/v1/planning/selic-reference": ["get"],
    "/api/v1/planning/ipca-reference": ["get"],
    "/api/v1/planning/portfolio-source-preview": ["get"],
    "/api/v1/planning/goals/budget-context": ["get"],
    "/api/v1/planning/goals/budget-context/session": ["post"],
    "/api/v1/planning/goals/overview": ["get"],
    "/api/v1/planning/goals/batch-contribution-preview": ["post"],
    "/api/v1/planning/goals/budget-preview": ["post"],
    "/api/v1/planning/goals/{goal_id}/context": ["get"],
    "/api/v1/planning/goals/{goal_id}/progress": ["get"],
    "/api/v1/planning/goals/{goal_id}/projection": ["post"],
    "/api/v1/planning/projection": ["post"],
    "/api/v1/planning/projection/explanation": ["post"],
    "/api/v1/planning/ai-lab/comparison": ["get"],
    "/api/v1/planning/ai-lab/status": ["get"],
    "/api/v1/planning/ai-lab/gemini-explanation/latest": ["get"],
    "/api/v1/planning/ai-lab/gemini-explanation": ["get", "post"],
    "/api/v1/planning/required-contribution": ["post"],
    "/api/v1/planning/scenarios/compare": ["post"],
    "/api/v1/planning/target-achievement": ["post"],
}
