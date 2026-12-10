import { describe, expect, it, vi } from "vitest";

const redirectMock = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ redirect: redirectMock }));

import PositionsPage from "./page";

describe("legacy positions deep link", () => {
  it("uses the mounted allocation journey instead of a missing API", () => {
    PositionsPage();
    expect(redirectMock).toHaveBeenCalledExactlyOnceWith("/wealth/allocation");
  });
});
