import { useTranslation } from "react-i18next";

import { SEVERITY } from "../lib/severity";
import type { RiskLevel } from "../types";

export function RiskBadge({ level }: { level: RiskLevel }) {
  const { t } = useTranslation();
  const { color, icon: Icon } = SEVERITY[level];
  return (
    <span
      className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-sm font-medium whitespace-nowrap"
      style={{ backgroundColor: `color-mix(in srgb, ${color} 16%, white)` }}
    >
      <Icon aria-hidden size={14} style={{ color: `color-mix(in srgb, ${color} 80%, black)` }} />
      {t(`levels.${level}`)}
    </span>
  );
}
