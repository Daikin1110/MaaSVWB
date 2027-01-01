"""Build the display dictionary that turns the desktop UI into Traditional Chinese (Taiwan).

python tools/build_cht_ui.py --opencc <OpenCC checkout>
Entries come from OpenCC (Apache-2.0) and tools/cht_glossary.tsv, which wins. The result is one
Simplified-to-Traditional table applied with a single longest-match pass.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
GLOSSARY = ROOT / "tools" / "cht_glossary.tsv"
TARGET = ROOT / "gui" / "MaaSVWB.Desktop" / "Cht" / "ui.tsv"


def read(path: Path) -> dict[str, str]:
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            source, _, target = line.partition("\t")
            rows[source] = target if path == GLOSSARY else target.split(" ")[0]
    return rows


def convert(text: str, table: dict[str, str], longest: int | None = None) -> str:
    longest = longest or max(map(len, table), default=1)
    output, i = [], 0
    while i < len(text):
        for size in range(min(longest, len(text) - i), 0, -1):
            if (found := table.get(text[i:i + size])) is not None:
                output.append(found)
                i += size
                break
        else:
            output.append(text[i])
            i += 1
    return "".join(output)


def build(opencc: Path) -> dict[str, str]:
    folder = opencc / "data" / "dictionary"
    characters = read(folder / "STCharacters.txt")
    phrases = read(folder / "STPhrases.txt")
    taiwan = {**read(folder / "TWVariants.txt"), **read(folder / "TWVariantsPhrases.txt"),
              **read(folder / "TWPhrases.txt")}
    simplified = read(folder / "TSCharacters.txt")
    first = {**characters, **phrases}
    table = {source: convert(target, taiwan) for source, target in first.items()}
    for source, target in taiwan.items():
        table["".join(simplified.get(c, c) for c in source)] = target if len(source) > 1 else table.get(source, target)
    glossary = read(GLOSSARY)
    table.update(glossary)
    # Drop anything the shorter entries already produce, shortest first.
    # Glossary rows always stay, so they also stop a wrong match that starts inside them.
    kept: dict[str, str] = {}
    for source in sorted(table, key=lambda s: (len(s), s)):
        if len(source) <= 12 and (source in glossary or convert(source, kept, max(len(source) - 1, 1)) != table[source]):
            kept[source] = table[source]
    # Show official card titles. Traditional ones pass through unchanged, even where a rule would alter them.
    from card_data.cht_names import CHT_NAMES
    index = json.loads((ROOT / "assets" / "cards" / "index.json").read_text(encoding="utf-8"))
    for card in index["cards"]:
        if card["name"] and (title := CHT_NAMES.get(card["id"])):
            kept[card["name"]] = title
    for name in sorted(set(CHT_NAMES.values()), key=lambda s: (len(s), s)):
        if convert(name, kept) != name:
            kept[name] = name
    return kept


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opencc", type=Path, required=True)
    args = parser.parse_args()
    table = build(args.opencc)
    TARGET.write_text("".join(f"{k}\t{v}\n" for k, v in sorted(table.items())), encoding="utf-8", newline="\n")
    print(f"{len(table)} entries, {TARGET.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
