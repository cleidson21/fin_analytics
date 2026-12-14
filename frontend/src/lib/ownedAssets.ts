import { requestFromAPI } from "@/lib/api";

export type OwnedAssetKind =
  | "REPORTED_LISTED_INSTRUMENT"
  | "PRODUCT_WITHOUT_CERTIFIED_TICKER";

export interface OwnedAssetIdentity {
  asset_id: string;
  kind: OwnedAssetKind;
  source_label: string;
  reported_symbol: string | null;
  market: string | null;
  issuer: string | null;
  public_identity_state: string;
  asset_class: string;
  asset_class_source: string | null;
}

export interface OwnedAssetPosition {
  quantity: string;
  average_purchase_price: string | null;
  reported_current_value: string | null;
  value_status: string;
  reference_date: string;
  reference_date_status: string;
  custody: string | null;
  custody_status: string;
  native_currency: string | null;
  presentation_currency: string | null;
  source: string | null;
  run_id: string | null;
}

export interface OwnedAssetItem {
  identity: OwnedAssetIdentity;
  position: OwnedAssetPosition;
}

export interface OwnedAssetsListResponse {
  state: "OBSERVED_NOT_CERTIFIED" | "NO_POSITIONS";
  coverage: string;
  portfolio_readiness: {
    state: string;
    reasons: string[];
  };
  items: OwnedAssetItem[];
}

export interface OwnedAssetDetailResponse extends OwnedAssetItem {
  state: "OBSERVED_NOT_CERTIFIED" | "NO_POSITIONS";
  coverage: string;
  portfolio_readiness: {
    state: string;
    reasons: string[];
  };
}

export function buildOwnedAssetHref(assetId: string): string {
  return `/wealth/assets/${encodeURIComponent(assetId)}`;
}

/**
 * Resolves a stable `asset_id` from a free-text label or symbol ONLY when
 * there is a single unambiguous match in the owned-assets inventory.
 */
export function findUniqueOwnedAssetId(
  items: readonly OwnedAssetItem[],
  labelOrSymbol: string | null | undefined,
): string | null {
  if (!labelOrSymbol) return null;
  const normalized = labelOrSymbol.trim().toUpperCase();
  if (!normalized) return null;

  const matches = items.filter(
    (item) =>
      item.identity.source_label.trim().toUpperCase() === normalized ||
      (item.identity.reported_symbol !== null &&
        item.identity.reported_symbol.trim().toUpperCase() === normalized),
  );
  return matches.length === 1 ? matches[0].identity.asset_id : null;
}

export function translateOwnedAssetKind(kind: string): string {
  if (kind === "REPORTED_LISTED_INSTRUMENT") return "Ativo negociado em bolsa";
  if (kind === "PRODUCT_WITHOUT_CERTIFIED_TICKER") return "Produto sem código de bolsa";
  return kind;
}

export function translatePublicIdentityState(state: string): string {
  if (state === "UNVERIFIED") return "Dados públicos não vinculados";
  if (state === "VERIFIED" || state === "CONFIRMED") return "Dados públicos vinculados";
  return state;
}

export function translatePositionValueStatus(status: string): string {
  if (status === "LEGACY_SEMANTICS_UNVERIFIED") {
    return "Valor informado pela fonte (critério não confirmado)";
  }
  return status;
}

export function translateReferenceDateStatus(status: string): string {
  if (status === "DECLARED_OR_IMPORTED_NOT_CERTIFIED") {
    return "Data informada na importação";
  }
  return status;
}

export function translateCustodyStatus(status: string): string {
  if (status === "NOT_CERTIFIED") return "Custódia não informada";
  if (status === "CERTIFIED") return "Custódia confirmada";
  return status;
}

export function fetchOwnedAssets(
  options?: { asOf?: string; signal?: AbortSignal },
): Promise<OwnedAssetsListResponse> {
  const query = options?.asOf ? `?as_of=${encodeURIComponent(options.asOf)}` : "";
  return requestFromAPI<OwnedAssetsListResponse>(`/investments/owned-assets${query}`, {
    signal: options?.signal,
  });
}

export function fetchOwnedAssetDetail(
  assetId: string,
  options?: { asOf?: string; signal?: AbortSignal },
): Promise<OwnedAssetDetailResponse> {
  const query = options?.asOf ? `?as_of=${encodeURIComponent(options.asOf)}` : "";
  return requestFromAPI<OwnedAssetDetailResponse>(
    `/investments/owned-assets/${encodeURIComponent(assetId)}${query}`,
    { signal: options?.signal },
  );
}
