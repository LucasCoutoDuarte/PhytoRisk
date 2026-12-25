import { divIcon } from "leaflet";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { MapContainer, Marker, TileLayer, Tooltip, useMap, useMapEvents, ZoomControl } from "react-leaflet";

import { useFormat } from "../hooks/useFormat";
import { RISK_LEVELS, SEVERITY } from "../lib/severity";
import type { Place, Preset, PresetRisk, RiskLevel } from "../types";
import { Panel } from "./Panel";

const INITIAL_ZOOM = 4;
const UNKNOWN_COLOR = "#8a9691";

function markerIcon(level: RiskLevel | null, selected: boolean) {
  const size = selected ? 30 : 20;
  const color = level ? SEVERITY[level].color : UNKNOWN_COLOR;
  const ring = selected ? "0 0 0 3px var(--color-forest-900)" : "0 1px 4px rgb(0 0 0 / 0.45)";
  return divIcon({
    className: "",
    iconSize: [size, size],
    html: `<span style="display:block;width:100%;height:100%;border-radius:50%;background:${color};border:3px solid white;box-shadow:${ring}"></span>`,
  });
}

function MapEvents({ place, onPick }: { place: Place; onPick: (lat: number, lon: number) => void }) {
  const map = useMap();
  useEffect(() => {
    map.panTo([place.latitude, place.longitude]);
  }, [map, place]);
  useMapEvents({
    click: ({ latlng }) => {
      const point = latlng.wrap();
      onPick(point.lat, point.lng);
    },
  });
  return null;
}

interface RiskMapProps {
  place: Place;
  score: number | null;
  level: RiskLevel | null;
  presets: PresetRisk[];
  activePresetId: string | null;
  onPick: (latitude: number, longitude: number) => void;
  onPreset: (preset: Preset) => void;
}

export function RiskMap({ place, score, level, presets, activePresetId, onPick, onPreset }: RiskMapProps) {
  const { t, i18n } = useTranslation();
  const format = useFormat();

  const describe = (value: number | null, riskLevel: RiskLevel | null) =>
    value === null || riskLevel === null
      ? t("map.noRisk")
      : t("map.risk", { level: t(`levels.${riskLevel}`).toLowerCase(), score: Math.round(value) });
  const coordinates = `${format.number(place.latitude, 3)}, ${format.number(place.longitude, 3)}`;

  return (
    <Panel
      title={t("map.title")}
      subtitle={t("map.hint")}
      className="lg:col-span-5"
    >
      <div className="h-80 overflow-hidden rounded-lg">
        <MapContainer
          center={[place.latitude, place.longitude]}
          zoom={INITIAL_ZOOM}
          zoomControl={false}
          className="h-full"
        >
          {/* Leaflet reads these texts only on creation, so the key rebuilds them per language. */}
          <ZoomControl
            key={`zoom-${i18n.resolvedLanguage}`}
            zoomInTitle={t("map.zoomIn")}
            zoomOutTitle={t("map.zoomOut")}
          />
          <TileLayer
            key={`tiles-${i18n.resolvedLanguage}`}
            url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution={t("map.attribution")}
          />
          <MapEvents place={place} onPick={onPick} />
          {presets
            .filter((preset) => preset.id !== activePresetId)
            .map((preset) => (
              <Marker
                key={preset.id}
                position={[preset.latitude, preset.longitude]}
                icon={markerIcon(preset.risk_level, false)}
                alt={preset.name}
                eventHandlers={{ click: () => onPreset(preset) }}
              >
                <Tooltip>
                  <strong>
                    {preset.name}, {t(`crops.${preset.crop}`)}
                  </strong>
                  <br />
                  {describe(preset.risk_score, preset.risk_level)}
                </Tooltip>
              </Marker>
            ))}
          <Marker
            position={[place.latitude, place.longitude]}
            icon={markerIcon(level, true)}
            alt={t("map.selected")}
            zIndexOffset={1000}
          >
            <Tooltip>
              <strong>{place.name ?? t("app.customPoint")}</strong> ({coordinates})
              <br />
              {describe(score, level)}
            </Tooltip>
          </Marker>
        </MapContainer>
      </div>
      <SeverityLegend />
    </Panel>
  );
}

function SeverityLegend() {
  const { t } = useTranslation();
  return (
    <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
      {RISK_LEVELS.map((level) => (
        <li key={level} className="flex items-center gap-1.5">
          <span
            aria-hidden
            className="size-3 rounded-full"
            style={{ backgroundColor: SEVERITY[level].color }}
          />
          {t(`levels.${level}`)}
        </li>
      ))}
    </ul>
  );
}
