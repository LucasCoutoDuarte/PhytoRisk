import { useCallback, useEffect, useState } from "react";

import { getEtlStatus, getPresets, getRisk, syncPlace, toErrorCode, type ErrorCode } from "../services/api";
import type { Crop, EtlRun, EtlStatus, Place, PresetRisk, RiskResponse } from "../types";

const STATUS_POLL_MS = 60_000;

export function useDashboard(place: Place, crop: Crop) {
  const [data, setData] = useState<RiskResponse | null>(null);
  const [error, setError] = useState<ErrorCode | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [presets, setPresets] = useState<PresetRisk[]>([]);
  const [status, setStatus] = useState<EtlStatus | null>(null);
  const [version, setVersion] = useState(0);

  /** Secondary panels: a failure here keeps the previous values on screen. */
  const refreshSidecars = useCallback(() => {
    getPresets().then(setPresets, () => undefined);
    getEtlStatus().then(setStatus, () => undefined);
  }, []);

  const reload = useCallback(() => setVersion((value) => value + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    getRisk(place, crop, controller.signal)
      .then((response) => {
        setData(response);
        setError(null);
      })
      .catch((reason: unknown) => {
        if (controller.signal.aborted) return;
        setData(null);
        setError(toErrorCode(reason));
      })
      .finally(() => {
        if (controller.signal.aborted) return;
        setLoading(false);
        refreshSidecars();
      });
    return () => controller.abort();
  }, [place, crop, version, refreshSidecars]);

  useEffect(() => {
    const timer = window.setInterval(refreshSidecars, STATUS_POLL_MS);
    return () => window.clearInterval(timer);
  }, [refreshSidecars]);

  const sync = useCallback(async (): Promise<EtlRun> => {
    setSyncing(true);
    try {
      const [run] = await syncPlace(place);
      if (!run) throw new Error("The API returned no ETL run");
      return run;
    } finally {
      setSyncing(false);
      reload();
    }
  }, [place, reload]);

  return { data, error, loading, syncing, presets, status, reload, sync };
}
