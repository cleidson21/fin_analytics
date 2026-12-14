import { useCallback, useEffect, useState } from "react";
import type { ImportRecoveryInfo } from "@/lib/importGovernance";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";

export interface AuditRun {
  id: string;
  file_name: string;
  source_type: string;
  checksum?: string;
  started_at: string;
  finished_at?: string | null;
  reference_date?: string | null;
  account_id?: string | null;
  canonical_account_id?: string | null;
  status: string;
  created_by: string;
  rows_read: number;
  rows_inserted: number | null;
  rows_updated: number | null;
  rows_failed: number | null;
  recovery?: ImportRecoveryInfo;
}

export function useAuditRunDetail(runId: string) {
  const [data, setData] = useState<AuditRun | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isUnauthorized, setIsUnauthorized] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const reload = useCallback(() => {
    setReloadTick((prev) => prev + 1);
  }, []);

  useEffect(() => {
    let mounted = true;
    const fetchRun = async () => {
      setIsLoading(true);
      setIsUnauthorized(false);
      setError(null);
      try {
        const result = await requestLedgerFromAPI<AuditRun>(`/governance/imports/${runId}`);
        if (mounted) {
          setData(result);
          setIsLoading(false);
        }
      } catch (e: unknown) {
        if (mounted) {
          setData(null);
          if (e instanceof Error && e.name === "AuthError") {
            setIsUnauthorized(true);
          } else {
            setError(e instanceof Error ? e.message : "Falha ao carregar importação");
          }
          setIsLoading(false);
        }
      }
    };
    if (runId) {
      void fetchRun();
    }
    return () => {
      mounted = false;
    };
  }, [runId, reloadTick]);

  return { data, isLoading, isUnauthorized, error, reload };
}
