import type { Crop, EtlRun, EtlStatus, Place, PresetRisk, RiskResponse } from "../types";

const BASE_URL = import.meta.env.VITE_API_URL ?? "/api/v1";

/** Codes are translated through the `errors.*` keys of the locale files. */
export type ErrorCode = "no_snapshot" | "geocoding_unavailable" | "network" | "unexpected";
const API_CODES: readonly string[] = ["no_snapshot", "geocoding_unavailable"];

export class ApiError extends Error {
  constructor(readonly code: ErrorCode) {
    super(code);
  }
}

export const toErrorCode = (error: unknown): ErrorCode =>
  error instanceof ApiError ? error.code : "unexpected";

type Query = Record<string, string | number | null | undefined>;

function buildUrl(path: string, query: Query = {}): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== null && value !== undefined) params.set(key, String(value));
  }
  const suffix = params.toString();
  return `${BASE_URL}${path}${suffix ? `?${suffix}` : ""}`;
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new ApiError("network");
  }
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as {
      detail?: { code?: string };
    } | null;
    const code = body?.detail?.code;
    if (code && API_CODES.includes(code)) throw new ApiError(code as ErrorCode);
    // 502/504 come from the proxy when the API itself is not running.
    throw new ApiError([502, 504].includes(response.status) ? "network" : "unexpected");
  }
  return (await response.json()) as T;
}

export const getRisk = (place: Place, crop: Crop, signal: AbortSignal) =>
  request<RiskResponse>(
    buildUrl("/risk", {
      lat: place.latitude,
      lon: place.longitude,
      crop,
      name: place.name,
      admin1: place.admin1,
      country: place.country,
    }),
    { signal },
  );

export const searchPlaces = (q: string, lang: string, signal: AbortSignal) =>
  request<Place[]>(buildUrl("/locations/search", { q, lang }), { signal });

export const getPresets = () => request<PresetRisk[]>(buildUrl("/locations/presets"));

export const getEtlStatus = () => request<EtlStatus>(buildUrl("/etl/status"));

export const syncPlace = (place: Place) =>
  request<EtlRun[]>(buildUrl("/etl/sync"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ latitude: place.latitude, longitude: place.longitude }),
  });

export const exportUrl = (place: Place, crop: Crop, format: "csv" | "json") =>
  buildUrl("/export", { lat: place.latitude, lon: place.longitude, crop, format });
