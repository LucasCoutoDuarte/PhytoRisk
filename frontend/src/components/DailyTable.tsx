import { Download } from "lucide-react";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { useFormat } from "../hooks/useFormat";
import { exportUrl } from "../services/api";
import type { Crop, DailyPoint, Place } from "../types";
import { Panel } from "./Panel";
import { RiskBadge } from "./RiskBadge";

const BUTTON =
  "inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-forest-50";

interface DailyTableProps {
  daily: DailyPoint[];
  place: Place;
  crop: Crop;
}

export function DailyTable({ daily, place, crop }: DailyTableProps) {
  const { t } = useTranslation();
  const format = useFormat();
  const tableId = useId();
  const [open, setOpen] = useState(false);

  const columns: { label: string; value: (day: DailyPoint) => string }[] = [
    { label: t("table.lwd"), value: (day) => format.number(day.lwd_hours) },
    {
      label: t("table.tempRange"),
      value: (day) => `${format.number(day.temp_min)} / ${format.number(day.temp_max)}`,
    },
    { label: t("table.rain"), value: (day) => format.number(day.precipitation) },
    { label: t("table.et0"), value: (day) => format.number(day.et0) },
    { label: t("table.cumulative"), value: (day) => format.signed(day.water_balance_cum) },
    { label: t("table.vpd"), value: (day) => format.number(day.vpd_mean, 2) },
    { label: t("table.gdd"), value: (day) => format.number(day.gdd_cum) },
  ];

  return (
    <Panel
      title={t("table.title")}
      aside={
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            aria-expanded={open}
            aria-controls={tableId}
            onClick={() => setOpen((value) => !value)}
            className={BUTTON}
          >
            {t(open ? "table.hide" : "table.show")}
          </button>
          <a className={BUTTON} href={exportUrl(place, crop, "csv")} download>
            <Download aria-hidden size={15} />
            {t("table.exportCsv")}
          </a>
          <a className={BUTTON} href={exportUrl(place, crop, "json")} download>
            <Download aria-hidden size={15} />
            {t("table.exportJson")}
          </a>
        </div>
      }
    >
      <div id={tableId} hidden={!open} className="overflow-x-auto">
        <table className="w-full text-sm whitespace-nowrap">
          <thead className="text-muted">
            <tr className="border-b border-line">
              <th scope="col" className="py-2 pr-4 text-left font-medium">
                {t("charts.date")}
              </th>
              <th scope="col" className="px-4 py-2 text-left font-medium">
                {t("table.risk")}
              </th>
              {columns.map((column) => (
                <th key={column.label} scope="col" className="px-4 py-2 text-right font-medium">
                  {column.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {daily.map((day) => (
              <tr key={day.date} className="border-b border-line last:border-0">
                <th scope="row" className="py-1.5 pr-4 text-left font-medium">
                  {format.weekday(day.date)}
                </th>
                <td className="px-4 py-1.5">
                  <span className="mr-2 inline-block w-7 text-right tabular-nums">
                    {format.number(day.risk_score, 0)}
                  </span>
                  <RiskBadge level={day.risk_level} />
                </td>
                {columns.map((column) => (
                  <td key={column.label} className="px-4 py-1.5 text-right tabular-nums">
                    {column.value(day)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}
