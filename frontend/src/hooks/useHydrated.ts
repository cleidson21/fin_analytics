"use client";

import { useSyncExternalStore } from "react";

const emptySubscribe = () => () => {};

/**
 * Returns false during SSR and during the component's own hydration pass
 * (even when hydrated selectively inside a nested <Suspense> boundary after
 * ancestor providers have already run client effects), then true immediately
 * after hydration completes.
 */
export function useHydrated(): boolean {
  return useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false,
  );
}
