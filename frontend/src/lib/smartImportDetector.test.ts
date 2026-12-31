// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest";

import {
  analyzeSmartImportBytes,
  computeHeaderFingerprint,
} from "./smartImportDetector";
import {
  deleteSavedCsvLayout,
  findSavedCsvLayout,
  loadSavedCsvLayouts,
  saveApprovedCsvLayout,
} from "./smartImportLayoutMemory";

const enc = (text: string) => new TextEncoder().encode(text);

describe("smartImportDetector (Smart Import 01 — P1/P2/P3)", () => {
  it("detects OFX XML bank statement with institution name, account, currency, and period", () => {
    const ofxXml = `<?xml version="1.0" encoding="UTF-8"?>
<OFX>
  <SIGNONMSGSRSV1><SONRS><FI><ORG>ITAU</ORG><FID>0341</FID></FI></SONRS></SIGNONMSGSRSV1>
  <BANKMSGSRSV1><STMTTRNRS><STMTRS>
    <CURDEF>BRL</CURDEF>
    <BANKACCTFROM><BANKID>0341</BANKID><ACCTID>12345-6</ACCTID><ACCTTYPE>CHECKING</ACCTTYPE></BANKACCTFROM>
    <BANKTRANLIST>
      <DTSTART>20261201</DTSTART><DTEND>20261215</DTEND>
      <STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261205</DTPOSTED><TRNAMT>-89.90</TRNAMT><FITID>FIT-1</FITID><MEMO>Mercado</MEMO></STMTTRN>
    </BANKTRANLIST>
  </STMTRS></STMTTRNRS></BANKMSGSRSV1>
</OFX>`;

    const result = analyzeSmartImportBytes(enc(ofxXml), "extrato-itau.ofx");
    expect(result.documentKind).toBe("BANK_STATEMENT");
    expect(result.format).toBe("OFX_XML");
    expect(result.confidence).toBe("HIGH");
    expect(result.ambiguities).toHaveLength(0);
    expect(result.ofx?.institutionCode).toBe("0341");
    expect(result.ofx?.institutionDisplayName).toBe("Itaú Unibanco");
    expect(result.ofx?.externalAccountId).toBe("12345-6");
    expect(result.ofx?.currency).toBe("BRL");
    expect(result.ofx?.statementStartDate).toBe("2026-12-01");
    expect(result.ofx?.statementEndDate).toBe("2026-12-15");
    expect(result.ofx?.estimatedEntries).toBe(1);
    expect(result.recommendedRoute).toBeNull();
  });

  it("detects OFX SGML legacy credit card bill with cp1252 charset", () => {
    const sgml = `OFXHEADER:100
DATA:OFXSGML
VERSION:102
CHARSET:1252
<OFX>
<SIGNONMSGSRSV1><SONRS><FI><ORG>NUBANK</ORG><FID>0260</FID></FI></SONRS></SIGNONMSGSRSV1>
<CREDITCARDMSGSRSV1><CCSTMTTRNRS><CCSTMTRS>
<CURDEF>BRL
<CCACCTFROM><ACCTID>CARTAO-9999
<BANKTRANLIST>
<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20261214<TRNAMT>-45.00<FITID>CC-1<MEMO>Padaria
</BANKTRANLIST>
</CCSTMTRS></CCSTMTTRNRS></CREDITCARDMSGSRSV1>
</OFX>`;

    const result = analyzeSmartImportBytes(enc(sgml), "fatura-nubank.ofx");
    expect(result.documentKind).toBe("CREDIT_CARD_BILL");
    expect(result.format).toBe("OFX_SGML");
    expect(result.encoding).toBe("cp1252");
    expect(result.ofx?.institutionDisplayName).toBe("Nubank");
    expect(result.ofx?.externalAccountId).toBe("CARTAO-9999");
  });

  it("flags multi-account OFX explicitly as ambiguous/unsupported", () => {
    const multiOfx = `<OFX>
<BANKMSGSRSV1>
  <STMTRS><BANKACCTFROM><ACCTID>111</ACCTID></BANKACCTFROM></STMTRS>
  <STMTRS><BANKACCTFROM><ACCTID>222</ACCTID></BANKACCTFROM></STMTRS>
</BANKMSGSRSV1>
</OFX>`;

    const result = analyzeSmartImportBytes(enc(multiOfx), "multi.ofx");
    expect(result.ofx?.multiAccountDetected).toBe(true);
    expect(result.ambiguities.some((a) => a.code === "MULTI_ACCOUNT_OFX_DETECTED")).toBe(true);
  });

  it("detects BR semicolon CSV with unambiguous day > 12 and comma decimal", () => {
    const csv = [
      "Data;Descrição;Valor;Identificador",
      "18/12/2026;Supermercado;-1.234,56;ID-01",
      "21/12/2026;Salário;5.000,00;ID-02",
    ].join("\n");

    const result = analyzeSmartImportBytes(enc(csv), "extrato-br.csv");
    expect(result.documentKind).toBe("BANK_STATEMENT");
    expect(result.format).toBe("CSV_VERSIONED");
    expect(result.confidence).toBe("HIGH");
    expect(result.ambiguities).toHaveLength(0);
    expect(result.csv?.delimiter).toBe(";");
    expect(result.csv?.decimalSeparator).toBe(",");
    expect(result.csv?.thousandsSeparator).toBe(".");
    expect(result.csv?.dateFormat).toBe("%d/%m/%Y");
    expect(result.csv?.mapping.dateColumn).toBe("Data");
    expect(result.csv?.mapping.descriptionColumn).toBe("Descrição");
    expect(result.csv?.mapping.amountColumn).toBe("Valor");
    expect(result.csv?.mapping.fitidColumn).toBe("Identificador");
    expect(result.csv?.matchedPresetId).toBe("br.bank.semicolon_br.v1");
  });

  it("detects ISO Nubank-style CSV as credit card bill with dot decimal", () => {
    const csv = [
      "date,title,amount",
      "2026-12-10,Restaurante,-72.40",
      "2026-12-14,Farmacia,-31.10",
    ].join("\n");

    const result = analyzeSmartImportBytes(enc(csv), "nubank-fatura.csv");
    expect(result.documentKind).toBe("CREDIT_CARD_BILL");
    expect(result.confidence).toBe("HIGH");
    expect(result.csv?.delimiter).toBe(",");
    expect(result.csv?.decimalSeparator).toBe(".");
    expect(result.csv?.dateFormat).toBe("%Y-%m-%d");
    expect(result.csv?.mapping.descriptionColumn).toBe("title");
  });

  it("flags DATE_FORMAT_AMBIGUOUS when all slash dates have day and month <= 12 and AMOUNT_DECIMAL_AMBIGUOUS on 1,234", () => {
    const csv = [
      "data;descricao;valor",
      "03/04/2026;Compra A;1,234",
      "05/06/2026;Compra B;2,500",
    ].join("\n");

    const result = analyzeSmartImportBytes(enc(csv), "ambiguo.csv");
    expect(result.ambiguities.some((a) => a.code === "DATE_FORMAT_AMBIGUOUS")).toBe(true);
    expect(result.ambiguities.some((a) => a.code === "AMOUNT_DECIMAL_AMBIGUOUS")).toBe(true);
    expect(result.confidence).toBe("MEDIUM");
  });

  it("routes MyProfit Evolucao, Proventos, and Ativos to /governance/imports instead of generic preview", () => {
    const evolucao = analyzeSmartImportBytes(
      enc("Data;Patrimônio\n2026-11;120000,00\n2026-12;125000,00"),
      "evolucao.csv",
    );
    expect(evolucao.documentKind).toBe("MYPROFIT_EVOLUCAO");
    expect(evolucao.recommendedRoute).toBe("/governance/imports");

    const proventos = analyzeSmartImportBytes(
      enc("Ativo;Tipo;Data pgto.;Data COM;Valor por cota;Cotas;Recebido\nPETR4;Dividendo;10/12/2026;01/12/2026;1,20;100;120,00"),
      "proventos.csv",
    );
    expect(proventos.documentKind).toBe("MYPROFIT_PROVENTOS");
    expect(proventos.recommendedRoute).toBe("/governance/imports");

    const ativos = analyzeSmartImportBytes(
      enc("Ativo;Quantidade;Preço médio;Saldo\nITUB4;200;30,00;6400,00"),
      "ativos.csv",
    );
    expect(ativos.documentKind).toBe("MYPROFIT_ATIVOS");
    expect(ativos.recommendedRoute).toBe("/governance/imports");
  });

  it("returns UNKNOWN for empty or unrecognized files without inventing financial interpretations", () => {
    const empty = analyzeSmartImportBytes(new Uint8Array(0), "vazio.csv");
    expect(empty.documentKind).toBe("UNKNOWN");
    expect(empty.confidence).toBe("LOW");

    const unknown = analyzeSmartImportBytes(enc("plain random binary text without structure"), "notes.bin");
    expect(unknown.documentKind).toBe("UNKNOWN");
    expect(unknown.format).toBeNull();
  });
});

describe("smartImportLayoutMemory (Smart Import 01 — P2 governance & privacy)", () => {
  const ownerA = "11111111-1111-4111-8111-111111111111";
  const ownerB = "22222222-2222-4222-8222-222222222222";
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("saves, finds, and deletes structural CSV layout metadata without storing financial data", () => {
    const fp = computeHeaderFingerprint(["Data", "Descrição", "Valor"], ";");
    const saved = saveApprovedCsvLayout(ownerA, {
      headerFingerprint: fp,
      label: "Extrato BR Padrão",
      layoutId: "br.bank.semicolon_br.v1",
      delimiter: ";",
      decimalSeparator: ",",
      thousandsSeparator: ".",
      dateFormat: "%d/%m/%Y",
      encoding: "utf-8",
      mapping: {
        dateColumn: "Data",
        amountColumn: "Valor",
        descriptionColumn: "Descrição",
        fitidColumn: "",
        typeColumn: "",
        currencyColumn: "",
      },
    });

    expect(saved.headerFingerprint).toBe(fp);
    expect(findSavedCsvLayout(ownerA, fp)?.label).toBe("Extrato BR Padrão");
    expect(loadSavedCsvLayouts(ownerA)).toHaveLength(1);
    expect(findSavedCsvLayout(ownerB, fp)).toBeNull();
    expect(loadSavedCsvLayouts(ownerB)).toHaveLength(0);

    // Ensure raw storage contains ONLY structural keys (no statements, amounts, account numbers, or credentials)
    const raw = window.localStorage.getItem(`finanalytics.smart_import.layouts.v2.${ownerA}`) ?? "";
    expect(raw).not.toContain("account");
    expect(raw).not.toContain("token");
    expect(raw).not.toContain("balance");

    deleteSavedCsvLayout(ownerA, fp);
    expect(findSavedCsvLayout(ownerA, fp)).toBeNull();
    expect(loadSavedCsvLayouts(ownerA)).toHaveLength(0);
  });
});
