import type { Crop } from "../types";

/**
 * Mirrors backend/app/services/agronomy_models.py CROP_PROFILES, in the order Brazil's
 * crops rank by value of production (IBGE PAM), with wheat last.
 * `npm run check:i18n` fails if any entry here has no translation.
 */
export const CROPS: readonly Crop[] = [
  "soybean",
  "corn",
  "sugarcane",
  "coffee",
  "cotton",
  "orange",
  "rice",
  "cassava",
  "banana",
  "tobacco",
  "cocoa",
  "tomato",
  "bean",
  "wheat",
];
