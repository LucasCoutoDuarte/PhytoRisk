"""One-click regional presets, kept warm by the scheduled ETL job."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Preset:
    id: str
    crop: str
    name: str
    admin1: str
    country: str
    latitude: float
    longitude: float


PRESETS = (
    Preset("sorriso", "soybean", "Sorriso", "Mato Grosso", "Brasil", -12.545, -55.711),
    Preset("londrina", "wheat", "Londrina", "Paraná", "Brasil", -23.310, -51.163),
    Preset("uberlandia", "coffee", "Uberlândia", "Minas Gerais", "Brasil", -18.919, -48.277),
)
