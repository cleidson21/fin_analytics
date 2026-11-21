import { requestFromAPI } from "./api";
import type { ProjectionRequest } from "./planning";

const resource = "/planning/saved-scenarios";
export interface SavedScenarioSummary {
  id: string;
  name: string;
  revision: number;
  contract_version: number;
  created_at: string;
  updated_at: string;
}

export interface SavedScenarioDetail extends SavedScenarioSummary {
  projection: ProjectionRequest;
  provenance: "ASSUMPTION";
}

export type SaveScenarioPayload = { name: string; projection: ProjectionRequest };
export type SavedScenarioReceipt = { id: string; revision: 1; created_at: string };

export const listSavedScenarios = (signal: AbortSignal) =>
  requestFromAPI<SavedScenarioSummary[]>(resource, { signal });

export const getSavedScenario = (id: string, signal: AbortSignal) =>
  requestFromAPI<SavedScenarioDetail>(`${resource}/${encodeURIComponent(id)}`, { signal });

export const createSavedScenario = (payload: SaveScenarioPayload, key: string, signal: AbortSignal) =>
  requestFromAPI<SavedScenarioReceipt>(resource, {
    method: "POST", body: JSON.stringify(payload), headers: { "Idempotency-Key": key }, signal,
  });

export const updateSavedScenario = (id: string, revision: number, payload: SaveScenarioPayload, signal: AbortSignal) =>
  requestFromAPI<SavedScenarioDetail>(`${resource}/${encodeURIComponent(id)}`, {
    method: "PUT", body: JSON.stringify({ ...payload, expected_revision: revision }), signal,
  });

export const deleteSavedScenario = (id: string, revision: number, signal: AbortSignal) =>
  requestFromAPI<void>(`${resource}/${encodeURIComponent(id)}?expected_revision=${revision}`, {
    method: "DELETE", signal,
  });
