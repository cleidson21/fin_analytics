"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";

export interface PortfolioAggregateObservation {
  value_brl: string;
  reference_month: string;
  source: string;
  run_id: string;
  scope: string;
  temporal_granularity: string;
}

export interface PortfolioPositionsEvidence {
  snapshot_count: number;
  value_present_count: number;
  declared_reference_date: string | null;
  coverage: string;
}

export interface PortfolioReadinessData {
  state: "BLOCKED" | "EVIDENCE_REQUIRED" | string;
  aggregate_observation: PortfolioAggregateObservation | null;
  positions: PortfolioPositionsEvidence | null;
  certified_position_total_brl: string | null;
  certified_composition_available: boolean;
  reasons: string[];
}

interface PortfolioReadinessContextValue {
  data: PortfolioReadinessData | null;
  loading: boolean;
  error: boolean;
  refresh: () => void;
}

const PortfolioReadinessContext = createContext<PortfolioReadinessContextValue | null>(null);

export function PortfolioReadinessProvider({ children }: { children: ReactNode }) {
  const { user, token } = useAuth();
  const [data, setData] = useState<PortfolioReadinessData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);
  const [nonce, setNonce] = useState(0);

  const sessionKey = `${user?.id ?? "anon"}:${token ?? ""}`;

  useEffect(() => {
    if (!user || !token) {
      setData(null);
      setLoading(false);
      setError(false);
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setError(false);

    requestFromAPI<PortfolioReadinessData>("/investments/portfolio-readiness", {
      signal: controller.signal,
    })
      .then((payload) => {
        if (!controller.signal.aborted) {
          setData(payload);
          setError(false);
        }
      })
      .catch((caught: unknown) => {
        if (
          controller.signal.aborted ||
          (caught instanceof DOMException && caught.name === "AbortError")
        ) {
          return;
        }
        setData(null);
        setError(true);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [sessionKey, nonce, user, token]);

  const refresh = useCallback(() => {
    setNonce((n) => n + 1);
  }, []);

  const value = useMemo(
    () => ({ data, loading, error, refresh }),
    [data, loading, error, refresh],
  );

  return (
    <PortfolioReadinessContext.Provider value={value}>
      {children}
    </PortfolioReadinessContext.Provider>
  );
}

/**
 * Reads shared portfolio readiness from PortfolioReadinessProvider (one request per session
 * across /wealth, /wealth/patrimonio and /wealth/allocation). Falls back cleanly if mounted
 * outside the provider (e.g., isolated unit tests).
 */
export function usePortfolioReadiness(): PortfolioReadinessContextValue {
  const ctx = useContext(PortfolioReadinessContext);
  if (ctx) return ctx;
  return {
    data: null,
    loading: false,
    error: false,
    refresh: () => undefined,
  };
}
