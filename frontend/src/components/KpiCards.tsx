import { CloudRain, Droplets, ShieldAlert, SprayCan, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { useFormat } from "../hooks/useFormat";
import type { Kpis } from "../types";
import { RiskBadge } from "./RiskBadge";

interface CardProps {
  icon: LucideIcon;
  label: string;
  value: string;
  unit?: string;
  detail: ReactNode;
}

function Card({ icon: Icon, label, value, unit, detail }: CardProps) {
  return (
    <div className="rounded-xl border border-line bg-white p-4">
      <dt className="flex items-center gap-2 text-sm text-muted">
        <Icon aria-hidden size={16} className="text-forest-600" />
        {label}
      </dt>
      <dd className="mt-1">
        <p className="text-3xl font-semibold">
          {value}
          {unit && <span className="ml-1.5 text-base font-normal text-muted">{unit}</span>}
        </p>
        <div className="mt-1.5 text-sm text-muted">{detail}</div>
      </dd>
    </div>
  );
}

export function KpiCards({ kpis }: { kpis: Kpis }) {
  const { t } = useTranslation();
  const format = useFormat();
  const spray = kpis.next_spray_window;

  return (
    <dl className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <Card
        icon={ShieldAlert}
        label={t("kpi.risk")}
        value={format.number(kpis.risk_score, 0)}
        unit={t("kpi.riskScale")}
        detail={<RiskBadge level={kpis.risk_level} />}
      />
      <Card
        icon={CloudRain}
        label={t("kpi.water")}
        value={format.signed(kpis.water_balance_7d)}
        unit={t("units.mm")}
        detail={t("kpi.waterDetail", { rain: kpis.precipitation_7d, et0: kpis.et0_7d })}
      />
      <Card
        icon={Droplets}
        label={t("kpi.lwd")}
        value={format.number(kpis.lwd_24h, 0)}
        unit={t("units.hours")}
        detail={
          kpis.vpd_now === null
            ? t("kpi.lwdDetailMissing")
            : t("kpi.lwdDetail", { vpd: kpis.vpd_now })
        }
      />
      <Card
        icon={SprayCan}
        label={t("kpi.spray")}
        value={spray ? format.dayHour(spray.start) : t("kpi.sprayNone")}
        detail={
          spray
            ? t("kpi.sprayDetail", { count: spray.hours, end: format.hour(spray.end) })
            : t("kpi.sprayNoneDetail")
        }
      />
    </dl>
  );
}
