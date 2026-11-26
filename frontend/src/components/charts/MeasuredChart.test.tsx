// @vitest-environment jsdom
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import { MeasuredChart } from "./MeasuredChart";

vi.mock("recharts", () => ({
  ResponsiveContainer: ({ width, height, children }: { width: number; height: number; children: ReactNode }) =>
    <div data-testid="measured-chart" data-size={`${width}x${height}`}>{children}</div>,
}));

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("ignores unmeasured and hidden frames, then updates measured dimensions and disconnects", () => {
  let notify!: ResizeObserverCallback;
  const disconnect = vi.fn();
  vi.stubGlobal("ResizeObserver", class {
    constructor(callback: ResizeObserverCallback) { notify = callback; }
    observe() {}
    disconnect = disconnect;
  });
  const view = render(<MeasuredChart width="100%" height="100%"><span>Gráfico</span></MeasuredChart>);
  const resize = (width: number, height: number) => act(() => {
    notify([{ contentRect: { width, height } } as ResizeObserverEntry], {} as ResizeObserver);
  });
  expect(screen.queryByText("Gráfico")).toBeNull();
  resize(600.2, 300.6);
  expect(screen.getByTestId("measured-chart").dataset.size).toBe("600x300");
  resize(320.7, 240.4);
  expect(screen.getByTestId("measured-chart").dataset.size).toBe("320x240");
  resize(0, 240);
  expect(screen.queryByText("Gráfico")).toBeNull();
  resize(350, 220);
  expect(screen.getByTestId("measured-chart").dataset.size).toBe("350x220");
  view.unmount();
  expect(disconnect).toHaveBeenCalledOnce();
});
