import type { Crop, Preset } from "../types";

export const CROPS: readonly Crop[] = ["soybean", "wheat", "coffee"];

/** Mirrors backend/app/services/presets.py, so the presets work before the API answers. */
const SORRISO: Preset = {
  id: "sorriso",
  crop: "soybean",
  name: "Sorriso",
  admin1: "Mato Grosso",
  country: "Brasil",
  latitude: -12.545,
  longitude: -55.711,
};

export const DEFAULT_PRESET = SORRISO;

export const PRESETS: readonly Preset[] = [
  SORRISO,
  {
    id: "londrina",
    crop: "wheat",
    name: "Londrina",
    admin1: "Paraná",
    country: "Brasil",
    latitude: -23.31,
    longitude: -51.163,
  },
  {
    id: "uberlandia",
    crop: "coffee",
    name: "Uberlândia",
    admin1: "Minas Gerais",
    country: "Brasil",
    latitude: -18.919,
    longitude: -48.277,
  },
];
