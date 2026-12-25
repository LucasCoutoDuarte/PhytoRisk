import { RefreshCw } from "lucide-react";
import { useTranslation } from "react-i18next";

import { useFormat } from "../hooks/useFormat";
import type { EtlStatus } from "../types";

const DOT: Record<EtlStatus["health"], string> = {
  healthy: "bg-[#4ade80]",
  degraded: "bg-moderate",
  down: "bg-[#f87171]",
  idle: "bg-forest-300",
};

interface EtlIndicatorProps {
  status: EtlStatus | null;
  syncing: boolean;
  onSync: () => void;
}

export function EtlIndicator({ status, syncing, onSync }: EtlIndicatorProps) {
  const { t } = useTranslation();
  const format = useFormat();
  const run = status?.last_run;
  const health = status?.health ?? "idle";

  return (
    <div className="flex items-center gap-3">
      <div
        className="text-sm leading-tight"
        title={
          run ? t("etl.details", { rows: run.rows_processed, latency: run.latency_ms }) : undefined
        }
      >
        <p className="flex items-center gap-1.5 font-medium">
          <span aria-hidden className={`size-2 rounded-full ${DOT[health]}`} />
          {t(`etl.health.${health}`)}
        </p>
        <p className="text-forest-100">
          {run ? t("etl.lastRun", { when: format.ago(run.finished_at) }) : t("etl.never")}
        </p>
      </div>
      <button
        type="button"
        onClick={onSync}
        disabled={syncing}
        className="inline-flex items-center gap-2 rounded-lg bg-forest-600 px-3 py-2 font-medium hover:bg-forest-700 focus-visible:outline-white disabled:opacity-70"
      >
        <RefreshCw aria-hidden size={16} className={syncing ? "animate-spin" : ""} />
        {t(syncing ? "etl.syncing" : "etl.sync")}
      </button>
    </div>
  );
}
