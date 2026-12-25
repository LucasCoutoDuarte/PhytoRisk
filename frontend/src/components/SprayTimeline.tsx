import { Check, Minus, X, type LucideIcon } from "lucide-react";
import { Fragment, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";

import { useFormat } from "../hooks/useFormat";
import type { SprayHour, SprayStatus } from "../types";
import { TooltipCard } from "./chartKit";
import { Panel } from "./Panel";

const STATUS: Record<SprayStatus, { className: string; icon: LucideIcon }> = {
  ideal: { className: "bg-low text-white", icon: Check },
  caution: { className: "bg-moderate text-ink", icon: Minus },
  unsuitable: { className: "bg-critical text-white", icon: X },
};
const STATUSES = Object.keys(STATUS) as SprayStatus[];
const HOURS = Array.from({ length: 24 }, (_, hour) => hour);
const TOOLTIP_HALF_WIDTH = 140;

const hourOf = (time: string) => Number(time.slice(11, 13));

interface Hover {
  index: number;
  x: number;
  y: number;
}

/** One row per calendar day and one column per hour, so the time of day reads vertically. */
export function SprayTimeline({ spray }: { spray: SprayHour[] }) {
  const { t } = useTranslation();
  const format = useFormat();
  const cells = useRef(new Map<number, HTMLButtonElement>());
  const [hover, setHover] = useState<Hover | null>(null);
  const [focusIndex, setFocusIndex] = useState(0);

  const entries = spray.map((hour, index) => ({ hour, index, date: hour.time.slice(0, 10) }));
  const dates = [...new Set(entries.map((entry) => entry.date))];

  const show = (index: number, element: HTMLElement) => {
    const box = element.getBoundingClientRect();
    const center = box.left + box.width / 2;
    const limit = document.documentElement.clientWidth - TOOLTIP_HALF_WIDTH;
    setHover({ index, x: Math.max(TOOLTIP_HALF_WIDTH, Math.min(center, limit)), y: box.top });
  };

  const onKeyDown = (event: KeyboardEvent, index: number) => {
    const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 24, ArrowUp: -24 }[event.key];
    if (event.key === "Escape") setHover(null);
    const target = step === undefined ? undefined : cells.current.get(index + step);
    if (!target) return;
    event.preventDefault();
    target.focus();
  };

  const hovered = hover && spray[hover.index];

  return (
    <Panel
      title={t("spray.title")}
      subtitle={t("spray.subtitle")}
      aside={
        <ul className="flex flex-wrap gap-4 text-sm text-muted">
          {STATUSES.map((status) => {
            const { className, icon: Icon } = STATUS[status];
            return (
              <li key={status} className="flex items-center gap-1.5">
                <span className={`grid size-5 place-items-center rounded ${className}`}>
                  <Icon aria-hidden size={13} strokeWidth={3} />
                </span>
                {t(`spray.status.${status}`)}
              </li>
            );
          })}
        </ul>
      }
    >
      <div className="overflow-x-auto p-1" onScroll={() => setHover(null)}>
        <div
          className="grid min-w-[52rem] items-center gap-0.5"
          style={{ gridTemplateColumns: "6rem repeat(24, minmax(0, 1fr))" }}
        >
          <span className="text-sm text-muted">{t("spray.day")}</span>
          {HOURS.map((hour) => (
            <span key={hour} aria-hidden className="text-center text-xs text-muted tabular-nums">
              {String(hour).padStart(2, "0")}
            </span>
          ))}
          {dates.map((date) => (
            <Fragment key={date}>
              <span className="text-sm font-medium">{format.weekday(date)}</span>
              {entries.filter((entry) => entry.date === date).map(({ hour, index }) => {
                const { className, icon: Icon } = STATUS[hour.status];
                return (
                  <button
                    key={hour.time}
                    ref={(element) => {
                      if (element) cells.current.set(index, element);
                      else cells.current.delete(index);
                    }}
                    type="button"
                    tabIndex={index === Math.min(focusIndex, spray.length - 1) ? 0 : -1}
                    style={{ gridColumn: hourOf(hour.time) + 2 }}
                    aria-label={[
                      format.dayHour(hour.time),
                      t(`spray.status.${hour.status}`),
                      `${t("spray.wind")} ${format.number(hour.wind_speed)} ${t("units.kmh")}`,
                      ...hour.reasons.map((reason) => t(`spray.reasons.${reason}`)),
                    ].join(", ")}
                    onMouseEnter={(event) => show(index, event.currentTarget)}
                    onMouseLeave={() => setHover(null)}
                    onFocus={(event) => {
                      setFocusIndex(index);
                      show(index, event.currentTarget);
                    }}
                    onBlur={() => setHover(null)}
                    onKeyDown={(event) => onKeyDown(event, index)}
                    className={`grid h-9 place-items-center rounded ${className}`}
                  >
                    <Icon aria-hidden size={14} strokeWidth={3} />
                  </button>
                );
              })}
            </Fragment>
          ))}
        </div>
      </div>
      {hover && hovered && (
        <div
          role="tooltip"
          className="pointer-events-none fixed z-30 w-[17.5rem] -translate-x-1/2 -translate-y-full pb-2"
          style={{ left: hover.x, top: hover.y }}
        >
          <TooltipCard
            title={`${format.dayHour(hovered.time)}: ${t(`spray.status.${hovered.status}`)}`}
            rows={[
              { label: t("spray.wind"), value: `${format.number(hovered.wind_speed)} ${t("units.kmh")}` },
              { label: t("spray.temperature"), value: `${format.number(hovered.temperature)} ${t("units.celsius")}` },
              { label: t("spray.humidity"), value: `${format.number(hovered.humidity)}${t("units.percent")}` },
              { label: t("spray.deltaT"), value: `${format.number(hovered.delta_t)} ${t("units.celsius")}` },
              { label: t("spray.rain"), value: `${format.number(hovered.precipitation)} ${t("units.mm")}` },
            ]}
          >
            {hovered.reasons.length > 0 && (
              <ul className="mb-1.5">
                {hovered.reasons.map((reason) => (
                  <li key={reason}>{t(`spray.reasons.${reason}`)}</li>
                ))}
              </ul>
            )}
          </TooltipCard>
        </div>
      )}
    </Panel>
  );
}
