"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Building2, ExternalLink, GitCompare, Search } from "lucide-react";
import { Line, LineChart, Tooltip, XAxis, YAxis } from "recharts";

import { MeasuredChart } from "@/components/charts/MeasuredChart";
import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";
import { buildPublicAssetHref } from "@/lib/publicAsset";
import {
  formatBrDate,
  formatBrDateTime,
  formatBrDecimal,
  translateAvailability,
  translateReason,
} from "@/lib/formatters";
import { cn } from "@/lib/utils";

type Asset = { market: string; symbol: string; source: string };
type Technical = {
  indicators: { indicator: string; parameter: number; value: string | null; state: string }[];
};
type Compared = {
  market: string;
  symbol: string;
  currency: string;
  price_basis: string;
  source: string;
  base_price: string;
  last_price: string;
  change_percent: string;
  points: { date: string; index: string }[];
  technical: Technical;
  acquired_at: string;
  observed_sessions: number;
  observed_start: string;
  observed_end: string;
};
type Comparison = {
  state: string;
  reason: string | null;
  period: string;
  base_date?: string;
  effective_end?: string;
  common_observations?: number;
  mixed_currencies?: boolean;
  currency_note?: string;
  assets: Compared[];
};
type CvmFact = {
  statement?: string;
  account_code?: string;
  description?: string;
  normalized_value?: string;
  currency?: string;
  period_kind?: string;
  field?: string;
  value?: string;
  unit?: string;
  kind?: string;
};
type CvmResult = {
  state: string;
  entity_kind?: string;
  entity_name?: string;
  cnpj?: string;
  cvm_code?: string;
  isin?: string;
  instrument_mapping?: string;
  reference_date?: string;
  publication_date?: string;
  version?: string;
  facts?: CvmFact[];
  derived_net_margin_percent?: string | null;
  source_url?: string;
  archive_sha256?: string;
  acquired_at?: string;
  coverage?: string;
  license?: string;
};
type CvmMetric = {
  state: string;
  reason: string | null;
  percent?: string | null;
  previous?: string;
  current?: string;
  absolute_change?: string;
  initial?: string;
  final?: string;
  average?: string;
  annual_profit?: string;
};
type CvmAnnual = {
  state: string;
  reason: string | null;
  issuer_cnpj?: string;
  period_start?: string;
  period_end?: string;
  basis?: string;
  currency?: string;
  methodology?: string;
  metrics: Record<string, CvmMetric>;
  instrument_mapping?: string;
  sources?: {
    dataset: string;
    version: string;
    source_url?: string;
    license?: string;
    publication_date: string;
    acquired_at?: string;
    archive_sha256: string;
  }[];
};
type CvmFca = {
  state: string;
  links?: {
    market: string;
    symbol: string;
    state: string;
    as_of: string;
    issuer_cnpj: string | null;
    document_ids: string[];
    versions: string[];
  }[];
  source_url?: string;
  acquired_at?: string;
  archive_sha256?: string;
  license?: string;
  coverage?: string;
};

export default function ExplorePage() {
  const { user, token } = useAuth();
  const [catalog, setCatalog] = useState<Asset[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [search, setSearch] = useState("");
  const [period, setPeriod] = useState("3mo");
  const [result, setResult] = useState<Comparison | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [cvm, setCvm] = useState<CvmResult | null>(null);
  const [cvmBusy, setCvmBusy] = useState(false);
  const [annual, setAnnual] = useState<CvmAnnual | null>(null);
  const [annualBusy, setAnnualBusy] = useState(false);
  const [fca, setFca] = useState<CvmFca | null>(null);
  const [fcaBusy, setFcaBusy] = useState(false);
  const [fcaYear, setFcaYear] = useState(2026);

  useEffect(() => {
    if (!user || !token) {
      setCatalog([]);
      setSelected([]);
      setResult(null);
      return;
    }
    const controller = new AbortController();
    requestFromAPI<Asset[]>("/market/catalog", { signal: controller.signal })
      .then((items) => {
        if (!controller.signal.aborted) setCatalog(items);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Catálogo local indisponível.");
      });
    return () => controller.abort();
  }, [user, token]);

  function toggle(key: string) {
    setResult(null);
    setSelected((items) =>
      items.includes(key)
        ? items.filter((item) => item !== key)
        : items.length < 5
          ? [...items, key]
          : items,
    );
  }

  async function compare() {
    if (selected.length < 2 || busy) return;
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const assets = selected.map((key) => {
        const [market, symbol] = key.split(":");
        return { market, symbol };
      });
      setResult(
        await requestFromAPI<Comparison>("/market/explore/compare", {
          method: "POST",
          body: JSON.stringify({ assets, period }),
        }),
      );
    } catch {
      setError("Comparação indisponível. Confira a sessão e tente novamente.");
    } finally {
      setBusy(false);
    }
  }

  async function loadCvm(dataset: string) {
    if (cvmBusy) return;
    setCvmBusy(true);
    setCvm(null);
    try {
      setCvm(await requestFromAPI<CvmResult>(`/market/fundamentals/cvm/${dataset}`));
    } catch {
      setCvm({ state: "UNAVAILABLE" });
    } finally {
      setCvmBusy(false);
    }
  }

  async function loadAnnual() {
    if (annualBusy) return;
    setAnnualBusy(true);
    setAnnual(null);
    try {
      setAnnual(await requestFromAPI<CvmAnnual>("/market/fundamentals/cvm-annual-comparison"));
    } catch {
      setAnnual({ state: "UNAVAILABLE", reason: "SOURCE_UNAVAILABLE", metrics: {} });
    } finally {
      setAnnualBusy(false);
    }
  }

  async function loadFca() {
    if (fcaBusy) return;
    setFcaBusy(true);
    setFca(null);
    try {
      setFca(await requestFromAPI<CvmFca>(`/market/instruments/cvm-fca?year=${fcaYear}`));
    } catch {
      setFca({ state: "UNAVAILABLE" });
    } finally {
      setFcaBusy(false);
    }
  }

  const dates =
    result?.assets[0]?.points.map((point, index) => ({
      date: formatBrDate(point.date),
      ...Object.fromEntries(
        result.assets.map((asset) => [
          `${asset.market}:${asset.symbol}`,
          Number(asset.points[index]?.index),
        ]),
      ),
    })) ?? [];

  const filteredCatalog = catalog.filter((asset) =>
    `${asset.market}:${asset.symbol}`.includes(search.trim().toUpperCase()),
  );

  return (
    <div className="space-y-5">
      <h1 className="sr-only">Explorar</h1>

      {/* SECTION 1: Asset Comparison */}
      <SurfaceCard as="section" aria-label="Selecionar ativos">
        <SurfaceCardHeader>
          <div className="flex items-center gap-2">
            <GitCompare className="h-4 w-4 text-brand" aria-hidden="true" />
            <SurfaceCardEyebrow>Comparação em base 100 (2 a 5 ativos)</SurfaceCardEyebrow>
            <ContextualHelp
              variant="popover"
              icon="info"
              label="Sobre a comparação de ativos"
              title="Comparação factual"
            >
              <p>
                Pesquisa local no catálogo reconhecido e na lista de acompanhamento. Consultas
                públicas disponíveis apenas para instrumentos B3 admitidos; alguns exigem credencial
                brapi no servidor. Sem recomendação ou retorno total certificado.
              </p>
            </ContextualHelp>
          </div>
          <StatusBadge tone="neutral">{selected.length}/5 selecionados</StatusBadge>
        </SurfaceCardHeader>

        <SurfaceCardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-[1.4fr_1fr_auto] sm:items-end">
            <div>
              <FieldLabel htmlFor="explore-search">Pesquisar</FieldLabel>
              <div className="relative">
                <Search
                  aria-hidden="true"
                  className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground"
                />
                <Input
                  id="explore-search"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Filtrar no catálogo ou acompanhamento…"
                  className="pl-8"
                />
              </div>
            </div>
            <div>
              <FieldLabel htmlFor="explore-period">Período</FieldLabel>
              <Select
                id="explore-period"
                value={period}
                onChange={(event) => {
                  setPeriod(event.target.value);
                  setResult(null);
                }}
              >
                <option value="1mo">1 mês</option>
                <option value="3mo">3 meses</option>
              </Select>
            </div>
            <Button
              disabled={selected.length < 2 || busy}
              onClick={() => void compare()}
              className="h-9"
            >
              {busy ? "Consultando…" : "Comparar ativos"}
            </Button>
          </div>

          <div className="flex flex-wrap gap-2">
            {filteredCatalog.map((asset) => {
              const key = `${asset.market}:${asset.symbol}`;
              const isSelected = selected.includes(key);
              return (
                <div
                  key={key}
                  className={cn(
                    "inline-flex items-center overflow-hidden rounded-lg border text-xs font-medium transition-colors",
                    isSelected
                      ? "border-brand/45 bg-brand/12 text-brand"
                      : "border-border bg-surface/50 text-foreground",
                  )}
                >
                  <button
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => toggle(key)}
                    className="inline-flex cursor-pointer items-center gap-1.5 px-3 py-1.5 transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <span>{key}</span>
                    <span className="text-[11px] font-normal text-muted-foreground">
                      ·{" "}
                      {asset.source === "WATCHLIST"
                        ? "Acompanhamento"
                        : asset.source === "BRAPI_AUTHENTICATED"
                          ? "brapi autenticada"
                          : "catálogo demonstrativo"}
                    </span>
                  </button>
                  {asset.market === "B3" && (
                    <Link
                      href={buildPublicAssetHref(asset.market, asset.symbol)}
                      aria-label={`Abrir página pública de ${key}`}
                      title={`Abrir página pública de ${key}`}
                      className="inline-flex h-full items-center border-l border-border-subtle px-2 py-1.5 text-muted-foreground transition-colors hover:bg-accent hover:text-brand"
                    >
                      <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Link>
                  )}
                </div>
              );
            })}
          </div>
        </SurfaceCardContent>
      </SurfaceCard>

      {error && (
        <p role="alert" className="text-xs font-medium text-destructive">
          {error}
        </p>
      )}

      {result && (
        <SurfaceCard as="section" aria-label="Comparação de ativos">
          <SurfaceCardHeader>
            <SurfaceCardEyebrow>Comparação em base 100</SurfaceCardEyebrow>
            <StatusBadge tone={result.assets.length > 0 ? "info" : "unavailable"}>
              {translateAvailability(result.state)}
            </StatusBadge>
          </SurfaceCardHeader>

          <SurfaceCardContent className="space-y-4">
            {result.assets.length === 0 ? (
              <StatePanel
                kind="unavailable"
                compact
                title="Período comparável indisponível"
                description={`${translateReason(result.reason)}${result.reason ? ` (${result.reason})` : ""} Não há período comparável certificado.`}
              />
            ) : (
              <>
                <p className="text-xs text-muted-foreground">
                  Base comum:{" "}
                  <strong className="text-foreground">{formatBrDate(result.base_date)}</strong> a{" "}
                  <strong className="text-foreground">{formatBrDate(result.effective_end)}</strong>{" "}
                  · {result.common_observations} sessões em comum. {result.currency_note}
                </p>

                <MeasuredChart width="100%" height={250}>
                  <LineChart data={dates}>
                    <XAxis
                      dataKey="date"
                      minTickGap={30}
                      tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      domain={["auto", "auto"]}
                      tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "var(--popover)",
                        borderColor: "var(--border)",
                        borderRadius: "8px",
                        color: "var(--popover-foreground)",
                      }}
                    />
                    {result.assets.map((asset, index) => (
                      <Line
                        key={`${asset.market}:${asset.symbol}`}
                        type="monotone"
                        dataKey={`${asset.market}:${asset.symbol}`}
                        name={`${asset.market}:${asset.symbol}`}
                        stroke={`var(--chart-${index + 1})`}
                        strokeWidth={2}
                        dot={false}
                        connectNulls={false}
                      />
                    ))}
                  </LineChart>
                </MeasuredChart>

                <div className="overflow-x-auto rounded-lg border border-border">
                  <table className="w-full min-w-[680px] text-left text-xs">
                    <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
                      <tr>
                        <th className="px-3 py-2.5 font-semibold">Ativo</th>
                        <th className="px-3 py-2.5 font-semibold">Moeda</th>
                        <th className="px-3 py-2.5 text-right font-semibold">Preço base</th>
                        <th className="px-3 py-2.5 text-right font-semibold">Preço fim comum</th>
                        <th className="px-3 py-2.5 text-right font-semibold">Variação</th>
                        <th className="px-3 py-2.5 font-semibold">Cobertura</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle">
                      {result.assets.map((asset) => (
                        <tr key={`${asset.market}:${asset.symbol}`} className="hover:bg-surface/60">
                          <td className="px-3 py-2.5 font-semibold text-foreground">
                            {asset.market}:{asset.symbol}
                          </td>
                          <td className="px-3 py-2.5 text-muted-foreground">{asset.currency}</td>
                          <td className="financial-figure px-3 py-2.5 text-right text-foreground">
                            {formatBrDecimal(asset.base_price)}
                          </td>
                          <td className="financial-figure px-3 py-2.5 text-right text-foreground">
                            {formatBrDecimal(asset.last_price)}
                          </td>
                          <td className="financial-figure px-3 py-2.5 text-right font-medium text-foreground">
                            {formatBrDecimal(asset.change_percent)}%
                          </td>
                          <td className="px-3 py-2.5 text-muted-foreground">
                            {asset.observed_sessions} sessões ({formatBrDate(asset.observed_start)} a{" "}
                            {formatBrDate(asset.observed_end)})
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="space-y-2">
                  {result.assets.map((asset) => (
                    <CollapsibleSection
                      key={`${asset.market}:${asset.symbol}`}
                      title={`${asset.symbol}: SMA, EMA e RSI`}
                      subtitle={`Aquisição: ${formatBrDateTime(asset.acquired_at)}`}
                    >
                      <div className="flex flex-wrap gap-2">
                        {asset.technical.indicators.map((indicator) => (
                          <span
                            key={`${indicator.indicator}${indicator.parameter}`}
                            className="financial-figure rounded-lg border border-border bg-surface/60 px-2.5 py-1 text-xs text-foreground"
                          >
                            {indicator.indicator} {indicator.parameter}:{" "}
                            <strong>
                              {indicator.value
                                ? formatBrDecimal(indicator.value)
                                : translateAvailability(indicator.state)}
                            </strong>
                          </span>
                        ))}
                      </div>
                    </CollapsibleSection>
                  ))}
                </div>
              </>
            )}
          </SurfaceCardContent>
        </SurfaceCard>
      )}

      {/* SECTION 2: CVM Public Fundamentals & FCA Links */}
      <SurfaceCard as="section" aria-label="Fundamentos públicos CVM">
        <SurfaceCardHeader>
          <div className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-info-foreground" aria-hidden="true" />
            <SurfaceCardEyebrow>Fundamentos públicos CVM</SurfaceCardEyebrow>
            <ContextualHelp
              variant="popover"
              icon="info"
              label="Sobre fundamentos públicos e vínculos FCA"
              title="Entidade emissora vs. instrumento"
            >
              <p>
                Consultas sob demanda em arquivos públicos delimitados da CVM (DFP, ITR e FCA). Esta
                consulta não atribui automaticamente o histórico contábil ao instrumento negociado.
              </p>
              <p>
                As referências FCA de 01/01 comprovam vínculo apenas na data do documento e não
                certificam validade atual ou balanço de 31/12.
              </p>
            </ContextualHelp>
          </div>
          <StatusBadge tone="neutral">Entidade separada do ticker</StatusBadge>
        </SurfaceCardHeader>

        <SurfaceCardContent className="space-y-4">
          <div className="flex flex-wrap items-end gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={cvmBusy || !user}
              onClick={() => void loadCvm("PETROBRAS_DFP_2025")}
            >
              Petrobras DFP 2025
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={cvmBusy || !user}
              onClick={() => void loadCvm("PETROBRAS_ITR_2026")}
            >
              Petrobras ITR 2026
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={cvmBusy || !user}
              onClick={() => void loadCvm("VIA_PARQUE_FII_2026")}
            >
              Via Parque FII 2026
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={annualBusy || !user}
              onClick={() => void loadAnnual()}
            >
              {annualBusy ? "Calculando…" : "Comparar DFP 2024–2025"}
            </Button>

            <div className="ml-auto flex flex-wrap items-end gap-2">
              <div className="w-28">
                <FieldLabel htmlFor="explore-fca-year">FCA referência</FieldLabel>
                <Select
                  id="explore-fca-year"
                  aria-label="FCA referência"
                  value={String(fcaYear)}
                  onChange={(event) => {
                    setFcaYear(Number(event.target.value));
                    setFca(null);
                  }}
                >
                  {[2024, 2025, 2026].map((year) => (
                    <option key={year} value={year}>
                      {year}
                    </option>
                  ))}
                </Select>
              </div>
              <Button
                variant="outline"
                size="sm"
                disabled={fcaBusy || !user}
                onClick={() => void loadFca()}
                className="h-9"
              >
                {fcaBusy ? "Consultando…" : "Vínculos documentais FCA"}
              </Button>
            </div>
          </div>

          {fca?.state === "UNAVAILABLE" && (
            <p role="status" className="text-xs text-muted-foreground">
              Evidência FCA indisponível; nenhum vínculo foi presumido.
            </p>
          )}

          {fca?.state === "AVAILABLE" && (
            <div
              aria-label="Vínculos documentais FCA"
              className="space-y-2 rounded-xl border border-border-subtle bg-surface/60 p-4 text-xs"
            >
              <p className="font-medium text-foreground">
                Vínculos exatos na data de referência do documento. Validade atual e histórico
                anterior não certificados.
              </p>
              <ul className="space-y-1 text-muted-foreground">
                {fca.links?.map((link) => (
                  <li key={link.symbol}>
                    <strong className="text-foreground">
                      {link.market}:{link.symbol} · {link.state} em {link.as_of}
                    </strong>{" "}
                    · emissor {link.issuer_cnpj ?? "indeterminado"} · documento{" "}
                    {link.document_ids.join(", ") || "indisponível"} · v
                    {link.versions.join(", ") || "—"}
                  </li>
                ))}
              </ul>
              <p className="text-[11px] text-muted-foreground">
                Fonte:{" "}
                {fca.source_url ? (
                  <a
                    className="inline-flex items-center gap-0.5 underline"
                    href={fca.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    FCA CVM
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </a>
                ) : (
                  "CVM"
                )}{" "}
                · {fca.license} · adquirido em {formatBrDateTime(fca.acquired_at)}
              </p>
            </div>
          )}

          {cvmBusy && (
            <p role="status" className="text-xs text-muted-foreground">
              Consultando arquivo público delimitado…
            </p>
          )}

          {cvm?.state === "UNAVAILABLE" && (
            <p role="status" className="text-xs text-muted-foreground">
              Fonte CVM indisponível. Nenhum valor foi presumido.
            </p>
          )}

          {cvm?.state === "AVAILABLE" && (
            <div className="space-y-3 rounded-xl border border-border-subtle bg-surface/50 p-4 text-xs">
              <div>
                <p className="text-sm font-semibold text-foreground">
                  {cvm.entity_name} · CNPJ {cvm.cnpj}
                  {cvm.cvm_code ? ` · CVM ${cvm.cvm_code}` : ""}
                </p>
                <p className="mt-0.5 text-muted-foreground">
                  Referência {formatBrDate(cvm.reference_date)} · entrega{" "}
                  {formatBrDate(cvm.publication_date)} · v{cvm.version}
                </p>
              </div>

              <div className="overflow-x-auto rounded-lg border border-border bg-card">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
                    <tr>
                      <th className="px-3 py-2 font-semibold">Fato</th>
                      <th className="px-3 py-2 text-right font-semibold">Valor</th>
                      <th className="px-3 py-2 font-semibold">Base</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle">
                    {cvm.facts?.map((fact, index) => (
                      <tr key={`${fact.statement ?? fact.field}-${fact.account_code ?? index}`}>
                        <td className="px-3 py-2 text-foreground">
                          {fact.statement
                            ? `${fact.statement} ${fact.account_code} · ${fact.description}`
                            : fact.field}
                        </td>
                        <td className="financial-figure px-3 py-2 text-right font-medium text-foreground">
                          {fact.normalized_value ?? fact.value
                            ? formatBrDecimal(fact.normalized_value ?? fact.value)
                            : "Indisponível"}{" "}
                          {fact.currency ?? fact.unit ?? "moeda não comprovada"}
                        </td>
                        <td className="px-3 py-2 text-muted-foreground">
                          {fact.period_kind ?? fact.kind}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {cvm.derived_net_margin_percent && (
                <p className="font-medium text-foreground">
                  Margem líquida derivada no período:{" "}
                  {formatBrDecimal(cvm.derived_net_margin_percent)}%.
                </p>
              )}

              <p className="text-[11px] text-muted-foreground">
                Fonte:{" "}
                <a
                  className="underline"
                  href={cvm.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Dados Abertos CVM
                </a>{" "}
                · {cvm.license} · adquirido em {formatBrDateTime(cvm.acquired_at)}
              </p>
            </div>
          )}

          {annual && (
            <div
              aria-label="Fundamentos anuais comparáveis"
              className="space-y-3 rounded-xl border border-border-subtle bg-surface/50 p-4 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-foreground">
                  Crescimento, ROE e ROA anuais
                </h3>
                <StatusBadge tone={annual.state === "AVAILABLE" ? "positive" : "unavailable"}>
                  {translateAvailability(annual.state)}
                </StatusBadge>
              </div>
              <p className="text-muted-foreground">
                {formatBrDate(annual.period_start)} a {formatBrDate(annual.period_end)} ·{" "}
                {annual.currency ?? "moeda indisponível"} · entidade CVM separada do ticker.
              </p>
              {annual.reason && (
                <p role="status" className="text-muted-foreground">
                  Indisponível: {translateReason(annual.reason)}
                </p>
              )}
              <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {Object.entries(annual.metrics).map(([name, metric]) => (
                  <li
                    key={name}
                    className="rounded-lg border border-border bg-card px-3 py-2 text-foreground"
                  >
                    <span className="financial-figure font-semibold">
                      {name}:{" "}
                      {metric.percent !== null && metric.percent !== undefined
                        ? `${metric.percent}%`
                        : translateReason(metric.reason ?? metric.state)}
                    </span>
                    {metric.absolute_change !== undefined && (
                      <span className="text-muted-foreground">
                        {" "}
                        · variação {formatBrDecimal(metric.absolute_change)}
                      </span>
                    )}
                    {metric.average !== undefined && (
                      <span className="text-muted-foreground">
                        {" "}
                        · média {formatBrDecimal(metric.average)}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </SurfaceCardContent>
      </SurfaceCard>
    </div>
  );
}
