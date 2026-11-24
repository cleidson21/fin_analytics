"use client";

import { useEffect, useRef, useState } from "react";
import { GOAL_TYPE_LABELS } from "@/app/goals/types";
import { isCurrentGoalFireContext, type GoalFireContext } from "../../goalFireContext";

type Review = { goal: GoalFireContext; status: "ready" | "confirmed" }
  | { goal: null; status: "unavailable" };

export function useGoalFireReview(
  goal: GoalFireContext | null,
  userId: string,
  clear: (goal: GoalFireContext) => void,
) {
  const [review, setReview] = useState<Review | null>(null);
  const [checking, setChecking] = useState<GoalFireContext | null>(null);
  const read = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!goal) return;
    const controller = new AbortController();
    read.current = controller;
    const resolve = (current: boolean) => {
      if (controller.signal.aborted) return;
      read.current = null;
      setReview(current ? { goal, status: "ready" } : { goal: null, status: "unavailable" });
      if (!current) clear(goal);
    };
    void isCurrentGoalFireContext(goal, userId, controller.signal).then(resolve, () => resolve(false));
    return () => {
      read.current?.abort();
      read.current = null;
    };
  }, [goal, userId, clear]);

  const status = goal
    ? review?.goal === goal ? review.status : "loading"
    : review?.status === "unavailable" ? review.status : null;
  const checkingAtSubmit = Boolean(goal && checking === goal);

  function discard() {
    if (!goal) return;
    read.current?.abort();
    read.current = null;
    setReview(null);
    setChecking(null);
    clear(goal);
  }

  async function revalidate() {
    if (!goal) return true;
    if (status !== "confirmed" || read.current) return false;
    const controller = new AbortController();
    read.current = controller;
    setChecking(goal);
    let current: boolean;
    try {
      current = await isCurrentGoalFireContext(goal, userId, controller.signal);
    } catch {
      current = false;
    }
    if (controller.signal.aborted) return false;
    read.current = null;
    setChecking(null);
    if (!current) {
      setReview({ goal: null, status: "unavailable" });
      clear(goal);
    }
    return current;
  }

  return {
    goal, status, checkingAtSubmit, discard, revalidate,
    canSubmit: !goal || (status === "confirmed" && !checkingAtSubmit),
    confirm: () => {
      if (goal && status === "ready") setReview({ goal, status: "confirmed" });
    },
  };
}

export function GoalFireContextPanel({ review }: { review: ReturnType<typeof useGoalFireReview> }) {
  const { goal, status, checkingAtSubmit, confirm, discard } = review;
  if (status === "unavailable") {
    return <p role="status" className="mb-4 rounded-xl border border-border bg-muted/25 p-4 text-sm text-muted-foreground">
      O contexto da meta está indisponível. Você pode continuar a análise pelo FIRE.
    </p>;
  }
  if (!goal || !status) return null;

  return (
    <section aria-labelledby="goal-fire-heading" className="mb-4 space-y-3 rounded-2xl border border-border bg-muted/25 p-4">
      <h2 id="goal-fire-heading" className="font-semibold">Meta de origem</h2>
      {status === "loading" ? (
        <p role="status" className="text-sm text-muted-foreground">Verificando a meta em Goals…</p>
      ) : (
        <>
          <p className="break-words text-sm font-medium">{goal.name}</p>
          <p className="text-sm text-muted-foreground">Goals · {GOAL_TYPE_LABELS[goal.goal_type]}</p>
          <p className="text-sm text-muted-foreground">As premissas financeiras desta análise são independentes dos valores cadastrados na meta.</p>
          {status === "confirmed" && (
            <p role="status" className="text-xs font-medium text-muted-foreground">
              {checkingAtSubmit ? "Verificando o contexto da meta…" : "Contexto confirmado"}
            </p>
          )}
        </>
      )}
      <div className="flex flex-wrap gap-2">
        {status === "ready" && <button type="button" onClick={confirm}
          className="min-h-11 rounded-xl border border-violet-300/30 px-3 text-sm font-semibold text-violet-700 focus-visible:outline-violet-300 dark:text-violet-300">
          Confirmar contexto
        </button>}
        <button type="button" onClick={discard}
          className="min-h-11 rounded-xl border border-border px-3 text-sm focus-visible:outline-violet-300">
          Descartar contexto
        </button>
      </div>
    </section>
  );
}
