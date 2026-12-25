import { useTranslation } from "react-i18next";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { useFormat } from "../hooks/useFormat";
import { RISK_LEVELS, SEVERITY } from "../lib/severity";
import type { DailyPoint, Disease, RiskThresholds } from "../types";
import { AXIS, findToday, GRID, hoveredDay, LegendItem, MARGIN, TODAY_LINE, TooltipCard, Y_AXIS_WIDTH } from "./chartKit";
import { Panel } from "./Panel";
import { RiskBadge } from "./RiskBadge";

const LINE_COLOR = "var(--color-forest-900)";

interface RiskChartProps {
  daily: DailyPoint[];
  disease: Disease;
  thresholds: RiskThresholds;
}

export function RiskChart({ daily, disease, thresholds }: RiskChartProps) {
  const { t } = useTranslation();
  const format = useFormat();
  const today = findToday(daily);
  const bounds = [0, thresholds.moderate, thresholds.high, thresholds.critical, 100];

  // Today belongs to both series, so the solid and dashed segments meet.
  const points = daily.map((day) => ({
    ...day,
    observed: !day.is_forecast || day.date === today ? day.risk_score : null,
    predicted: day.is_forecast ? day.risk_score : null,
  }));

  const line = {
    type: "linear",
    stroke: LINE_COLOR,
    strokeWidth: 2,
    dot: { r: 3, fill: LINE_COLOR, strokeWidth: 0, strokeDasharray: "" },
    activeDot: { r: 5, stroke: "white", strokeWidth: 2 },
    isAnimationActive: false,
  } as const;

  return (
    <Panel
      title={t("charts.riskTitle")}
      subtitle={t("charts.riskSubtitle", { disease: t(`diseases.${disease}`) })}
      className="lg:col-span-7"
    >
      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={MARGIN}>
            {RISK_LEVELS.map((level, index) => (
              <ReferenceArea
                key={level}
                y1={bounds[index]}
                y2={bounds[index + 1]}
                fill={SEVERITY[level].color}
                fillOpacity={0.13}
                strokeOpacity={0}
              />
            ))}
            <CartesianGrid {...GRID} stroke="white" />
            <XAxis dataKey="date" {...AXIS} tickFormatter={format.day} minTickGap={12} />
            <YAxis {...AXIS} width={Y_AXIS_WIDTH} domain={[0, 100]} ticks={bounds} />
            <Tooltip
              content={(props) => {
                const day = hoveredDay(props);
                if (!day) return null;
                const rows = [{ label: t("charts.score"), value: format.number(day.risk_score, 0) }];
                if (day.wet_period_hours) {
                  rows.push({
                    label: t("charts.wetHours"),
                    value: `${format.number(day.wet_period_hours)} ${t("units.hours")}`,
                  });
                }
                if (day.wet_period_temp !== null) {
                  rows.push({
                    label: t("charts.wetTemp"),
                    value: `${format.number(day.wet_period_temp)} ${t("units.celsius")}`,
                  });
                }
                return (
                  <TooltipCard title={format.weekday(day.date)} rows={rows}>
                    <div className="mb-1">
                      <RiskBadge level={day.risk_level} />
                    </div>
                  </TooltipCard>
                );
              }}
            />
            <Line {...line} dataKey="observed" />
            <Line {...line} dataKey="predicted" strokeDasharray="5 4" />
            {today && (
              <ReferenceLine
                x={today}
                {...TODAY_LINE}
                label={{ value: t("charts.today"), position: "top", fill: "var(--color-ink)", fontSize: 12 }}
              />
            )}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
        <LegendItem swatch={<LineSwatch />}>{t("charts.history")}</LegendItem>
        <LegendItem swatch={<LineSwatch dashed />}>{t("charts.forecast")}</LegendItem>
        {RISK_LEVELS.map((level) => (
          <LegendItem
            key={level}
            swatch={
              <span
                aria-hidden
                className="size-3 rounded-sm"
                style={{ backgroundColor: `color-mix(in srgb, ${SEVERITY[level].color} 35%, white)` }}
              />
            }
          >
            {t(`levels.${level}`)}
          </LegendItem>
        ))}
      </ul>
    </Panel>
  );
}

function LineSwatch({ dashed = false }: { dashed?: boolean }) {
  return (
    <svg aria-hidden width="20" height="4">
      <line
        x1="0"
        x2="20"
        y1="2"
        y2="2"
        stroke={LINE_COLOR}
        strokeWidth="2"
        strokeDasharray={dashed ? "5 3" : undefined}
      />
    </svg>
  );
}
