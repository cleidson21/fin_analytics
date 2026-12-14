"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  Building2,
  Calendar,
  ChevronLeft,
  Clock,
  ExternalLink,
  FileText,
  Hash,
  Info,
  RefreshCw,
  ShieldAlert,
  Wallet,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { SlideOverDrawer } from "@/components/ui/SlideOverDrawer";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import {
  resolveAssetClassProfile,
  resolveQuoteFreshness,
  sortIndicatorsForProfile,
} from "@/lib/assetClassProfile";
import {
  formatBrDate,
  formatBrDecimal,
  formatSmartQuantity,
  translateAvailability,
  translateReason,
} from "@/lib/formatters";
import {
  fetchOwnedAssetDetail,
  translateCustodyStatus,
  translateOwnedAssetKind,
  translatePositionValueStatus,
  translatePublicIdentityState,
  translateReferenceDateStatus,
  type OwnedAssetDetailResponse,
} from "@/lib/ownedAssets";
import { cn, formatCurrency } from "@/lib/utils";

type DetailTab = "overview" | "provenance";
type ErrorKind = "unauthenticated" | "forbidden" | "not-found" | "invalid-id" | "unavailable";

interface PublicMarketSnapshot {
  position: {
    preco_atual: number | null;
    price_date: string | null;
    price_freshness?: string | null;
    valuation_source: "GOVERNANCE" | "YFINANCE" | null;
    fx_source_ticker: string | null;
  };
  market_data: {
    available: boolean;
    provider?: string | null;
    currency?: string | null;
    freshness?: string | null;
  };
  indicators: { available: boolean; indicators: Record<string, string> };
}

function formatUnverifiedAmount(
  rawDecimal: string | null,
  presentationCurrency: string | null,
): string {
  if (rawDecimal === null) return "Indisponível";
  const formatted = formatBrDecimal(rawDecimal);
  if (presentationCurrency === "BRL") return `R$ ${formatted}`;
  if (presentationCurrency) return `${presentationCurrency} ${formatted}`;
  return formatted;
}

export default function OwnedAssetDetailPage() {
  const params = useParams<{ assetId: string }>();
  const assetId = params?.assetId ?? "";
  return <OwnedAssetDetail key={assetId} assetId={assetId} />;
}

function OwnedAssetDetail({ assetId }: { assetId: string }) {
  const router = useRouter();
  const [data, setData] = useState<OwnedAssetDetailResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorKind, setErrorKind] = useState<ErrorKind | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);
  const [activeTab, setActiveTab] = useState<DetailTab>("overview");
  const [drawerOpen, setDrawerOpen] = useState(false);

  // Optional, explicitly separated public market lookup for reported listed symbols only
  const [marketData, setMarketData] = useState<PublicMarketSnapshot | null>(null);
  const [marketLoading, setMarketLoading] = useState(false);
  const [marketAttempted, setMarketAttempted] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setIsLoading(true);
    setErrorKind(null);
    setErrorCode(null);

    fetchOwnedAssetDetail(assetId, { signal: controller.signal })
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
          setErrorCode(caught.code ?? null);
          if (caught.status === 401) setErrorKind("unauthenticated");
          else if (caught.status === 403) setErrorKind("forbidden");
          else if (caught.status === 404) setErrorKind("not-found");
          else if (caught.status === 422) setErrorKind("invalid-id");
          else setErrorKind("unavailable");
        } else {
          setErrorKind("unavailable");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      });

    return () => controller.abort();
  }, [assetId, reloadNonce]);

  const identity = data?.identity;
  const position = data?.position;

  const profile = useMemo(
    () =>
      resolveAssetClassProfile(
        identity?.asset_class,
        identity?.source_label,
        null,
      ),
    [identity?.asset_class, identity?.source_label],
  );

  const sortedPublicIndicators = useMemo(
    () =>
      marketData?.indicators.available
        ? sortIndicatorsForProfile(marketData.indicators.indicators, profile)
        : [],
    [marketData, profile],
  );

  if (isLoading) {
    return (
      <div className="space-y-5 animate-pulse motion-reduce:animate-none" aria-label="Carregando ativo próprio">
        <div className="h-5 w-52 rounded bg-surface" />
        <div className="h-28 rounded-xl border border-border bg-card" />
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-24 rounded-xl border border-border bg-card" />
          ))}
        </div>
        <div className="h-64 rounded-xl border border-border bg-card" />
      </div>
    );
  }

  if (errorKind || !data || !identity || !position) {
    const isAuth = errorKind === "unauthenticated";
    const isBlocked = errorKind === "forbidden" || errorKind === "invalid-id";
    const isNotFound = errorKind === "not-found";

    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={() => router.back()}>
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            Voltar
          </Button>
          <Link
            href="/wealth/allocation"
            className="text-xs font-medium text-muted-foreground hover:text-foreground"
          >
            Ir para Alocação
          </Link>
        </div>

        <StatePanel
          kind={isNotFound ? "empty" : isAuth || isBlocked ? "blocked" : "error"}
          title={
            isAuth
              ? "Sessão necessária"
              : errorKind === "forbidden"
                ? "Escopo da carteira indisponível ou não autorizado"
                : errorKind === "invalid-id"
                  ? "Identificador de ativo inválido"
                  : isNotFound
                    ? "Ativo não encontrado na carteira"
                    : "Detalhes do ativo indisponíveis"
          }
          description={
            isAuth
              ? "Faça login para consultar os registros privados da sua carteira."
              : errorKind === "forbidden"
                ? "O escopo patrimonial atual não está autorizado ou elegível para leitura desta posição."
                : errorKind === "invalid-id"
                  ? "O identificador informado na URL não corresponde a um UUID válido de ativo registrado."
                  : isNotFound
                    ? "Nenhuma posição observada com este identificador foi localizada no escopo atual."
                    : "Não foi possível consultar este registro agora."
          }
          action={
            isAuth ? (
              <Button asChild variant="outline" size="sm">
                <Link href="/login">Entrar</Link>
              </Button>
            ) : errorKind === "unavailable" ? (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setReloadNonce((n) => n + 1)}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Tentar novamente
              </Button>
            ) : (
              <Button asChild variant="outline" size="sm">
                <Link href="/wealth/allocation">Voltar às posições</Link>
              </Button>
            )
          }
        />
        {errorCode && (
          <p className="text-center font-mono text-[11px] text-muted-foreground">
            Código: {errorCode}
          </p>
        )}
      </div>
    );
  }

  const isListedReported = identity.kind === "REPORTED_LISTED_INSTRUMENT";
  const hasReportedSymbol = Boolean(identity.reported_symbol);
  const canQueryPublicReference = isListedReported && hasReportedSymbol && profile.supportsMarketQuotes;

  const quoteFreshness = marketData
    ? resolveQuoteFreshness(
        marketData.position.price_date,
        marketData.position.price_freshness ?? marketData.market_data.freshness ?? null,
      )
    : null;

  async function handleQueryPublicMarket() {
    if (!identity?.reported_symbol || marketLoading) return;
    setMarketLoading(true);
    setMarketAttempted(true);
    try {
      const result = await requestFromAPI<PublicMarketSnapshot>(
        `/investments/asset/${encodeURIComponent(identity.reported_symbol)}?include_market=true`,
      );
      setMarketData(result);
    } catch {
      setMarketData(null);
    } finally {
      setMarketLoading(false);
    }
  }

  return (
    <div className="space-y-5">
      {/* Breadcrumb */}
      <nav aria-label="Navegação estrutural" className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
        <Link href="/wealth" className="transition-colors hover:text-foreground">
          Investimentos
        </Link>
        <span aria-hidden="true">/</span>
        <Link href="/wealth/allocation" className="transition-colors hover:text-foreground">
          Alocação
        </Link>
        <span aria-hidden="true">/</span>
        <span className="font-medium text-foreground">{identity.source_label}</span>
      </nav>

      {/* Identity Header */}
      <SurfaceCard as="section" aria-label="Identidade do ativo próprio" className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3.5">
            <div
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border text-[11px] font-bold tracking-tight"
              style={{
                backgroundColor: profile.accentBg,
                borderColor: `${profile.accentColor}45`,
                color: profile.accentColor,
              }}
              aria-hidden="true"
            >
              {profile.shortTag}
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-semibold tracking-tight text-foreground">
                  {identity.source_label}
                </h1>
                <StatusBadge tone="neutral">{profile.label}</StatusBadge>
                <StatusBadge tone="warning">Informado pela fonte</StatusBadge>
              </div>
              <p className="mt-1 text-xs text-muted-foreground">
                {translateOwnedAssetKind(identity.kind)} ·{" "}
                {translatePublicIdentityState(identity.public_identity_state)} · Ref.{" "}
                {formatBrDate(position.reference_date)}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {canQueryPublicReference && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={marketLoading}
                onClick={() => void handleQueryPublicMarket()}
              >
                <RefreshCw
                  aria-hidden="true"
                  className={cn("h-3.5 w-3.5", marketLoading && "animate-spin")}
                />
                {marketLoading ? "Consultando mercado…" : "Consultar referência pública"}
              </Button>
            )}
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setDrawerOpen(true)}
            >
              <Info className="h-3.5 w-3.5" aria-hidden="true" />
              Metadados e ID
            </Button>
          </div>
        </div>

        {/* Explicit Material Caveat: Private Observed Record != Certified Wealth */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle pt-3 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1.5">
            <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-warning-foreground" aria-hidden="true" />
            Valor informado pela fonte ({position.source ?? "MyProfit"}) — não equivale ao patrimônio
            consolidado.
          </span>
          {canQueryPublicReference && identity.reported_symbol && (
            <Link
              href={`/wealth/asset/${encodeURIComponent(identity.reported_symbol)}`}
              className="inline-flex items-center gap-1 font-medium text-brand hover:underline"
            >
              Abrir visão de mercado ({identity.reported_symbol})
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </Link>
          )}
        </div>
      </SurfaceCard>

      {/* Private Observed Position Strip */}
      <section aria-label="Minha posição" className="space-y-2.5">
        <div className="flex items-center gap-1.5">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
            Minha posição
          </h2>
          <ContextualHelp
            label="Sobre os valores da posição"
            variant="popover"
            icon="info"
            title="Valor informado pela fonte vs. patrimônio consolidado"
          >
            <p>
              Estes números refletem o último arquivo importado para este investimento (
              <code>asset_id</code>). Custódia, moeda original e critério de valoração ainda estão
              pendentes de confirmação.
            </p>
            {data.portfolio_readiness.reasons.length > 0 && (
              <ul className="list-disc space-y-1 pl-4">
                {data.portfolio_readiness.reasons.map((reason) => (
                  <li key={reason}>{translateReason(reason)}</li>
                ))}
              </ul>
            )}
          </ContextualHelp>
        </div>

        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          <FinancialKpiCard
            label="Valor informado pela fonte"
            value={formatUnverifiedAmount(
              position.reported_current_value,
              position.presentation_currency,
            )}
            note={
              position.presentation_currency
                ? `Moeda exibida: ${position.presentation_currency}`
                : "Moeda exibida não confirmada"
            }
            unavailable={position.reported_current_value === null}
            icon={Wallet}
          />
          <FinancialKpiCard
            label={profile.quantityLabel}
            value={formatSmartQuantity(position.quantity)}
            note={
              position.average_purchase_price !== null
                ? `${profile.averagePriceLabel}: ${formatUnverifiedAmount(position.average_purchase_price, position.presentation_currency)}`
                : `${profile.averagePriceLabel}: indisponível`
            }
            icon={Hash}
          />
          <FinancialKpiCard
            label="Data de referência"
            value={formatBrDate(position.reference_date)}
            note="Informada na importação"
            icon={Calendar}
          />
          <FinancialKpiCard
            label="Custódia"
            value={position.custody ?? "Não informada"}
            note={
              position.native_currency
                ? `Moeda original: ${position.native_currency}`
                : "Moeda original não informada"
            }
            unavailable={!position.custody}
            icon={Building2}
          />
        </div>
      </section>

      {/* Internal Section Tabs */}
      <SegmentedTabs
        items={[
          { id: "overview", label: "Visão geral" },
          { id: "provenance", label: "Proveniência e cobertura" },
        ]}
        activeId={activeTab}
        onChange={(id) => setActiveTab(id as DetailTab)}
        ariaLabel="Seções do ativo próprio"
      />

      {activeTab === "overview" && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          {/* Private Registered Details */}
          <SurfaceCard as="section" aria-label="Registro privado" className="p-5">
            <div className="mb-3 flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-foreground">Registro privado</h2>
              <StatusBadge tone="neutral">{profile.label}</StatusBadge>
            </div>
            <dl className="divide-y divide-border-subtle text-xs">
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Rótulo na fonte</dt>
                <dd className="font-medium text-foreground">{identity.source_label}</dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Natureza do instrumento</dt>
                <dd className="font-medium text-foreground">
                  {translateOwnedAssetKind(identity.kind)}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Símbolo reportado</dt>
                <dd className="font-mono font-medium text-foreground">
                  {identity.reported_symbol ?? "Não aplicável (sem ticker)"}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Mercado / Emissor</dt>
                <dd className="font-medium text-unavailable-foreground">
                  {[identity.market, identity.issuer].filter(Boolean).join(" · ") ||
                    "Não informado na fonte"}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Semântica do valor</dt>
                <dd className="font-medium text-foreground">
                  {translatePositionValueStatus(position.value_status)}
                </dd>
              </div>
            </dl>
          </SurfaceCard>

          {/* Adaptive Right Column: Public Market Reference (listed) OR Contractual Terms (non-exchange) */}
          {isListedReported ? (
            <SurfaceCard as="section" aria-label="Referência pública de mercado" className="p-5">
              <div className="mb-3 flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                  <h2 className="text-sm font-semibold text-foreground">
                    Mercado público (referência separada)
                  </h2>
                  <ContextualHelp
                    label="Sobre a referência pública separada"
                    variant="popover"
                    icon="help"
                    title="Separação entre posição privada e instrumento público"
                  >
                    <p>
                      A identidade pública deste ativo ainda está marcada como não verificada na
                      origem. Cotações e fundamentos externos são consultados somente sob demanda e
                      não alteram o valor da posição privada.
                    </p>
                  </ContextualHelp>
                </div>
                <StatusBadge tone="neutral">
                  {translatePublicIdentityState(identity.public_identity_state)}
                </StatusBadge>
              </div>

              {marketData ? (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border-subtle bg-surface/50 px-3.5 py-3">
                    <div>
                      <p className="text-[11px] font-medium text-muted-foreground">
                        Cotação externa observada
                      </p>
                      <p className="financial-figure mt-0.5 text-base font-semibold text-foreground">
                        {marketData.position.preco_atual !== null
                          ? formatCurrency(marketData.position.preco_atual)
                          : "Indisponível"}
                      </p>
                    </div>
                    <div className="flex flex-col items-end gap-1">
                      {marketData.position.price_date && (
                        <span className="text-xs text-muted-foreground">
                          Ref. {formatBrDate(marketData.position.price_date)}
                        </span>
                      )}
                      {quoteFreshness && (
                        <StatusBadge tone={quoteFreshness.tone}>{quoteFreshness.label}</StatusBadge>
                      )}
                    </div>
                  </div>

                  {sortedPublicIndicators.length > 0 && (
                    <div className="divide-y divide-border-subtle text-xs">
                      {sortedPublicIndicators.slice(0, 6).map(([key, value]) => (
                        <div key={key} className="flex items-center justify-between gap-2 py-2">
                          <span className="text-muted-foreground">{key}</span>
                          <span className="financial-figure font-medium text-foreground">
                            {value}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <StatePanel
                  kind="unavailable"
                  compact
                  title={
                    marketAttempted
                      ? "Referência pública indisponível"
                      : "Dados públicos sob demanda"
                  }
                  description={
                    marketAttempted
                      ? "Não foi possível obter cotações ou fundamentos externos para o símbolo reportado."
                      : "Nenhum dado de mercado é consultado automaticamente. Use o botão acima se desejar verificar referência pública."
                  }
                />
              )}
            </SurfaceCard>
          ) : (
            <SurfaceCard as="section" aria-label="Características contratuais" className="p-5">
              <div className="mb-3 flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                  <h2 className="text-sm font-semibold text-foreground">
                    Características contratuais
                  </h2>
                  <ContextualHelp
                    label="Sobre características contratuais ausentes"
                    variant="popover"
                    icon="info"
                    title="Termos contratuais não presumidos"
                  >
                    <p>
                      Produtos sem ticker certificado (como RDB, CDB, LCI ou Tesouro) não têm
                      indexador, taxa, emissor ou vencimento inferidos a partir do rótulo. Os
                      campos são preenchidos apenas quando comprovados pela fonte.
                    </p>
                  </ContextualHelp>
                </div>
                <StatusBadge tone="neutral">Não informados na fonte</StatusBadge>
              </div>

              <dl className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {profile.contractualFields.map((field) => (
                  <div
                    key={field}
                    className="rounded-lg border border-border-subtle bg-surface/50 px-3 py-2.5"
                  >
                    <dt className="text-[11px] font-medium text-muted-foreground">{field}</dt>
                    <dd className="mt-1 text-xs font-medium text-unavailable-foreground">
                      Não informado na fonte
                    </dd>
                  </div>
                ))}
              </dl>
            </SurfaceCard>
          )}
        </div>
      )}

      {activeTab === "provenance" && (
        <SurfaceCard as="section" aria-label="Proveniência e cobertura" className="p-5">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-foreground">
            <FileText className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
            Proveniência e prontidão da carteira
          </h2>
          <dl className="divide-y divide-border-subtle text-xs">
            <div className="flex items-center justify-between gap-3 py-2.5">
              <dt className="text-muted-foreground">Identificador estável (asset_id)</dt>
              <dd className="font-mono font-medium text-foreground">{identity.asset_id}</dd>
            </div>
            <div className="flex items-center justify-between gap-3 py-2.5">
              <dt className="text-muted-foreground">Estado do registro</dt>
              <dd className="font-medium text-foreground">{translateAvailability(data.state)}</dd>
            </div>
            <div className="flex items-center justify-between gap-3 py-2.5">
              <dt className="text-muted-foreground">Prontidão da carteira</dt>
              <dd className="font-medium text-foreground">
                {translateAvailability(data.portfolio_readiness.state)}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-3 py-2.5">
              <dt className="text-muted-foreground">Status da data</dt>
              <dd className="font-medium text-foreground">
                {translateReferenceDateStatus(position.reference_date_status)}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-3 py-2.5">
              <dt className="text-muted-foreground">Status da custódia</dt>
              <dd className="font-medium text-foreground">
                {translateCustodyStatus(position.custody_status)}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-3 py-2.5">
              <dt className="text-muted-foreground">Origem da posição</dt>
              <dd className="font-mono font-medium text-foreground">
                {position.source ?? "—"} {position.run_id ? `· run ${position.run_id}` : ""}
              </dd>
            </div>
          </dl>

          {data.portfolio_readiness.reasons.length > 0 && (
            <div className="mt-4 rounded-lg border border-border-subtle bg-surface/50 p-3.5 text-xs">
              <p className="mb-1.5 font-semibold text-foreground">Pendências de certificação</p>
              <ul className="list-disc space-y-1 pl-4 text-muted-foreground">
                {data.portfolio_readiness.reasons.map((reason) => (
                  <li key={reason}>{translateReason(reason)}</li>
                ))}
              </ul>
            </div>
          )}
        </SurfaceCard>
      )}

      {/* Technical Metadata Drawer */}
      <SlideOverDrawer
        open={drawerOpen}
        onOpenChange={setDrawerOpen}
        title={`Metadados · ${identity.source_label}`}
        subtitle="Identidade estável (UUID) e códigos técnicos da origem."
      >
        <div className="space-y-4 text-xs">
          <div className="rounded-lg border border-border bg-surface/50 p-3.5">
            <p className="mb-2 flex items-center gap-1.5 font-semibold text-foreground">
              <Clock className="h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
              Identidade canônica
            </p>
            <dl className="space-y-1.5">
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">asset_id</dt>
                <dd className="break-all font-mono text-foreground">{identity.asset_id}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">kind</dt>
                <dd className="font-mono text-foreground">{identity.kind}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">public_identity_state</dt>
                <dd className="font-mono text-foreground">{identity.public_identity_state}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">asset_class</dt>
                <dd className="font-mono text-foreground">{identity.asset_class}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">value_status</dt>
                <dd className="font-mono text-foreground">{position.value_status}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">coverage</dt>
                <dd className="break-all font-mono text-foreground">{data.coverage}</dd>
              </div>
            </dl>
          </div>
        </div>
      </SlideOverDrawer>
    </div>
  );
}
