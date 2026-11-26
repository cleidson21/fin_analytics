"use client";

import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { ResponsiveContainer } from "recharts";

type Size = { width: number; height: number };
type MeasuredChartProps = Pick<CSSProperties, "width" | "height" | "minWidth" | "minHeight"> & {
  children: ReactNode;
};

export function MeasuredChart({ children, width, height, minWidth, minHeight }: MeasuredChartProps) {
  const frame = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState<Size | null>(null);

  useEffect(() => {
    const node = frame.current;
    if (!node) return;
    const update = (width: number, height: number) => {
      const measured = { width: Math.floor(width), height: Math.floor(height) };
      setSize((previous) => {
        if (measured.width <= 0 || measured.height <= 0) return null;
        if (previous?.width === measured.width && previous.height === measured.height) return previous;
        return measured;
      });
    };
    const measure = () => {
      const { width, height } = node.getBoundingClientRect();
      update(width, height);
    };
    measure();
    if (typeof ResizeObserver === "undefined") {
      window.addEventListener("resize", measure);
      return () => window.removeEventListener("resize", measure);
    }
    const observer = new ResizeObserver(([entry]) => {
      if (entry) update(entry.contentRect.width, entry.contentRect.height);
    });
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  return (
    <div ref={frame} style={{ width, height, minWidth, minHeight, position: "relative" }}>
      {size && (
        <div className="absolute inset-0">
          <ResponsiveContainer width={size.width} height={size.height}>
            {children}
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
