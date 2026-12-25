import { CloudOff, LoaderCircle, MapPin } from "lucide-react";
import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { AlertsFeed } from "./components/AlertsFeed";
import { DailyTable } from "./components/DailyTable";
import { Header } from "./components/Header";
import { KpiCards } from "./components/KpiCards";
import { SprayTimeline } from "./components/SprayTimeline";
import { DEFAULT_PRESET, PRESETS } from "./data/presets";
import { useDashboard } from "./hooks/useDashboard";
import { useFormat } from "./hooks/useFormat";
import type { Crop, Place, Preset } from "./types";

// Leaflet and Recharts are the heaviest dependencies, so they load in their own chunks.
const RiskMap = lazy(() => import("./components/RiskMap").then((m) => ({ default: m.RiskMap })));
const RiskChart = lazy(() => import("./components/RiskChart").then((m) => ({ default: m.RiskChart })));
const WaterChart = lazy(() => import("./components/WaterChart").then((m) => ({ default: m.WaterChart })));

const NOTICE_MS = 6000;

type Notice = { key: "etl.syncSuccess"; rows: number } | { key: "etl.syncFailed" | "errors.network" };

function PanelPlaceholder({ className }: { className: string }) {
  return <div aria-hidden className={`min-h-96 animate-pulse rounded-xl bg-line ${className}`} />;
}

export default function App() {
  const { t } = useTranslation();
  const format = useFormat();
  const [place, setPlace] = useState<Place>(DEFAULT_PRESET);
  const [crop, setCrop] = useState<Crop>(DEFAULT_PRESET.crop);
  const [notice, setNotice] = useState<Notice | null>(null);
  const { data, error, loading, syncing, presets, status, reload, sync } = useDashboard(place, crop);

  const activePresetId =
    PRESETS.find(
      (preset) => preset.latitude === place.latitude && preset.longitude === place.longitude,
    )?.id ?? null;

  const selectPreset = useCallback((preset: Preset) => {
    setPlace(PRESETS.find((item) => item.id === preset.id) ?? preset);
    setCrop(preset.crop);
  }, []);

  const pickOnMap = useCallback((latitude: number, longitude: number) => {
    setPlace({ name: null, admin1: null, country: null, latitude, longitude });
  }, []);

  const handleSync = async () => {
    try {
      const run = await sync();
      setNotice(
        run.status === "success"
          ? { key: "etl.syncSuccess", rows: run.rows_processed }
          : { key: "etl.syncFailed" },
      );
    } catch {
      setNotice({ key: "errors.network" });
    }
  };

  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(null), NOTICE_MS);
    return () => window.clearTimeout(timer);
  }, [notice]);

  const region = [place.admin1, place.country].filter(Boolean).join(", ");
  const coordinates = `${format.number(place.latitude, 3)}, ${format.number(place.longitude, 3)}`;

  return (
    <>
      <Header
        crop={crop}
        activePresetId={activePresetId}
        status={status}
        syncing={syncing}
        onPlace={setPlace}
        onPreset={selectPreset}
        onCrop={setCrop}
        onSync={() => void handleSync()}
      />

      <main className="mx-auto max-w-[90rem] space-y-4 px-4 py-5 sm:px-6">
        <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-1">
          <div>
            <h2 className="flex items-center gap-2 text-xl font-semibold">
              <MapPin aria-hidden size={20} className="text-forest-600" />
              {place.name ?? data?.location.name ?? t("app.customPoint")}
            </h2>
            <p className="text-muted">
              {region ? `${region} (${coordinates})` : coordinates}
            </p>
          </div>
          <p role="status" className="flex items-center gap-2 text-sm text-muted">
            {loading ? (
              <>
                <LoaderCircle aria-hidden size={16} className="animate-spin" />
                {t("app.loading")}
              </>
            ) : (
              data && t("app.localTime", { time: format.dateTime(data.local_time) })
            )}
          </p>
        </div>

        {data?.is_stale && (
          <p className="flex items-center gap-2 rounded-xl bg-[#fdf3d7] px-4 py-3">
            <CloudOff aria-hidden size={18} className="shrink-0" />
            {t("stale", { when: format.instant(data.data_updated_at) })}
          </p>
        )}

        {error && !loading && (
          <div role="alert" className="rounded-xl border border-line bg-white p-6">
            <h2 className="font-semibold">{t("errors.title")}</h2>
            <p className="mt-1 text-muted">{t(`errors.${error}`)}</p>
            <button
              type="button"
              onClick={reload}
              className="mt-4 rounded-lg bg-forest-600 px-4 py-2 font-medium text-white hover:bg-forest-700"
            >
              {t("errors.retry")}
            </button>
          </div>
        )}

        <div
          aria-busy={loading}
          className={`space-y-4 transition-opacity ${loading && data ? "opacity-60" : ""}`}
        >
          {data && <KpiCards kpis={data.kpis} />}
          {!data && loading && <div aria-hidden className="h-32 animate-pulse rounded-xl bg-line" />}

          {/* The map stays available without data, so another point can still be chosen. */}
          <div className="grid gap-4 lg:grid-cols-12">
            <Suspense fallback={<PanelPlaceholder className="lg:col-span-5" />}>
              <RiskMap
                place={place}
                score={data?.kpis.risk_score ?? null}
                level={data?.kpis.risk_level ?? null}
                presets={presets}
                activePresetId={activePresetId}
                onPick={pickOnMap}
                onPreset={selectPreset}
              />
            </Suspense>
            {data ? (
              <Suspense fallback={<PanelPlaceholder className="lg:col-span-7" />}>
                <RiskChart
                  daily={data.daily}
                  disease={data.disease}
                  thresholds={data.risk_thresholds}
                />
                <WaterChart daily={data.daily} />
                <AlertsFeed alerts={data.alerts} />
              </Suspense>
            ) : (
              loading && <PanelPlaceholder className="lg:col-span-7" />
            )}
          </div>

          {data && (
            <>
              <SprayTimeline spray={data.spray} />
              <DailyTable daily={data.daily} place={place} crop={crop} />
            </>
          )}
        </div>
      </main>

      <footer className="mx-auto max-w-[90rem] px-4 pb-8 text-sm text-muted sm:px-6">
        {t("app.footer")}
      </footer>

      {notice && (
        <p
          role="status"
          className="fixed right-4 bottom-4 z-40 max-w-sm rounded-lg bg-forest-900 px-4 py-3 text-white shadow-lg"
        >
          {t(notice.key, { rows: "rows" in notice ? notice.rows : undefined })}
        </p>
      )}
    </>
  );
}
