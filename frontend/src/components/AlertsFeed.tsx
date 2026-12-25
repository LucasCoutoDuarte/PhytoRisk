import { CircleCheck } from "lucide-react";
import { useTranslation } from "react-i18next";

import { useFormat } from "../hooks/useFormat";
import type { Alert } from "../types";
import { Panel } from "./Panel";
import { RiskBadge } from "./RiskBadge";

/** The API sends codes and numbers; this turns them into translated placeholders. */
function useAlertValues() {
  const { t } = useTranslation();
  const format = useFormat();
  return (alert: Alert): Record<string, unknown> => {
    switch (alert.code) {
      case "disease_risk":
        return {
          ...alert.params,
          disease: t(`diseases.${alert.params.disease}`),
          level: t(`levels.${alert.severity}`).toLowerCase(),
          date: alert.date ? format.weekday(alert.date) : "",
        };
      case "water_deficit":
        return {
          ...alert.params,
          balance: Math.abs(alert.params.balance),
          period: t(`alerts.period.${alert.params.period}`),
        };
      default:
        return { ...alert.params };
    }
  };
}

export function AlertsFeed({ alerts }: { alerts: Alert[] }) {
  const { t } = useTranslation();
  const valuesOf = useAlertValues();

  return (
    <Panel title={t("alerts.title")} className="lg:col-span-5">
      {alerts.length === 0 ? (
        <p className="flex items-center gap-2 rounded-lg bg-forest-50 p-3">
          <CircleCheck aria-hidden size={18} className="shrink-0 text-low" />
          {t("alerts.empty")}
        </p>
      ) : (
        <ul className="divide-y divide-line">
          {alerts.map((alert) => {
            const values = valuesOf(alert);
            return (
              <li key={alert.code} className="py-3 first:pt-0 last:pb-0">
                <div className="flex items-start justify-between gap-3">
                  <h3 className="font-medium">{t(`alerts.${alert.code}.title`, values)}</h3>
                  <RiskBadge level={alert.severity} />
                </div>
                <p className="mt-1 text-sm text-muted">{t(`alerts.${alert.code}.body`, values)}</p>
                <p className="mt-1 text-sm">{t(`alerts.${alert.code}.action`)}</p>
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}
