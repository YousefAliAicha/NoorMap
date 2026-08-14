"""Enrich geoBoundaries SYR ADM1 with Noormap region ids."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "regions" / "polygons" / "SYR_ADM1.geojson"
OUT = ROOT / "data" / "regions" / "polygons" / "SYR.geojson"

MAPPING = {
    "Damascus": ("damascus", "Damascus", "دمشق"),
    "Aleppo": ("aleppo", "Aleppo", "حلب"),
    "Rural Damascus": ("rural_damascus", "Rural Damascus", "ريف دمشق"),
    "Homs": ("homs", "Homs", "حمص"),
    "Hama": ("hama", "Hama", "حماة"),
    "Lattakia": ("latakia", "Latakia", "اللاذقية"),
    "Idleb": ("idlib", "Idlib", "إدلب"),
    "Al-Hasakeh": ("hasakah", "Al-Hasakah", "الحسكة"),
    "Deir-ez-Zor": ("deir_ez_zor", "Deir ez-Zor", "دير الزور"),
    "Tartous": ("tartus", "Tartus", "طرطوس"),
    "Ar-Raqqa": ("raqqa", "Raqqa", "الرقة"),
    "Dar'a": ("daraa", "Daraa", "درعا"),
    "As-Sweida": ("suwayda", "As-Suwayda", "السويداء"),
    "Quneitra": ("quneitra", "Quneitra", "القنيطرة"),
}


def main() -> None:
    data = json.loads(SRC.read_text(encoding="utf-8"))
    for feat in data.get("features") or []:
        name = (feat.get("properties") or {}).get("shapeName")
        if name not in MAPPING:
            raise SystemExit(f"Unmapped shapeName: {name!r}")
        rid, en, ar = MAPPING[name]
        feat["properties"] = {
            "id": rid,
            "name": en,
            "name_ar": ar,
            "kind": "region",
            "shapeName": name,
        }
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes, {len(data['features'])} features)")


if __name__ == "__main__":
    main()
