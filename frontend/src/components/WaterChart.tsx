import { useTranslation } from "react-i18next";
import {
  Area,
  AreaChart,
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { useFormat } from "../hooks/useFormat";
import type { DailyPoint } from "../types";
import { AXIS, findToday, GRID, hoveredDay, LegendItem, MARGIN, TODAY_LINE, TooltipCard, Y_AXIS_WIDTH } from "./chartKit";
import { Panel } from "./Panel";

const RAIN = "var(--color-rain)";
const ET0 = "var(--color-et0)";
const BALANCE = "var(--color-forest-600)";
const SYNC_ID = "water-balance";

/** Daily flows and the running balance differ in scale, so each gets its own plot. */
export function WaterChart({ daily }: { daily: DailyPoint[] }) {
  const { t } = useTranslation();
  const format = useFormat();
  const today = findToday(daily);
  const millimetres = (value: number) => `${format.number(value)} ${t("units.mm")}`;

  const tooltip = (
    <Tooltip
      cursor={{ fill: "var(--color-forest-50)", stroke: "var(--color-forest-300)" }}
      content={(props) => {
        const day = hoveredDay(props);
        if (!day) return null;
        return (
          <TooltipCard
            title={format.weekday(day.date)}
            rows={[
              { label: t("charts.rain"), value: millimetres(day.precipitation), color: RAIN },
              { label: t("charts.et0"), value: millimetres(day.et0), color: ET0 },
              { label: t("charts.balance"), value: millimetres(day.water_balance) },
              { label: t("charts.cumulative"), value: millimetres(day.water_balance_cum), color: BALANCE },
            ]}
          />
        );
      }}
    />
  );
  const xAxis = (
    // Both plots use a band scale, so their days line up.
    <XAxis dataKey="date" scale="band" {...AXIS} tickFormatter={format.day} minTickGap={12} />
  );
  const yAxis = <YAxis {...AXIS} width={Y_AXIS_WIDTH} tickFormatter={(value: number) => format.number(value)} />;

  return (
    <Panel
      title={t("charts.waterTitle")}
      subtitle={t("charts.waterSubtitle")}
      className="lg:col-span-7"
      aside={
        <ul className="flex gap-4 text-sm text-muted">
          <LegendItem
            swatch={<span aria-hidden className="size-3 rounded-sm" style={{ backgroundColor: RAIN }} />}
          >
            {t("charts.rain")}
          </LegendItem>
          <LegendItem
            swatch={<span aria-hidden className="h-0.5 w-4 rounded" style={{ backgroundColor: ET0 }} />}
          >
            {t("charts.et0")}
          </LegendItem>
        </ul>
      }
    >
      <div className="h-52">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={daily} margin={MARGIN} syncId={SYNC_ID}>
            <CartesianGrid {...GRID} />
            {xAxis}
            {yAxis}
            {tooltip}
            <Bar dataKey="precipitation" fill={RAIN} maxBarSize={24} radius={[4, 4, 0, 0]} isAnimationActive={false} />
            {today && (
              <ReferenceLine
                x={today}
                {...TODAY_LINE}
                label={{ value: t("charts.today"), position: "top", fill: "var(--color-ink)", fontSize: 12 }}
              />
            )}
            <Line dataKey="et0" stroke={ET0} strokeWidth={2} dot={false} isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-3 text-sm text-muted">{t("charts.cumulativeSubtitle")}</p>
      <div className="h-36">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={daily} margin={{ ...MARGIN, top: 8 }} syncId={SYNC_ID}>
            <CartesianGrid {...GRID} />
            {xAxis}
            {yAxis}
            {tooltip}
            <ReferenceLine y={0} stroke="#c2ccc8" />
            {today && <ReferenceLine x={today} {...TODAY_LINE} />}
            <Area
              dataKey="water_balance_cum"
              stroke={BALANCE}
              strokeWidth={2}
              fill={BALANCE}
              fillOpacity={0.1}
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </Panel>
  );
}
