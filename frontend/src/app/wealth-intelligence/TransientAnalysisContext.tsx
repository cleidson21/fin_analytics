"use client";

import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { usePathname } from "next/navigation";

import { useAuth } from "@/contexts/AuthContext";

import {
  isSelectableAnalysis,
  type TransientAnalysisCandidate,
  type TransientAnalysisSelection,
} from "./transientAnalysis";

import type { PlanningFireProposal } from "./planningFireTransfer";

type OwnedSelection = {
  ownerUserId: string;
  ownerToken: string;
  selection: TransientAnalysisSelection;
};

type TransientAnalysisContextValue = {
  fireSessionExpired: boolean;
  fireProposal: PlanningFireProposal | null;
  proposeFire: (proposal: PlanningFireProposal) => boolean;
  clearFireProposal: () => void;
  selection: TransientAnalysisSelection | null;
  selectAnalysis: (candidate: TransientAnalysisCandidate) => boolean;
  clearSelection: () => void;
};

const TransientAnalysisContext = createContext<TransientAnalysisContextValue | null>(null);

function sessionExpiry(token: string | null): number | null {
  try {
    const payload = JSON.parse(atob(token!.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof payload.exp === "number" && Number.isFinite(payload.exp) ? payload.exp * 1000 : null;
  } catch { return null; }
}

export function TransientAnalysisProvider({ children }: { children: ReactNode }) {
  const { user, token, isLoading } = useAuth();
  const [ownedSelection, setOwnedSelection] = useState<OwnedSelection | null>(null);
  const [pendingFire, setPendingFire] = useState<{ userId: string; token: string; proposal: PlanningFireProposal } | null>(null);
  const [expiredToken, setExpiredToken] = useState<string | null>(null);
  const userId = user?.id ?? null;
  const expiresAt = sessionExpiry(token);
  const fireSessionExpired = token !== null && expiredToken === token;
  const fireProposal = !isLoading && !fireSessionExpired && pendingFire?.userId === userId && pendingFire?.token === token ? pendingFire.proposal : null;
  const clearFireProposal = useCallback(() => setPendingFire(null), []);
  const pathname = usePathname();
  const previousPath = useRef(pathname);
  useEffect(() => {
    if (previousPath.current === "/wealth-intelligence/fire" && pathname !== previousPath.current) clearFireProposal();
    previousPath.current = pathname;
  }, [pathname, clearFireProposal]);
  useEffect(() => {
    if (!token || expiresAt === null) return;
    const timer = setTimeout(() => {
      clearFireProposal();
      setExpiredToken(token);
    }, Math.max(0, expiresAt - Date.now()));
    return () => clearTimeout(timer);
  }, [token, expiresAt, clearFireProposal]);
  const proposeFire = useCallback((proposal: PlanningFireProposal) => {
    if (isLoading || !userId || !token || (expiresAt !== null && expiresAt <= Date.now())) return false;
    setPendingFire({ userId, token, proposal: { ...proposal } });
    return true;
  }, [isLoading, userId, token, expiresAt]);
  useEffect(() => {
    if (pendingFire && (isLoading || pendingFire.userId !== userId || pendingFire.token !== token)) setPendingFire(null);
  }, [isLoading, pendingFire, userId, token]);

  const selection =
    ownedSelection !== null &&
    userId !== null &&
    token !== null &&
    ownedSelection.ownerUserId === userId &&
    ownedSelection.ownerToken === token
      ? ownedSelection.selection
      : null;

  useEffect(() => {
    if (ownedSelection === null) return;
    if (
      userId === null ||
      token === null ||
      ownedSelection.ownerUserId !== userId ||
      ownedSelection.ownerToken !== token
    ) {
      setOwnedSelection(null);
    }
  }, [ownedSelection, token, userId]);

  const selectAnalysis = useCallback(
    (candidate: TransientAnalysisCandidate) => {
      if (isLoading || userId === null || token === null || !isSelectableAnalysis(candidate)) {
        return false;
      }
      setOwnedSelection({
        ownerUserId: userId,
        ownerToken: token,
        selection: {
          ...candidate,
          selectedAt: new Date().toISOString(),
          validation: "VALIDATED_API_RESPONSE",
        } as TransientAnalysisSelection,
      });
      return true;
    },
    [isLoading, token, userId],
  );

  const clearSelection = useCallback(() => setOwnedSelection(null), []);
  const value = useMemo(
    () => ({ selection, selectAnalysis, clearSelection, fireProposal, proposeFire, clearFireProposal, fireSessionExpired }),
    [clearSelection, selectAnalysis, selection, fireProposal, proposeFire, clearFireProposal, fireSessionExpired],
  );

  return (
    <TransientAnalysisContext.Provider value={value}>
      {children}
    </TransientAnalysisContext.Provider>
  );
}

export function useTransientAnalysis() {
  const context = useContext(TransientAnalysisContext);
  if (context === null) {
    throw new Error("useTransientAnalysis must be used within TransientAnalysisProvider");
  }
  return context;
}
