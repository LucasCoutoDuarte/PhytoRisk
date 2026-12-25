import { useMemo } from "react";
import { useTranslation } from "react-i18next";

const LOCALES: Record<string, string> = { pt: "pt-BR", en: "en-US", es: "es" };

/**
 * The API sends farm-local times without an offset. Reading and printing them as UTC keeps
 * the farm's wall-clock time, whatever the browser's own time zone is.
 */
const asWallClock = (value: string) => new Date(value.length === 10 ? value : `${value}Z`);

export function useFormat() {
  const { i18n } = useTranslation();
  const language = i18n.resolvedLanguage ?? "en";

  return useMemo(() => {
    const locale = LOCALES[language] ?? language;
    const wallClock = (options: Intl.DateTimeFormatOptions) => {
      const formatter = new Intl.DateTimeFormat(locale, { ...options, timeZone: "UTC" });
      return (value: string) => formatter.format(asWallClock(value));
    };
    const instant = new Intl.DateTimeFormat(locale, { dateStyle: "short", timeStyle: "short" });
    const relative = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });

    return {
      number: (value: number, digits = 1) =>
        new Intl.NumberFormat(locale, { maximumFractionDigits: digits }).format(value),
      signed: (value: number) =>
        new Intl.NumberFormat(locale, {
          maximumFractionDigits: 1,
          signDisplay: "exceptZero",
        }).format(value),
      day: wallClock({ day: "2-digit", month: "2-digit" }),
      weekday: wallClock({ weekday: "short", day: "2-digit", month: "2-digit" }),
      hour: wallClock({ hour: "2-digit", minute: "2-digit" }),
      dayHour: wallClock({ weekday: "short", hour: "2-digit", minute: "2-digit" }),
      dateTime: wallClock({ dateStyle: "short", timeStyle: "short" }),
      /** For real instants, which carry an offset. */
      instant: (value: string) => instant.format(new Date(value)),
      ago: (value: string) => {
        const minutes = Math.round((new Date(value).getTime() - Date.now()) / 60_000);
        if (Math.abs(minutes) < 60) return relative.format(minutes, "minute");
        if (Math.abs(minutes) < 48 * 60) return relative.format(Math.round(minutes / 60), "hour");
        return relative.format(Math.round(minutes / 1440), "day");
      },
    };
  }, [language]);
}
