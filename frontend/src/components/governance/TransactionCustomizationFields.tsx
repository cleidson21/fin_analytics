"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { APIRequestError } from "@/lib/api";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";

export interface CategoryIdentity {
  provider: string;
  name: string;
}

export interface TransactionCustomization {
  revision: number;
  custom_description: string | null;
  custom_category: CategoryIdentity | null;
  effective_description: string;
  effective_category: string | null;
  description_source: "OBSERVED" | "USER_OVERRIDE";
  category_source: "OBSERVED" | "USER_OVERRIDE";
}

type CustomizationResponse = { customization: TransactionCustomization };

const control = "w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground";
const identityKey = (item: CategoryIdentity | null) => item ? JSON.stringify([item.provider, item.name]) : "";

export function TransactionCustomizationFields({ path, initial, catalog, onSaved }: {
  path: string;
  initial: TransactionCustomization;
  catalog?: CategoryIdentity[];
  onSaved: () => void;
}) {
  const [current, setCurrent] = useState(initial);
  const [loadedCatalog, setLoadedCatalog] = useState<CategoryIdentity[]>([]);
  const [catalogError, setCatalogError] = useState("");
  const [catalogPending, setCatalogPending] = useState(catalog === undefined);
  const [description, setDescription] = useState<string | null>();
  const [category, setCategory] = useState<string>();
  const [pending, setPending] = useState(false);
  const [conflict, setConflict] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (catalog) return;
    const controller = new AbortController();
    requestLedgerFromAPI<CategoryIdentity[]>("/categories", { signal: controller.signal })
      .then(setLoadedCatalog)
      .catch((err) => { if (!controller.signal.aborted) setCatalogError(err.message); })
      .finally(() => { if (!controller.signal.aborted) setCatalogPending(false); });
    return () => controller.abort();
  }, [catalog]);

  const categories = catalog ?? loadedCatalog;
  const categoryKey = identityKey(current.custom_category);
  const descriptionChanged = description !== undefined && description !== current.custom_description;
  const categoryChanged = category !== undefined && category !== categoryKey;

  async function save() {
    setError("");
    setNotice("");
    if (descriptionChanged && description !== null && !description?.trim()) {
      setError("Informe uma descrição ou use Remover descrição.");
      return;
    }
    const selected = categories.find((item) => identityKey(item) === category);
    if (categoryChanged && category && !selected) {
      setError("Selecione uma categoria do catálogo.");
      return;
    }
    const payload = {
      expected_revision: current.revision,
      ...(descriptionChanged && { custom_description: description }),
      ...(categoryChanged && { custom_category: selected ? { provider: selected.provider, name: selected.name } : null }),
    };
    setPending(true);
    try {
      const data = await requestLedgerFromAPI<CustomizationResponse>(`${path}/customization`, {
        method: "PATCH", body: JSON.stringify(payload),
      });
      setCurrent(data.customization);
      setDescription(undefined);
      setCategory(undefined);
      setNotice("Personalização salva.");
      onSaved();
    } catch (err) {
      if (err instanceof APIRequestError && err.status === 409) {
        setConflict(true);
        setError("Outra sessão alterou a personalização. Consulte a versão atual antes de salvar novamente.");
      } else {
        setError(err instanceof Error ? err.message : "Não foi possível salvar a personalização.");
      }
    } finally {
      setPending(false);
    }
  }

  async function reload() {
    setPending(true);
    setError("");
    try {
      const data = await requestLedgerFromAPI<CustomizationResponse>(path);
      setCurrent(data.customization);
      setConflict(false);
      setNotice("Versão atual carregada. Revise os valores vigentes e o seu rascunho antes de salvar.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível consultar a versão atual.");
    } finally {
      setPending(false);
    }
  }

  const names = new Map<string, number>();
  for (const item of categories) names.set(item.name, (names.get(item.name) ?? 0) + 1);

  return (
    <section aria-labelledby="customization-title" className="mx-4 mt-4 rounded-lg border border-border bg-card p-4 text-card-foreground sm:mx-6">
      <h3 id="customization-title" className="text-sm font-semibold">Personalização</h3>
      <dl className="my-3 space-y-1 break-words text-xs text-muted-foreground">
        <div><dt className="inline font-semibold">Descrição vigente </dt><dd className="inline">{current.effective_description}{current.description_source === "USER_OVERRIDE" && " · personalizada"}</dd></div>
        <div><dt className="inline font-semibold">Categoria vigente </dt><dd className="inline">{current.effective_category ?? "—"}{current.category_source === "USER_OVERRIDE" && " · personalizada"}</dd></div>
      </dl>
      <fieldset disabled={pending} className="space-y-3">
        <label className="block space-y-1 text-sm">
          <span>Descrição personalizada</span>
          <input className={control} maxLength={200} value={description === undefined ? current.custom_description ?? "" : description ?? ""}
            onChange={(event) => setDescription(event.target.value)} />
        </label>
        {current.custom_description !== null && <Button type="button" variant="outline" size="sm" onClick={() => setDescription(null)}>Remover descrição</Button>}
        <label className="block space-y-1 text-sm">
          <span>Categoria personalizada</span>
          <select className={control} value={category ?? categoryKey} onChange={(event) => setCategory(event.target.value)} disabled={catalogPending || categories.length === 0}>
            <option value="">Usar categoria da fonte</option>
            {current.custom_category && !categories.some((item) => identityKey(item) === categoryKey) && (
              <option value={categoryKey}>{current.custom_category.name}</option>
            )}
            {categories.map((item) => <option key={identityKey(item)} value={identityKey(item)}>{item.name}{(names.get(item.name) ?? 0) > 1 && ` (${item.provider})`}</option>)}
          </select>
        </label>
        {catalogPending && <p role="status" className="text-xs text-muted-foreground">Carregando categorias…</p>}
        {catalogError && <p role="alert" className="text-xs text-destructive">{catalogError}</p>}
        {current.custom_category !== null && <Button type="button" variant="outline" size="sm" onClick={() => setCategory("")}>Remover categoria</Button>}
        <div className="flex flex-wrap gap-2">
          <Button type="button" size="sm" disabled={conflict || (!descriptionChanged && !categoryChanged)} onClick={save}>Salvar personalização</Button>
          {conflict && <Button type="button" variant="outline" size="sm" onClick={reload}>Consultar versão atual</Button>}
        </div>
      </fieldset>
      {error && <p role="alert" className="mt-2 text-sm text-destructive">{error}</p>}
      {notice && <p role="status" className="mt-2 text-sm text-muted-foreground">{notice}</p>}
    </section>
  );
}
