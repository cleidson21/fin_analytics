import { describe, expect, it } from "vitest";
import {
  formatBrDate,
  formatBrDateTime,
  formatBrDecimal,
  formatIndicatorValue,
  formatSmartQuantity,
  sumExactDecimalStrings,
  translateAvailability,
  translateBackupState,
  translateFreshness,
  translateImportStatus,
  translateIncomeEventState,
  translateReason,
  translateSyncState,
} from "./formatters";

describe("pt-BR formatters & technical translators", () => {
  it("formats ISO dates and timestamps into DD/MM/YYYY", () => {
    expect(formatBrDate("2026-12-02")).toBe("02/12/2026");
    expect(formatBrDate("2026-12-02T10:30:00Z")).toBe("02/12/2026");
    expect(formatBrDate("2026-11")).toBe("11/2026");
    expect(formatBrDate(null)).toBe("—");
    expect(formatBrDateTime("2026-12-02T10:30:00Z")).toBe("02/12/2026 10:30");
  });

  it("formats decimal strings without float drift", () => {
    expect(formatBrDecimal("13.75")).toBe("13,75");
    expect(formatBrDecimal("1248750.40")).toBe("1.248.750,40");
    expect(formatBrDecimal("-0.05")).toBe("-0,05");
  });

  it("formats quantities cleanly without noisy trailing zeros while preserving crypto precision", () => {
    expect(formatSmartQuantity("120.00000000")).toBe("120");
    expect(formatSmartQuantity("1000.00000000")).toBe("1.000");
    expect(formatSmartQuantity("12.50000000")).toBe("12,50");
    expect(formatSmartQuantity("12.55000000")).toBe("12,55");
    expect(formatSmartQuantity("0.01542800")).toBe("0,015428");
    expect(formatSmartQuantity("0.00012345")).toBe("0,00012345");
    expect(formatSmartQuantity(null)).toBe("—");
  });

  it("sums exact decimal strings with BigInt scaling without float drift", () => {
    expect(sumExactDecimalStrings(["0.1", "0.2"])).toBe("0.30");
    expect(sumExactDecimalStrings(["220.40", "85.60"])).toBe("306.00");
    expect(sumExactDecimalStrings(["100", "0.125", "-0.025"])).toBe("100.100");
    expect(sumExactDecimalStrings([])).toBe("0.00");
  });

  it("translates verified units and keeps unknown units verbatim", () => {
    expect(formatIndicatorValue("13.75", "PERCENT_PER_YEAR")).toBe("13,75% a.a.");
    expect(formatIndicatorValue("0.42", "PERCENT_PER_MONTH")).toBe("0,42% a.m.");
    expect(formatIndicatorValue("15.00", "PERCENT")).toBe("15,00%");
    expect(formatIndicatorValue("5.1234", "BRL_PER_USD")).toBe("R$ 5,1234");
    expect(formatIndicatorValue("42.50", "POINTS_CUSTOM")).toBe("42,50 POINTS_CUSTOM");
    expect(formatIndicatorValue(null, "PERCENT_PER_YEAR")).toBe("Sem observação");
  });

  it("translates technical status codes while separating sync completion from freshness", () => {
    expect(translateFreshness("UNKNOWN")).toBe("Atualidade não confirmada");
    expect(translateFreshness("STALE")).toBe("Defasado");
    expect(translateSyncState("SUCCESS")).toBe("Sincronização concluída");
    expect(translateAvailability("PARTIAL")).toBe("Parcial");
    expect(translateAvailability("NO_OBSERVATIONS")).toBe("Sem registros");
    expect(translateAvailability("EVIDENCE_REQUIRED")).toBe("Informações pendentes");
    expect(translateIncomeEventState("MYPROFIT_RECORDED_PAST")).toContain("MyProfit");
    expect(translateIncomeEventState("FUTURE_DATED_NOT_OFFICIAL_ANNOUNCEMENT")).toContain(
      "não é anúncio oficial",
    );
    expect(translateReason("ORIGINAL_PURCHASE_ID_NOT_PRESERVED")).toContain(
      "identificador da compra original",
    );
    expect(translateBackupState("MANUAL_INVENTORY_AVAILABLE_ON_REQUEST")).toBe(
      "Inventário disponível sob consulta",
    );
    expect(translateImportStatus("PARTIAL")).toBe("Confirmação parcial");
    expect(translateImportStatus("FAILED")).toBe("Falha técnica");
    expect(translateImportStatus("CANCELLED")).toBe("Descartada");
  });
});
