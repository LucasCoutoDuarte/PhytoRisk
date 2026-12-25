// Mirrors the Crop literal in backend/app/schemas.py.
export type Crop =
  | "soybean"
  | "corn"
  | "sugarcane"
  | "coffee"
  | "cotton"
  | "orange"
  | "rice"
  | "cassava"
  | "banana"
  | "tobacco"
  | "cocoa"
  | "tomato"
  | "bean"
  | "wheat";
export type RiskLevel = "low" | "moderate" | "high" | "critical";
export type SprayStatus = "ideal" | "caution" | "unsuitable";
export type SprayReason = "rain" | "wind_low" | "wind_high" | "delta_t_low" | "delta_t_high";
export type Disease =
  | "asian_rust"
  | "turcicum_blight"
  | "orange_rust"
  | "rust_cercospora"
  | "ramularia"
  | "citrus_black_spot"
  | "rice_blast"
  | "brown_leaf_spot"
  | "black_sigatoka"
  | "blue_mould"
  | "witches_broom"
  | "late_blight"
  | "white_mould"
  | "leaf_spot";

export interface Place {
  name: string | null;
  admin1: string | null;
  country: string | null;
  latitude: number;
  longitude: number;
}

export interface Preset extends Place {
  id: string;
  name: string;
  crop: Crop;
}

export interface PresetRisk extends Preset {
  risk_score: number | null;
  risk_level: RiskLevel | null;
}

export interface SprayWindow {
  start: string;
  end: string;
  hours: number;
}

export interface Kpis {
  risk_score: number;
  risk_level: RiskLevel;
  water_balance_7d: number;
  precipitation_7d: number;
  et0_7d: number;
  lwd_24h: number;
  vpd_now: number | null;
  gdd_7d: number;
  next_spray_window: SprayWindow | null;
}

export interface DailyPoint {
  date: string;
  is_forecast: boolean;
  risk_score: number;
  risk_level: RiskLevel;
  wet_period_hours: number | null;
  wet_period_temp: number | null;
  lwd_hours: number;
  temp_min: number;
  temp_max: number;
  temp_mean: number;
  rh_mean: number;
  precipitation: number;
  et0: number;
  water_balance: number;
  water_balance_cum: number;
  vpd_mean: number;
  vpd_max: number;
  gdd: number;
  gdd_cum: number;
}

export interface SprayHour {
  time: string;
  status: SprayStatus;
  reasons: SprayReason[];
  wind_speed: number;
  temperature: number;
  humidity: number;
  delta_t: number;
  precipitation: number;
}

interface AlertBase<Code extends string, Params> {
  code: Code;
  severity: RiskLevel;
  date: string | null;
  params: Params;
}

interface SprayLimitParams {
  hours: number;
  limit: number;
  peak: number;
}

export type Alert =
  | AlertBase<
      "disease_risk",
      {
        disease: Disease;
        horizon_hours: number;
        score: number;
        wet_hours: number;
        temperature: number;
      }
    >
  | AlertBase<
      "water_deficit",
      {
        period: "observed" | "forecast";
        balance: number;
        precipitation: number;
        et0: number;
        days: number;
      }
    >
  | AlertBase<"spray_drift", SprayLimitParams>
  | AlertBase<"spray_evaporation", SprayLimitParams>
  | AlertBase<"no_spray_window", { hours: number; min_hours: number }>;

export interface RiskThresholds {
  moderate: number;
  high: number;
  critical: number;
}

export interface RiskResponse {
  location: Place & { id: number; timezone: string | null };
  crop: Crop;
  disease: Disease;
  local_time: string;
  data_updated_at: string;
  is_stale: boolean;
  risk_thresholds: RiskThresholds;
  kpis: Kpis;
  daily: DailyPoint[];
  spray: SprayHour[];
  alerts: Alert[];
}

export interface EtlRun {
  id: number;
  status: "success" | "failed";
  finished_at: string;
  latency_ms: number;
  rows_processed: number;
}

export interface EtlStatus {
  health: "healthy" | "degraded" | "down" | "idle";
  last_run: EtlRun | null;
  last_success_at: string | null;
  runs_24h: number;
  success_rate_24h: number | null;
  scheduler_enabled: boolean;
  interval_minutes: number;
  next_run_at: string | null;
}
