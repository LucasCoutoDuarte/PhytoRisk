import { Leaf } from "lucide-react";
import { useTranslation } from "react-i18next";

import { CROPS } from "../data/crops";
import { PRESETS } from "../data/presets";
import type { Crop, EtlStatus, Place, Preset } from "../types";
import { EtlIndicator } from "./EtlIndicator";
import { LanguageSwitcher } from "./LanguageSwitcher";
import { SearchBox } from "./SearchBox";

interface HeaderProps {
  crop: Crop;
  activePresetId: string | null;
  status: EtlStatus | null;
  syncing: boolean;
  onPlace: (place: Place) => void;
  onPreset: (preset: Preset) => void;
  onCrop: (crop: Crop) => void;
  onSync: () => void;
}

export function Header(props: HeaderProps) {
  const { t } = useTranslation();
  return (
    <header className="bg-forest-900 text-white">
      <div className="mx-auto flex max-w-[90rem] flex-wrap items-center gap-x-6 gap-y-3 px-4 pt-3 pb-3 sm:px-6">
        <div className="mr-auto flex items-center gap-2.5">
          <Leaf aria-hidden size={26} className="text-forest-300" />
          <div className="leading-tight">
            <h1 className="text-lg font-semibold">PhytoRisk</h1>
            <p className="hidden text-sm text-forest-100 md:block">{t("app.tagline")}</p>
          </div>
        </div>
        <div className="sm:order-last">
          <LanguageSwitcher />
        </div>
        <SearchBox onSelect={props.onPlace} />
        <EtlIndicator status={props.status} syncing={props.syncing} onSync={props.onSync} />
      </div>
      <div className="border-t border-forest-700">
        <div className="mx-auto flex max-w-[90rem] flex-wrap items-center gap-x-8 gap-y-2 px-4 py-2 sm:px-6">
          <label className="flex items-center gap-2 text-sm">
            <span className="text-forest-100">{t("controls.crop")}</span>
            <select
              value={props.crop}
              onChange={(event) => props.onCrop(event.target.value as Crop)}
              className="rounded-lg bg-white px-2 py-1.5 font-medium text-ink focus-visible:outline-white"
            >
              {CROPS.map((crop) => (
                <option key={crop} value={crop}>
                  {t(`crops.${crop}`)}
                </option>
              ))}
            </select>
          </label>
          <div
            role="group"
            aria-label={t("controls.presets")}
            className="flex flex-wrap items-center gap-2 text-sm"
          >
            <span aria-hidden className="text-forest-100">
              {t("controls.presets")}
            </span>
            {PRESETS.map((preset) => {
              const active = preset.id === props.activePresetId;
              return (
                <button
                  key={preset.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => props.onPreset(preset)}
                  className={`rounded-lg px-3 py-1.5 font-medium focus-visible:outline-white ${
                    active
                      ? "bg-forest-100 text-forest-900"
                      : "bg-forest-800 text-white hover:bg-forest-700"
                  }`}
                >
                  {t(`crops.${preset.crop}`)}, {preset.name}
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </header>
  );
}
