"use client";

import { useEffect, useState } from "react";
import { APIRequestError } from "@/lib/api";
import { fetchOwnedAssets, type OwnedAssetsListResponse } from "@/lib/ownedAssets";

export interface UseOwnedAssetsResult {
  data: OwnedAssetsListResponse | null;
  isLoading: boolean;
  errorStatus: number | null;
  errorCode: string | null;
}

export function useOwnedAssets(asOf?: string): UseOwnedAssetsResult {
  const [data, setData] = useState<OwnedAssetsListResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setIsLoading(true);
    setErrorStatus(null);
    setErrorCode(null);

    fetchOwnedAssets({ asOf, signal: controller.signal })
      .then((payload) => {
        if (!controller.signal.aborted) {
          setData(payload);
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
        if (caught instanceof APIRequestError) {
          setErrorStatus(caught.status);
          setErrorCode(caught.code ?? null);
        } else {
          setErrorStatus(500);
          setErrorCode(null);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      });

    return () => controller.abort();
  }, [asOf]);

  return { data, isLoading, errorStatus, errorCode };
}
