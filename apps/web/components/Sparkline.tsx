"use client";

type Point = [number, number]; // [timestamp, value]

export default function Sparkline({
  points,
  width = 280,
  height = 60,
  stroke = "#0ea5e9",
}: {
  points: Point[];
  width?: number;
  height?: number;
  stroke?: string;
}) {
  if (!points || points.length === 0) {
    return (
      <div
        className="rounded bg-muted/40 text-xs text-muted-foreground flex items-center justify-center"
        style={{ width, height }}
      >
        no data
      </div>
    );
  }
  const xs = points.map((p) => p[0]);
  const ys = points.map((p) => p[1]);
  const xmin = Math.min(...xs);
  const xmax = Math.max(...xs);
  const ymin = Math.min(...ys);
  const ymax = Math.max(...ys);
  const xr = xmax - xmin || 1;
  const yr = ymax - ymin || 1;
  const pad = 4;
  const path = points
    .map(([t, v], i) => {
      const x = pad + ((t - xmin) / xr) * (width - pad * 2);
      const y = height - pad - ((v - ymin) / yr) * (height - pad * 2);
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  const last = ys[ys.length - 1];
  return (
    <svg width={width} height={height} className="rounded bg-muted/30">
      <path d={path} fill="none" stroke={stroke} strokeWidth={1.5} />
      <text x={width - 6} y={14} textAnchor="end" fontSize={10} fill="#64748b">
        {last.toFixed(2)}
      </text>
    </svg>
  );
}
