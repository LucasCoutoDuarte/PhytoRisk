import { CircleAlert, CircleCheck, OctagonAlert, TriangleAlert, type LucideIcon } from "lucide-react";

import type { RiskLevel } from "../types";

interface SeverityStyle {
  /** CSS variable, for SVG and Leaflet markup. */
  color: string;
  icon: LucideIcon;
}

export const RISK_LEVELS: readonly RiskLevel[] = ["low", "moderate", "high", "critical"];

export const SEVERITY: Record<RiskLevel, SeverityStyle> = {
  low: { color: "var(--color-low)", icon: CircleCheck },
  moderate: { color: "var(--color-moderate)", icon: CircleAlert },
  high: { color: "var(--color-high)", icon: TriangleAlert },
  critical: { color: "var(--color-critical)", icon: OctagonAlert },
};
