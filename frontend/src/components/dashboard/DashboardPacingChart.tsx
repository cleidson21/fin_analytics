"use client";

import { useEffect, useRef, useState } from "react";
import { CartesianGrid, Line, LineChart, Tooltip, XAxis, YAxis } from "recharts";

import { formatCurrency } from "@/lib/utils";

export interface DailyPacingPoint {
  date: string;
  current_amount: number | null;
  previous_amount: number | null;
}

function formatShortDay(value: string) {
  const parts = value.split("-");
  return parts.length === 3 ? parts[2] : value;
}

export function DashboardPacingChart({
  data,
  showCurrent,
  showPrevious,
}: {
  data: DailyPacingPoint[];
  showCurrent: boolean;
  showPrevious: boolean;
}) {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const [width, setWidth] = useState(0);

  useEffect(() => {
    const node = wrapRef.current;
    if (!node) return;
    const resize = () => setWidth(Math.max(0, Math.floor(node.clientWidth)));
    resize();
    const observer = new ResizeObserver(() => resize());
    observer.observe(node);
    return () => observer.disconnect();
  }, [data.length]);

  const resolvedWidth = width > 0 ? width : 300;

  return (
    <div ref={wrapRef} className="mt-3 w-full min-w-0">
      <LineChart
        width={resolvedWidth}
        height={128}
        data={data}
        margin={{ top: 8, right: 8, bottom: 0, left: -16 }}
      >
        <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" vertical={false} />
        <XAxis
          dataKey="date"
          tickFormatter={formatShortDay}
          tick={{ fill: "var(--chart-axis)", fontSize: 11 }}
          axisLine={false}
          tickLine={false}
        />
        <YAxis
          tickFormatter={(v: number) => (v >= 1000 ? `${(v / 1000).toFixed(0)}k` : String(v))}
          tick={{ fill: "var(--chart-axis)", fontSize: 11 }}
          axisLine={false}
          tickLine={false}
          width={44}
        />
        <Tooltip
          contentStyle={{
            backgroundColor: "var(--popover)",
            borderColor: "var(--border)",
            borderRadius: "0.625rem",
            fontSize: "12px",
            color: "var(--popover-foreground)",
          }}
          formatter={(value, name) => [
            typeof value === "number" ? formatCurrency(value) : "Indisponível",
            name === "current_amount" ? "Este mês" : "Mês passado",
          ]}
          labelFormatter={(label) => `Dia ${formatShortDay(String(label))}`}
        />
        {showCurrent && (
          <Line
            type="monotone"
            dataKey="current_amount"
            stroke="var(--financial-positive)"
            dot={false}
            activeDot={{ r: 4, strokeWidth: 0 }}
            strokeWidth={2}
            isAnimationActive={false}
          />
        )}
        {showPrevious && (
          <Line
            type="monotone"
            dataKey="previous_amount"
            stroke="var(--muted-foreground)"
            strokeOpacity={0.65}
            dot={false}
            activeDot={{ r: 3, strokeWidth: 0 }}
            strokeWidth={1.5}
            strokeDasharray="4 4"
            isAnimationActive={false}
          />
        )}
      </LineChart>
    </div>
  );
}
