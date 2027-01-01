"""Turn an official cards.zip into a Traditional Chinese pack for the released desktop app.

python tools/build_cht_pack.py --source cards.zip --version 2026123190 --output cards-cht.zip
Artwork is copied unchanged. Import the result under 设置 → 更新 → 记牌器资源.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from build_card_resources import _json_bytes, _validate_archive, _write
from battle_engine.cht_chars import TO_SIMPLIFIED
from card_data.cht_names import CHT_NAMES

PREFIXES = {"纹章：": "紋章：", "信仰：": "信仰：", "激奏：": "激奏：", "结晶：": "結晶："}


def convert_index(index: dict) -> dict:
    """Show Traditional titles and keep the Simplified ones as aliases. IDs and codes are untouched."""
    by_name = {row["name"]: CHT_NAMES[row["id"]] for row in index["cards"]
               if row["name"] and row["id"] in CHT_NAMES}

    def title(row: dict) -> str | None:
        name = row["name"]
        if found := CHT_NAMES.get(row["id"]) or by_name.get(name):
            return found
        for old, new in PREFIXES.items():
            if name and name.startswith(old) and (base := by_name.get(name[len(old):])):
                return new + base
        return None

    cards = []
    for row in index["cards"]:
        new = title(row)
        if new and new != row["name"]:
            # Released versions compare glyphs directly, so list the folded spelling as well.
            others = dict.fromkeys([row["name"], *row["aliases"], new.translate(TO_SIMPLIFIED)])
            row = {**row, "name": new, "aliases": [t for t in others if t and t != new]}
        cards.append(row)
    return {**index, "cards": cards}


def build(source: Path, output: Path, version: int) -> dict:
    with ZipFile(source) as old:
        meta = json.loads(old.read("resource.json"))
        if version <= meta["version"]:
            raise ValueError(f"版本必须高于原资源包 {meta['version']}")
        index = convert_index(json.loads(old.read("index.json")))
        index["snapshot"] = meta["snapshot"] = f"{meta['snapshot']}-cht"
        meta["version"] = version
        with ZipFile(output, "w") as new:
            for item in old.infolist():
                data = {"index.json": index, "resource.json": meta}.get(item.filename)
                _write(new, item.filename, _json_bytes(data) if data else old.read(item), item.compress_type)
    with ZipFile(output) as archive:
        return _validate_archive(archive, None)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--version", type=int, required=True)
    args = parser.parse_args()
    print(build(args.source, args.output, args.version))


if __name__ == "__main__":
    main()
