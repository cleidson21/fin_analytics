import { MeasuredChart } from "@/components/charts/MeasuredChart";
import { PieChart, Pie, Cell, Tooltip } from "recharts";
import { formatCurrency } from "@/lib/utils";

interface AllocationDonutProps {
  data: {
    name: string;
    value: number;
    color: string;
    formattedValue?: string;
    shareLabel?: string;
  }[];
}

// Custom tooltip inline para o donut (payload vem como entrada pelo Pie)
const DonutTooltip = ({ active, payload }: Record<string, unknown>) => {
  if (!active || !Array.isArray(payload) || payload.length === 0) return null;
  const d = payload[0].payload as AllocationDonutProps["data"][number];

  return (
    <div
      style={{
        backgroundColor: "var(--popover)",
        border: "1px solid var(--border)",
        borderRadius: "12px",
        padding: "12px 16px",
        boxShadow: "0 8px 32px rgba(0,0,0,0.35)",
        backdropFilter: "blur(12px)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "6px" }}>
        <div style={{ width: "10px", height: "10px", borderRadius: "50%", backgroundColor: d.color, boxShadow: `0 0 6px ${d.color}80` }} />
        <span style={{ color: "var(--foreground)", fontSize: "13px", fontWeight: 600 }}>{d.name}</span>
      </div>
      <p style={{ color: "var(--foreground)", fontSize: "14px", fontWeight: 700, margin: 0 }}>
        {d.formattedValue ?? formatCurrency(d.value)}
      </p>
      {d.shareLabel && (
        <p style={{ color: "var(--muted-foreground)", fontSize: "11px", margin: "2px 0 0 0" }}>
          Participação: {d.shareLabel}
        </p>
      )}
    </div>
  );
};

export function AllocationDonut({ data }: AllocationDonutProps) {
  if (!data || data.length === 0) return null;

  return (
    <MeasuredChart width="100%" height="100%" minWidth={1} minHeight={1}>
      <PieChart>
        <Pie
          data={data}
          cx="50%"
          cy="50%"
          innerRadius="62%"
          outerRadius="92%"
          paddingAngle={2}
          dataKey="value"
          stroke="none"
          isAnimationActive={false}
        >
          {data.map((entry, index) => (
            <Cell
              key={`cell-${index}`}
              fill={entry.color}
              style={{ filter: `drop-shadow(0 0 4px ${entry.color}40)`, cursor: "pointer" }}
            />
          ))}
        </Pie>
        <Tooltip content={<DonutTooltip />} />
      </PieChart>
    </MeasuredChart>
  );
}
