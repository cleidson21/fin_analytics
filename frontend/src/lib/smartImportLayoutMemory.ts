/**
 * Governed local layout memory for Smart Import 01 (P2).
 *
 * Security & Privacy invariants:
 * - Persists ONLY structural CSV layout configuration (delimiter, decimal/thousands separator,
 *   date format, encoding, column names, and header structural fingerprint).
 * - NEVER stores file contents, statements, balances, amounts, descriptions, FITIDs,
 *   account numbers, institution credentials, CPF, or authentication tokens.
 * - Reusing a saved layout NEVER grants ownership proof, canonical account linking,
 *   or confirmation authorization.
 */
import type { SmartCsvMapping } from "./smartImportDetector";

const STORAGE_PREFIX = "finanalytics.smart_import.layouts.v2";
const MAX_SAVED_LAYOUTS = 20;

function storageKey(ownerId: string): string | null {
  // Never expose another session's layouts when the owner is not yet known.
  return /^[0-9a-f]{8}-[0-9a-f-]{27,}$/i.test(ownerId)
    ? `${STORAGE_PREFIX}.${ownerId.toLowerCase()}`
    : null;
}

export interface SavedCsvLayoutRecord {
  headerFingerprint: string;
  label: string;
  layoutId: string;
  delimiter: string;
  decimalSeparator: string;
  thousandsSeparator: string;
  dateFormat: string;
  encoding: "utf-8" | "cp1252" | "latin-1";
  mapping: SmartCsvMapping;
  savedAt: string;
}

function isRecordValid(item: unknown): item is SavedCsvLayoutRecord {
  if (!item || typeof item !== "object") return false;
  const r = item as Record<string, unknown>;
  return (
    typeof r.headerFingerprint === "string" &&
    r.headerFingerprint.startsWith("hdr_") &&
    typeof r.label === "string" &&
    typeof r.layoutId === "string" &&
    typeof r.delimiter === "string" &&
    typeof r.decimalSeparator === "string" &&
    typeof r.thousandsSeparator === "string" &&
    typeof r.dateFormat === "string" &&
    (r.encoding === "utf-8" || r.encoding === "cp1252" || r.encoding === "latin-1") &&
    typeof r.mapping === "object" &&
    r.mapping !== null &&
    typeof r.savedAt === "string"
  );
}

export function loadSavedCsvLayouts(ownerId: string): SavedCsvLayoutRecord[] {
  const key = storageKey(ownerId);
  if (typeof window === "undefined" || !key) return [];
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(isRecordValid).slice(0, MAX_SAVED_LAYOUTS);
  } catch {
    return [];
  }
}

export function findSavedCsvLayout(ownerId: string, headerFingerprint: string): SavedCsvLayoutRecord | null {
  if (!headerFingerprint) return null;
  return loadSavedCsvLayouts(ownerId).find((l) => l.headerFingerprint === headerFingerprint) ?? null;
}

export function saveApprovedCsvLayout(ownerId: string, record: Omit<SavedCsvLayoutRecord, "savedAt">): SavedCsvLayoutRecord {
  const full: SavedCsvLayoutRecord = {
    headerFingerprint: record.headerFingerprint,
    label: record.label.trim().slice(0, 80) || "Layout CSV aprovado",
    layoutId: record.layoutId,
    delimiter: record.delimiter,
    decimalSeparator: record.decimalSeparator,
    thousandsSeparator: record.thousandsSeparator,
    dateFormat: record.dateFormat,
    encoding: record.encoding,
    mapping: {
      dateColumn: record.mapping.dateColumn.trim().slice(0, 64),
      amountColumn: record.mapping.amountColumn.trim().slice(0, 64),
      descriptionColumn: record.mapping.descriptionColumn.trim().slice(0, 64),
      fitidColumn: record.mapping.fitidColumn.trim().slice(0, 64),
      typeColumn: record.mapping.typeColumn.trim().slice(0, 64),
      currencyColumn: record.mapping.currencyColumn.trim().slice(0, 64),
    },
    savedAt: new Date().toISOString(),
  };

  const key = storageKey(ownerId);
  if (typeof window === "undefined" || !key) return full;
  try {
    const existing = loadSavedCsvLayouts(ownerId).filter(
      (item) => item.headerFingerprint !== full.headerFingerprint,
    );
    const next = [full, ...existing].slice(0, MAX_SAVED_LAYOUTS);
    window.localStorage.setItem(key, JSON.stringify(next));
  } catch {
    // Ignore storage quota/private-mode errors gracefully
  }
  return full;
}

export function deleteSavedCsvLayout(ownerId: string, headerFingerprint: string): void {
  const key = storageKey(ownerId);
  if (typeof window === "undefined" || !key) return;
  try {
    const next = loadSavedCsvLayouts(ownerId).filter(
      (item) => item.headerFingerprint !== headerFingerprint,
    );
    window.localStorage.setItem(key, JSON.stringify(next));
  } catch {
    // Ignore storage errors gracefully
  }
}
