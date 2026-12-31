// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const authState = vi.hoisted(() => ({
  user: { id: "11111111-1111-4111-8111-111111111111", name: "Titular", email: "titular@example.test", role: "USER" },
  token: "tok-1",
  isLoading: false,
}));

const mockRequestFromAPI = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8000/api/v1");
  return vi.fn();
});

vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => authState,
}));

vi.mock("@/components/layout/PageLayout", () => ({
  PageLayout: ({ children }: { children: ReactNode }) => <main>{children}</main>,
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  requestFromAPI: (...args: unknown[]) => mockRequestFromAPI(...args),
}));

import UniversalImportHubPage from "./page";

const CAPABILITIES = {
  contract: "DATA_HUB_CAPABILITIES.v1",
  formats: [
    { id: "OFX_XML", label: "OFX XML (2.x)", description: "OFX XML", extensions: [".ofx"] },
    { id: "OFX_SGML", label: "OFX SGML legado (1.x)", description: "OFX SGML", extensions: [".ofx"] },
    { id: "CSV_VERSIONED", label: "CSV com layout versionado", description: "CSV", extensions: [".csv"] },
  ],
  csv_layouts: [
    {
      layout_id: "finanalytics.csv.generic.v1",
      version: "1.0.0",
      label: "CSV Genérico Mapeado (v1)",
      description: "Genérico",
      delimiter: ";",
      decimal_separator: ",",
      thousands_separator: null,
      date_format: "%d/%m/%Y",
      encoding: "utf-8",
      default_mapping: {
        date_column: "data",
        amount_column: "valor",
        description_column: "descricao",
        fitid_column: "fitid",
        type_column: "tipo",
        currency_column: "moeda",
      },
    },
  ],
  admitted_options: {
    delimiters: [",", ";", "\t"],
    decimal_separators: [".", ","],
    date_formats: ["%d/%m/%Y", "%m/%d/%Y", "%Y-%m-%d"],
    encodings: ["utf-8", "cp1252", "latin-1"],
  },
  security_limits: { max_file_bytes: 2 * 1024 * 1024, max_rows: 5000, max_xml_depth: 32 },
  authorization_boundary: {
    scope_boundary: "DATA_HUB_FILE_PREVIEW_V1",
    reuses_pierre_certificate: false,
    reuses_wealth_d3_certificate: false,
    confirmation_enabled: false,
    confirmation_reason_code: "DATA_HUB_CONFIRMATION_NOT_AUTHORIZED",
    document_proves_ownership: false,
    generative_ai_used: false,
  },
  canonical_accounts: [
    {
      account_id: "acct-1",
      name: "Conta Principal",
      provider: "MANUAL",
      account_type: "CHECKING",
      currency_code: "BRL",
      is_active: true,
    },
  ],
};

const VALID_OFX_SAMPLE = `<OFX>
  <SIGNONMSGSRSV1><SONRS><FI><ORG>ITAU</ORG><FID>0341</FID></FI></SONRS></SIGNONMSGSRSV1>
  <BANKMSGSRSV1><STMTTRNRS><STMTRS>
    <CURDEF>BRL</CURDEF>
    <BANKACCTFROM><BANKID>0341</BANKID><ACCTID>12345-6</ACCTID><ACCTTYPE>CHECKING</ACCTTYPE></BANKACCTFROM>
    <BANKTRANLIST>
      <STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261203</DTPOSTED><TRNAMT>-50.00</TRNAMT><FITID>FIT-1</FITID><MEMO>Compra Validada</MEMO></STMTTRN>
    </BANKTRANLIST>
  </STMTRS></STMTTRNRS></BANKMSGSRSV1>
</OFX>`;

function makePreview(digest: string, desc: string) {
  return {
    contract: "DATA_HUB_UNIVERSAL_PREVIEW.v1",
    evaluated_at: "2026-12-21T15:00:00Z",
    idempotency_key: "idem-1",
    preview_digest: digest,
    document: {
      file_format: "OFX_XML",
      parser_id: "data_hub.ofx_xml",
      parser_version: "1.0.0",
      document_sha256: "a".repeat(64),
      byte_size: 256,
      encoding_used: "utf-8",
      layout_id: null,
      total_rows_seen: 1,
      valid_rows_parsed: 1,
      invalid_rows_count: 0,
      formula_warnings_count: 0,
    },
    source_identity: {
      institution_code: "0341",
      external_account_id: "12345-6",
      declared_currency: "BRL",
      document_institution: "0341",
      document_account_id: "12345-6",
      document_account_type: "CHECKING",
      document_currency: "BRL",
      statement_start_date: "2026-12-01",
      statement_end_date: "2026-12-10",
      ownership_proven: false,
    },
    authorization: {
      scope_boundary: "DATA_HUB_FILE_PREVIEW_V1",
      reuses_pierre_certificate: false,
      reuses_wealth_d3_certificate: false,
      ownership_declaration_acknowledged: true,
      document_proves_ownership: false,
      confirmation_enabled: false,
      link_state: "USER_DECLARED_LINK_UNVERIFIED",
      linked_canonical_account: {
        account_id: "acct-1",
        name: "Conta Principal",
        provider: "MANUAL",
        account_type: "CHECKING",
        currency_code: "BRL",
      },
      limits_notice: "Somente prévia.",
    },
    coverage: {
      state: "COMPLETE",
      gaps: [],
      baseline_compared: true,
      cross_account_fitid_collisions: 0,
      installment_grouping_inferred: false,
      auto_deduplication_applied: false,
      generative_ai_used: false,
    },
    summary: { NEW_ENTRY: 1 },
    items: [
      {
        row_number: 1,
        effect: "NEW_ENTRY",
        reason_code: "ELIGIBLE_NEW_ENTRY_PREVIEW",
        secondary_flags: [],
        identity_key: ["OFX", "0341", "12345-6", "FIT-1"],
        institution_code: "0341",
        external_account_id: "12345-6",
        fitid: "FIT-1",
        effective_date: "2026-12-03",
        competence_month: "2026-12",
        currency: "BRL",
        entry_type: "DEBIT",
        amount: "-50.00",
        description: desc,
        formula_injection_flagged: false,
        matched_reference: null,
        prior_comparison: null,
        row_fingerprint: "fp-1",
      },
    ],
    divergences: [],
    invalid_rows: [],
    confirmation_contract: {
      enabled: false,
      status: "BLOCKED_DATA_HUB_01_PREVIEW_ONLY",
      reason_code: "DATA_HUB_CONFIRMATION_NOT_AUTHORIZED",
      expected_preview_digest: digest,
      requires_separate_authorization: true,
      financial_writes_performed: 0,
    },
  };
}

describe("UniversalImportHubPage — Smart Import 01 & P2 guards", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
  });

  afterEach(() => {
    cleanup();
  });

  it("auto-detects OFX in 3-step flow and invalidates rendered preview whenever inputs change (including Advanced Settings)", async () => {
    mockRequestFromAPI.mockImplementation(async (url: string) => {
      if (url === "/governance/data-hub/capabilities") return CAPABILITIES;
      if (url === "/governance/data-hub/preview") {
        return makePreview("d".repeat(64), "Compra Validada");
      }
      throw new Error(`Unexpected URL ${url}`);
    });

    render(<UniversalImportHubPage />);

    // Step 1 starts clean: no technical configuration fields exposed before file selection
    expect(screen.queryByLabelText(/Delimitador/i)).toBeNull();
    expect(screen.queryByLabelText(/Instituição externa/i)).toBeNull();

    const fileInput = document.getElementById("data-hub-file-input") as HTMLInputElement;
    const sampleFile = new File([VALID_OFX_SAMPLE], "extrato.ofx", { type: "application/xml" });
    fireEvent.change(fileInput, { target: { files: [sampleFile] } });

    // Step 2 auto-fills institution & external account from OFX header
    const instInput = (await screen.findByLabelText(/Instituição externa/i)) as HTMLInputElement;
    await waitFor(() => expect(instInput.value).toBe("0341"));
    expect((screen.getByLabelText(/Conta externa/i) as HTMLInputElement).value).toBe("12345-6");
    expect(screen.getByText(/Reconhecido automaticamente/i)).toBeTruthy();

    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: /Gerar prévia de efeitos/i }));
    expect(await screen.findByText("Compra Validada")).toBeTruthy();

    // 1. Editing institution invalidates preview immediately
    fireEvent.change(instInput, { target: { value: "0001" } });
    await waitFor(() => expect(screen.queryByText("Compra Validada")).toBeNull());
    expect(screen.getByText(/A prévia anterior e seu digest foram invalidados/i)).toBeTruthy();

    // 2. Re-generate preview, open Configurações avançadas and change currency -> invalidates again
    fireEvent.click(screen.getByRole("button", { name: /Gerar prévia de efeitos/i }));
    expect(await screen.findByText("Compra Validada")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Configurações avançadas/i }));
    fireEvent.change(screen.getByLabelText(/Moeda declarada/i), { target: { value: "USD" } });
    await waitFor(() => expect(screen.queryByText("Compra Validada")).toBeNull());

    // 3. Re-generate preview, then change canonical account -> invalidates again
    fireEvent.click(screen.getByRole("button", { name: /Gerar prévia de efeitos/i }));
    expect(await screen.findByText("Compra Validada")).toBeTruthy();
    fireEvent.change(screen.getByLabelText(/Conta no FinAnalytics/i), { target: { value: "acct-1" } });
    await waitFor(() => expect(screen.queryByText("Compra Validada")).toBeNull());

    // 4. Re-generate preview, then uncheck ownership declaration -> invalidates again
    fireEvent.click(screen.getByRole("button", { name: /Gerar prévia de efeitos/i }));
    expect(await screen.findByText("Compra Validada")).toBeTruthy();
    fireEvent.click(screen.getByRole("checkbox"));
    await waitFor(() => expect(screen.queryByText("Compra Validada")).toBeNull());
  });

  it("routes MyProfit Evolucao CSV directly to the dedicated patrimonial flow without exposing generic preview controls", async () => {
    mockRequestFromAPI.mockImplementation(async (url: string) => {
      if (url === "/governance/data-hub/capabilities") return CAPABILITIES;
      throw new Error(`Unexpected URL ${url}`);
    });

    render(<UniversalImportHubPage />);
    const fileInput = document.getElementById("data-hub-file-input") as HTMLInputElement;
    const myProfitFile = new File(["Data;Patrimônio\n2026-12;150000,00"], "evolucao.csv", {
      type: "text/csv",
    });
    fireEvent.change(fileInput, { target: { files: [myProfitFile] } });

    expect(await screen.findByText(/Arquivo patrimonial MyProfit identificado/i)).toBeTruthy();
    const link = screen.getByRole("link", { name: /Abrir fluxo patrimonial MyProfit/i });
    expect(link.getAttribute("href")).toBe("/governance/imports");
    expect(screen.queryByRole("button", { name: /Gerar prévia de efeitos/i })).toBeNull();
  });

  it("surfaces ambiguity confirmation for ambiguous CSV dates/decimals and reuses saved structural layout on next upload", async () => {
    mockRequestFromAPI.mockImplementation(async (url: string) => {
      if (url === "/governance/data-hub/capabilities") return CAPABILITIES;
      throw new Error(`Unexpected URL ${url}`);
    });

    render(<UniversalImportHubPage />);
    const fileInput = document.getElementById("data-hub-file-input") as HTMLInputElement;
    const ambiguousCsv = "data;descricao;valor\n03/04/2026;Compra A;1,234\n05/06/2026;Compra B;2,500";
    fireEvent.change(fileInput, {
      target: { files: [new File([ambiguousCsv], "extrato-amb.csv", { type: "text/csv" })] },
    });

    expect(await screen.findByText(/Confirme os pontos ambíguos antes de gerar a prévia/i)).toBeTruthy();
    expect(screen.getByLabelText(/Confirmar formato de data/i)).toBeTruthy();
    expect(screen.getByLabelText(/Confirmar separador decimal/i)).toBeTruthy();

    // Save approved structural layout locally
    fireEvent.click(screen.getByRole("button", { name: /Salvar layout/i }));
    expect(await screen.findByText(/Layout salvo reutilizado/i)).toBeTruthy();

    // Re-upload a new file with the exact same headers -> layout reused automatically
    fireEvent.change(fileInput, {
      target: { files: [new File([ambiguousCsv], "extrato-mes-seguinte.csv", { type: "text/csv" })] },
    });
    expect(await screen.findByText(/Layout salvo reutilizado/i)).toBeTruthy();
    expect(screen.queryByLabelText(/Confirmar formato de data/i)).toBeNull();
  });

  it("discards stale out-of-order async preview response after inputs change", async () => {
    let resolveSlow!: (value: unknown) => void;
    const slowPromise = new Promise((resolve) => {
      resolveSlow = resolve;
    });

    mockRequestFromAPI.mockImplementation((url: string) => {
      if (url === "/governance/data-hub/capabilities") return Promise.resolve(CAPABILITIES);
      if (url === "/governance/data-hub/preview") return slowPromise;
      return Promise.reject(new Error(`Unexpected URL ${url}`));
    });

    render(<UniversalImportHubPage />);

    const fileInput = document.getElementById("data-hub-file-input") as HTMLInputElement;
    fireEvent.change(fileInput, {
      target: { files: [new File([VALID_OFX_SAMPLE], "extrato.ofx", { type: "application/xml" })] },
    });
    const acctInput = (await screen.findByLabelText(/Conta externa/i)) as HTMLInputElement;
    await waitFor(() => expect(acctInput.value).toBe("12345-6"));
    fireEvent.click(screen.getByRole("checkbox"));

    // Trigger slow preview request
    fireEvent.click(screen.getByRole("button", { name: /Gerar prévia de efeitos/i }));

    // User changes external account BEFORE the slow response returns
    fireEvent.change(acctInput, { target: { value: "99999-9" } });

    // Now the obsolete response finally resolves
    resolveSlow(makePreview("e".repeat(64), "PREVIA_OBSOLETA_NAO_EXIBIR"));

    // Flush microtasks and confirm obsolete preview is NEVER restored
    await waitFor(() => expect(screen.queryByText("PREVIA_OBSOLETA_NAO_EXIBIR")).toBeNull());
    expect(screen.queryByText("3. Revisar prévia e divergências")).toBeNull();
  });

  it("supports staged conflict resolution and keeps operational confirmation blocked by server", async () => {
    const stagedInitial = {
      ...makePreview("f".repeat(64), "Novo Mercado"),
      run_id: "run-syn-1",
      run_state: "STAGED",
      revision: 1,
      summary: { NEW_ENTRY: 1, PROBABLE_DUPLICATE: 1, AMOUNT_DIVERGENCE: 1 },
      items: [
        makePreview("f".repeat(64), "Novo Mercado").items[0],
        {
          ...makePreview("f".repeat(64), "Transporte Duplicado").items[0],
          row_number: 2,
          effect: "PROBABLE_DUPLICATE",
          row_fingerprint: "fp-prob-2",
          prior_comparison: {
            origin: "EXISTING_LEDGER",
            effective_date: "2026-12-04",
            amount: "-35.00",
            currency: "BRL",
          },
        },
        {
          ...makePreview("f".repeat(64), "Farmacia Divergente").items[0],
          row_number: 3,
          effect: "AMOUNT_DIVERGENCE",
          row_fingerprint: "fp-div-3",
          prior_comparison: {
            origin: "EXISTING_LEDGER",
            effective_date: "2026-12-02",
            amount: "-80.00",
            currency: "BRL",
          },
        },
      ],
      divergences: [],
      decision_history: [],
      confirmation_readiness: {
        ready: false,
        runtime_confirmation_enabled: false,
        blocking_reasons: [
          "DATA_HUB_CONFIRMATION_NOT_AUTHORIZED",
          "DATA_HUB_DECISIONS_INCOMPLETE",
        ],
        unresolved_fingerprints: ["fp-prob-2", "fp-div-3"],
        planned_admit_count: 1,
        planned_skip_count: 0,
        expected_revision: 1,
        preview_digest: "f".repeat(64),
      },
      confirmation_result: null,
    };

    const stagedDecided = {
      ...stagedInitial,
      revision: 2,
      decision_history: [
        {
          decision_id: "d-1",
          run_revision: 2,
          preview_digest: "f".repeat(64),
          matches_current_preview: true,
          row_fingerprint: "fp-prob-2",
          row_number: 2,
          effect_at_decision: "PROBABLE_DUPLICATE",
          action: "ADMIT_NEW",
          reason: "Corrida distinta confirmada",
          actor_id: "u1",
          decided_at: "2026-12-21T16:00:00Z",
        },
      ],
      confirmation_readiness: {
        ...stagedInitial.confirmation_readiness,
        ready: false,
        runtime_confirmation_enabled: false,
        blocking_reasons: ["DATA_HUB_CONFIRMATION_NOT_AUTHORIZED"],
        unresolved_fingerprints: [],
        planned_admit_count: 2,
        planned_skip_count: 1,
        expected_revision: 2,
      },
    };

    mockRequestFromAPI.mockImplementation(async (url: string) => {
      if (url === "/governance/data-hub/capabilities") return CAPABILITIES;
      if (url === "/governance/data-hub/runs") return stagedInitial;
      if (url === "/governance/data-hub/runs/run-syn-1/decisions") return stagedDecided;
      if (url === "/governance/data-hub/links") return { items: [], total: 0 };
      throw new Error(`Unexpected URL ${url}`);
    });

    render(<UniversalImportHubPage />);

    const fileInput = document.getElementById("data-hub-file-input") as HTMLInputElement;
    fireEvent.change(fileInput, {
      target: { files: [new File([VALID_OFX_SAMPLE], "extrato.ofx", { type: "application/xml" })] },
    });
    const instInput = (await screen.findByLabelText(/Instituição externa/i)) as HTMLInputElement;
    await waitFor(() => expect(instInput.value).toBe("0341"));
    fireEvent.click(screen.getByRole("checkbox"));

    fireEvent.click(screen.getByRole("button", { name: /Salvar staging para revisão/i }));
    expect(await screen.findByText(/Resolução explícita de conflitos/i)).toBeTruthy();

    // Divergence selector must NEVER offer ADMIT_NEW
    const divSelect = document.getElementById("dec-action-fp-div-3") as HTMLSelectElement;
    expect(Array.from(divSelect.options).map((o) => o.value)).not.toContain("ADMIT_NEW");

    // Operational confirmation button MUST stay disabled when server gate is closed
    const blockedBtn = screen.getByRole("button", {
      name: /Confirmação bloqueada pelo servidor/i,
    }) as HTMLButtonElement;
    expect(blockedBtn.disabled).toBe(true);

    // Submit explicit conflict decisions
    fireEvent.change(document.getElementById("dec-action-fp-prob-2") as HTMLSelectElement, {
      target: { value: "ADMIT_NEW" },
    });
    fireEvent.change(document.getElementById("dec-reason-fp-prob-2") as HTMLInputElement, {
      target: { value: "Corrida distinta confirmada" },
    });
    fireEvent.change(divSelect, { target: { value: "KEEP_EXISTING" } });
    fireEvent.change(document.getElementById("dec-reason-fp-div-3") as HTMLInputElement, {
      target: { value: "Manter valor conciliado" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Registrar decisões/i }));
    expect(await screen.findByText(/Histórico auditável de decisões/i)).toBeTruthy();
  });
});
