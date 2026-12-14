// @vitest-environment jsdom
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { ContextualHelp } from "./ContextualHelp";

afterEach(cleanup);

describe("ContextualHelp", () => {
  it("opens on click, displays title, content and technical note, and closes via accessible button", () => {
    render(
      <ContextualHelp
        label="Ajuda sobre cobertura"
        title="Cobertura parcial"
        technicalNote="PARTIAL_COVERAGE"
      >
        <p>A carteira observada não equivale ao patrimônio consolidado.</p>
      </ContextualHelp>,
    );

    const trigger = screen.getByRole("button", { name: "Ajuda sobre cobertura" });
    expect(trigger.getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByText(/A carteira observada/)).toBeNull();

    fireEvent.click(trigger);
    expect(trigger.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText("Cobertura parcial")).toBeTruthy();
    expect(screen.getByText(/A carteira observada/)).toBeTruthy();
    expect(screen.getByText("PARTIAL_COVERAGE")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Fechar ajuda" }));
    expect(screen.queryByText(/A carteira observada/)).toBeNull();
  });

  it("opens on focus in tooltip variant for keyboard users", () => {
    render(
      <ContextualHelp variant="tooltip" label="Ajuda sobre atualidade">
        <p>Sincronização concluída não comprova atualidade econômica.</p>
      </ContextualHelp>,
    );

    const trigger = screen.getByRole("button", { name: "Ajuda sobre atualidade" });
    fireEvent.focus(trigger);
    expect(screen.getByText(/Sincronização concluída não comprova/)).toBeTruthy();
  });
});
