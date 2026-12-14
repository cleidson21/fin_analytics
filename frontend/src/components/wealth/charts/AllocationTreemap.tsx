import { MeasuredChart } from "@/components/charts/MeasuredChart";
import { Treemap, Tooltip } from "recharts";
import { formatCurrency } from "@/lib/utils";

interface TreemapNode {
  name: string;
  size: number;
  fill: string;
  peso?: number; // Percentual na carteira (0-100)
  formattedValue?: string;
  shareLabel?: string;
  [key: string]: unknown;
}

interface AllocationTreemapProps {
  data: TreemapNode[];
}

interface CustomizedContentProps {
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  name?: string;
  fill?: string;
  peso?: number;
  shareLabel?: string;
}

const CustomizedContent = (props: CustomizedContentProps) => {
  const { x = 0, y = 0, width = 0, height = 0, name = "", fill = "", peso, shareLabel } = props;

  // Se a caixa for muito pequena, não renderiza texto
  const showText = width > 54 && height > 36;
  
  // Truncar textos muito longos com base na largura disponível (aprox. 7 pixels por caractere)
  const maxChars = Math.max(3, Math.floor(width / 7.5));
  const displayName = name.length > maxChars ? name.substring(0, maxChars - 2) + ".." : name;
  const displayShare =
    shareLabel ?? (peso !== undefined ? `${peso.toFixed(1).replace(".", ",")}%` : undefined);

  return (
    <g>
      <rect
        x={x}
        y={y}
        width={width}
        height={height}
        fill={fill}
        stroke="var(--card)"
        strokeWidth={2}
        rx={4}
        className="cursor-pointer transition-all duration-200 hover:brightness-110"
      />
      {showText && (
        <>
          <text
            x={x + width / 2}
            y={y + height / 2 - (displayShare && height > 45 ? 6 : 0)}
            textAnchor="middle"
            fill="#09090b"
            stroke="none"
            fontSize={Math.min(12.5, height / 3)}
            fontWeight={600}
            className="pointer-events-none select-none"
          >
            {displayName}
          </text>
          {displayShare && height > 45 && (
            <text
              x={x + width / 2}
              y={y + height / 2 + 10}
              textAnchor="middle"
              fill="rgba(9,9,11,0.78)"
              stroke="none"
              fontSize={10.5}
              fontWeight={500}
              className="pointer-events-none select-none"
            >
              {displayShare}
            </text>
          )}
        </>
      )}
    </g>
  );
};

export function AllocationTreemap({ data }: AllocationTreemapProps) {
  if (!data || data.length === 0) return null;

  return (
    <MeasuredChart width="100%" height="100%" minWidth={1} minHeight={1}>
      <Treemap
        data={data}
        dataKey="size"
        aspectRatio={4 / 3}
        stroke="var(--card)"
        fill="#10b981"
        isAnimationActive={false}
        content={<CustomizedContent />}
      >
        <Tooltip
          content={({ payload }) => {
            if (payload && payload.length > 0) {
              const node = payload[0].payload as TreemapNode & { value?: number };
              const displayValue =
                node.formattedValue ?? formatCurrency(node.value ?? node.size);
              const displayShare =
                node.shareLabel ??
                (node.peso !== undefined ? `${node.peso.toFixed(1).replace(".", ",")}%` : null);
              return (
                <div className="rounded-xl border border-border bg-popover p-3 text-popover-foreground shadow-xl">
                  <p className="mb-1 text-sm font-semibold">{node.name}</p>
                  <p className="text-xs text-muted-foreground">Valor: {displayValue}</p>
                  {displayShare && (
                    <p className="mt-0.5 text-xs text-muted-foreground">
                      Participação: {displayShare}
                    </p>
                  )}
                </div>
              );
            }
            return null;
          }}
        />
      </Treemap>
    </MeasuredChart>
  );
}
