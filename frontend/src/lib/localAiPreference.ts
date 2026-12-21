"use client";

import { useCallback, useEffect, useState } from "react";

export type HomologatedLocalModelId = "qwen3.5:4b-q4_K_M" | "qwen3.5:9b-q4_K_M";

export type LocalModelOption = {
  id: HomologatedLocalModelId;
  label: string;
  shortLabel: string;
  recommended: boolean;
  homologationStatus: "APPROVED" | "EXPERIMENTAL_VRAM_CONSTRAINED";
  vramProfile: string;
  summary: string;
  warning?: string;
};

export const DEFAULT_LOCAL_MODEL_ID: HomologatedLocalModelId = "qwen3.5:4b-q4_K_M";

export const HOMOLOGATED_LOCAL_MODELS: readonly LocalModelOption[] = [
  {
    id: "qwen3.5:4b-q4_K_M",
    label: "Qwen 3.5 4B (Q4_K_M) · Recomendado",
    shortLabel: "Qwen 3.5 4B",
    recommended: true,
    homologationStatus: "APPROVED",
    vramProfile: "100% GPU · 3,2 GiB VRAM · 8K contexto",
    summary:
      "Padrão homologado para execução local (6/6 tarefas aprovadas, 5,5–12,2s, sem offload em GPU de 8 GB).",
  },
  {
    id: "qwen3.5:9b-q4_K_M",
    label: "Qwen 3.5 9B (Q4_K_M) · Experimental",
    shortLabel: "Qwen 3.5 9B (experimental)",
    recommended: false,
    homologationStatus: "EXPERIMENTAL_VRAM_CONSTRAINED",
    vramProfile: "88% GPU / 12% CPU · ~6,1 GiB · offload parcial",
    summary:
      "Alternativa de maior porte para GPUs com 12 GB+ de VRAM. Em 8 GB ocorre offload parcial para CPU.",
    warning:
      "Em GPUs de 8 GB VRAM, o modelo 9B satura a memória em 8K de contexto e excedeu o prazo em explicações de Planejamento.",
  },
] as const;

const STORAGE_KEY = "finanalytics_local_ai_model_preference";
const SYNC_EVENT = "finanalytics:local-ai-model-change";
const SERVER_AUTH_EVENT = "finanalytics:server-ai-auth-change";

// Ephemeral in-memory session cache (never persisted to localStorage).
// Holds ONLY the non-sensitive boolean reported by /operations/status in the current tab.
let cachedServerInferenceAuthorized: boolean | null = null;

export function publishServerAiAuthorization(authorized: boolean): void {
  cachedServerInferenceAuthorized = authorized;
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(SERVER_AUTH_EVENT, { detail: authorized }));
  }
}

/** Clear cached server authorization on logout, expiration, revocation, or session change. */
export function resetServerAiAuthorization(): void {
  cachedServerInferenceAuthorized = null;
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(SERVER_AUTH_EVENT, { detail: null }));
  }
}

export function useCachedServerAiAuthorization(): boolean | null {
  const [authorized, setAuthorized] = useState<boolean | null>(cachedServerInferenceAuthorized);

  useEffect(() => {
    setAuthorized(cachedServerInferenceAuthorized);
    function handleAuthSync(event: Event) {
      const detail = (event as CustomEvent<unknown>).detail;
      if (typeof detail === "boolean" || detail === null) {
        setAuthorized(detail);
      }
    }
    window.addEventListener(SERVER_AUTH_EVENT, handleAuthSync);
    return () => window.removeEventListener(SERVER_AUTH_EVENT, handleAuthSync);
  }, []);

  return authorized;
}

function isHomologatedLocalModelId(value: unknown): value is HomologatedLocalModelId {
  return value === "qwen3.5:4b-q4_K_M" || value === "qwen3.5:9b-q4_K_M";
}

export function getLocalModelMeta(modelId: HomologatedLocalModelId): LocalModelOption {
  return (
    HOMOLOGATED_LOCAL_MODELS.find((item) => item.id === modelId) ?? HOMOLOGATED_LOCAL_MODELS[0]
  );
}

/**
 * SSR-deterministic preference hook storing ONLY the non-sensitive local model enum ID.
 * Never persists credentials, tokens, or financial data, and never bypasses server AI gates.
 */
export function useLocalModelPreference() {
  const [modelId, setModelIdState] = useState<HomologatedLocalModelId>(DEFAULT_LOCAL_MODEL_ID);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (isHomologatedLocalModelId(saved)) {
        setModelIdState(saved);
      }
    } catch {
      // Ignore storage errors in restricted environments
    }

    function handleSync(event: Event) {
      const detail = (event as CustomEvent<unknown>).detail;
      if (isHomologatedLocalModelId(detail)) {
        setModelIdState(detail);
      }
    }

    window.addEventListener(SYNC_EVENT, handleSync);
    return () => window.removeEventListener(SYNC_EVENT, handleSync);
  }, []);

  const setModelId = useCallback((next: HomologatedLocalModelId) => {
    if (!isHomologatedLocalModelId(next)) return;
    setModelIdState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
      window.dispatchEvent(new CustomEvent(SYNC_EVENT, { detail: next }));
    } catch {
      // Ignore storage errors
    }
  }, []);

  return {
    modelId,
    setModelId,
    modelMeta: getLocalModelMeta(modelId),
    options: HOMOLOGATED_LOCAL_MODELS,
  };
}
