import type { Goal } from "@/app/goals/types";

export type GoalFireCandidate = Pick<Goal, "id" | "user_id" | "name" | "goal_type" | "status">;

export type GoalFireContext = {
  goal_id: string;
  name: string;
  goal_type: "RETIREMENT" | "FINANCIAL_INDEPENDENCE";
  status: "ACTIVE";
};

export function goalFireContextFor(goal: GoalFireCandidate, userId: string): GoalFireContext | null {
  if (goal.user_id !== userId || goal.status !== "ACTIVE"
    || (goal.goal_type !== "RETIREMENT" && goal.goal_type !== "FINANCIAL_INDEPENDENCE")) return null;
  return { goal_id: goal.id, name: goal.name, goal_type: goal.goal_type, status: goal.status };
}

export async function isCurrentGoalFireContext(
  context: GoalFireContext,
  userId: string,
  signal: AbortSignal,
): Promise<boolean> {
  const { requestFromAPI } = await import("@/lib/api");
  signal.throwIfAborted();
  const goal = await requestFromAPI<GoalFireCandidate>(`/goals/${encodeURIComponent(context.goal_id)}`, { signal });
  const fresh = goal && goalFireContextFor(goal, userId);
  return Boolean(fresh && fresh.goal_id === context.goal_id && fresh.name === context.name
    && fresh.goal_type === context.goal_type && fresh.status === context.status);
}
