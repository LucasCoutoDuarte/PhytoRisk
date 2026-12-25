import type { ReactNode } from "react";

import type { DailyPoint } from "../types";

export const AXIS = {
  tick: { fill: "var(--color-muted)", fontSize: 12 },
  tickLine: false,
  axisLine: { stroke: "#c2ccc8" },
} as const;

export const GRID = { stroke: "var(--color-line)", vertical: false } as const;
export const MARGIN = { top: 20, right: 12, bottom: 0, left: 0 } as const;
export const Y_AXIS_WIDTH = 40;

/** Props shared by every "today" reference line. */
export const TODAY_LINE = {
  stroke: "var(--color-muted)",
  strokeWidth: 1.5,
  strokeDasharray: "6 4",
} as const;

export const findToday = (daily: DailyPoint[]) => daily.find((day) => day.is_forecast)?.date;

/** Reads the hovered day from Recharts' loosely typed tooltip props. */
export function hoveredDay(props: {
  active?: boolean;
  payload?: ReadonlyArray<{ payload?: unknown }>;
}): DailyPoint | null {
  return props.active ? ((props.payload?.[0]?.payload as DailyPoint | undefined) ?? null) : null;
}

interface TooltipRow {
  label: string;
  value: string;
  color?: string;
}

interface TooltipCardProps {
  title: string;
  rows: TooltipRow[];
  children?: ReactNode;
}

export function TooltipCard({ title, rows, children }: TooltipCardProps) {
  return (
    <div className="rounded-lg border border-line bg-white px-3 py-2 text-sm text-ink shadow-lg">
      <p className="mb-1 font-semibold">{title}</p>
      {children}
      <dl className="grid grid-cols-[auto_auto] gap-x-4 gap-y-0.5">
        {rows.map((row) => (
          <div key={row.label} className="contents">
            <dt className="flex items-center gap-1.5 text-muted">
              {row.color && (
                <span
                  aria-hidden
                  className="h-0.5 w-3 rounded"
                  style={{ backgroundColor: row.color }}
                />
              )}
              {row.label}
            </dt>
            <dd className="text-right font-medium tabular-nums">{row.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export function LegendItem({ swatch, children }: { swatch: ReactNode; children: ReactNode }) {
  return (
    <li className="flex items-center gap-1.5">
      {swatch}
      {children}
    </li>
  );
}
