from __future__ import annotations

import re
import sys
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import cast

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
sys.path.insert(0, str(ROOT / "tools"))

import build_cht_pack  # noqa: E402
import sync_cht_names  # noqa: E402
from battle_engine.observer import HandText, normalize_card_name  # noqa: E402
from battle_engine.repository import CardCatalogRepository  # noqa: E402
from card_data import load_tracker_catalog  # noqa: E402
from card_data.cht_names import CHT_NAMES  # noqa: E402
from runtime.backend import MaaBackend  # noqa: E402
from runtime.tracker_sight import TrackerSight  # noqa: E402


class MulliganFrame:
    def __init__(self, names):
        self.names = names

    def recognize(self, node, *, frame, override=None):
        return SimpleNamespace(hit=True, all_results=[
            SimpleNamespace(text=name, box=[200 + 150 * i, 400, 112, 20], score=.96)
            for i, name in enumerate(self.names)
        ])


class ChtTitleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = load_tracker_catalog(ROOT)
        cls.battle = CardCatalogRepository.for_project(ROOT).load()

    def sight(self, names=()):
        return TrackerSight(cast(MaaBackend, MulliganFrame(names)), self.catalog)

    def test_folding_joins_scripts_and_ignores_separators(self) -> None:
        self.assertEqual(normalize_card_name("冒險精靈‧小梅"), normalize_card_name("冒险精灵·小梅"))
        self.assertEqual(normalize_card_name("冒險精灵・小梅"), "冒险精灵小梅")

    def test_every_official_title_reaches_its_card(self) -> None:
        titles = self.sight().titles
        known = {cid: name for cid, name in CHT_NAMES.items() if cid in self.catalog.cards}
        self.assertGreaterEqual(len(known), 1060)
        for cid, name in known.items():
            with self.subTest(cid=cid, name=name):
                self.assertIn(cid, titles[normalize_card_name(name)])

    def test_traditional_titles_add_no_new_ambiguity(self) -> None:
        # Cards that already share a Simplified title stay ambiguous until the deck decides.
        for key, ids in self.sight().titles.items():
            names = {re.sub("[αβγ]$", "", self.catalog.cards[cid].name) for cid in ids}
            originals = {normalize_card_name(self.catalog.cards[cid].name) for cid in ids}
            if len(names) > 1 and len(originals) > 1:
                shared = [cid for cid in ids if normalize_card_name(CHT_NAMES.get(cid, "")) == key]
                self.assertEqual(shared, [], f"{key}: {names}")

    def test_display_names_and_battle_catalog_stay_simplified(self) -> None:
        self.assertEqual(self.catalog.cards["11104110"].name, "奇境庆典·爱丽丝")
        self.assertIn("奇幻盛宴‧愛麗絲", self.catalog.cards["11104110"].aliases)
        self.assertNotIn("奇幻盛宴‧愛麗絲", self.battle.cards["11104110"].aliases
                         if "11104110" in self.battle.cards else ())

    def test_traditional_opening_hand_is_read_exactly(self) -> None:
        ids = ["11104110", "11104110", "11104120", "11172110"]
        sight = self.sight([CHT_NAMES[cid] for cid in ids])
        self.assertEqual(sight.opening(object(), Counter(ids)), dict(Counter(ids)))

    def test_public_title_needs_the_whole_name(self) -> None:
        sight = self.sight()
        self.assertEqual(set(sight.exact_cards((HandText("深根刺客", 1, 1, 1, 1, .95),)).cards), {"10912110"})
        self.assertFalse(sight.exact_cards((HandText("深根", 1, 1, 1, 1, .95),)).cards)


class SyncTests(unittest.TestCase):
    @staticmethod
    def page(offset, *, drop=False):
        ids = list(range(offset, min(offset + 30, 40)))
        return {
            "count": 40, "sort_card_id_list": ids[1:] if drop else ids,
            "card_details": {str(i): {"common": {"card_id": i, "name": f"卡{i}"}} for i in ids},
            "specific_effect_card_info": {"900": {"common": {"card_id": 900, "name": "衍生"}}},
        }

    def test_collects_all_pages_and_generated_cards(self) -> None:
        names = sync_cht_names.collect(self.page, pause=0)
        self.assertEqual(len(names), 41)
        self.assertEqual(names["900"], "衍生")

    def test_incomplete_listing_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            sync_cht_names.collect(lambda offset: self.page(offset, drop=True), pause=0)

    def test_committed_table_is_in_generated_form(self) -> None:
        self.assertEqual(sync_cht_names.TARGET.read_text(encoding="utf-8"), sync_cht_names.render(CHT_NAMES))


class PackTests(unittest.TestCase):
    def test_pack_shows_traditional_and_keeps_simplified_aliases(self) -> None:
        row = {"id": "11104110", "deck_code_id": "aaaa", "name": "奇境庆典·爱丽丝", "aliases": []}
        emblem = {"id": "11104112", "deck_code_id": "bbbb", "name": "纹章：奇境庆典·爱丽丝", "aliases": []}
        unknown = {"id": "1", "deck_code_id": "cccc", "name": None, "aliases": []}
        cards = build_cht_pack.convert_index({"cards": [row, emblem, unknown]})["cards"]
        self.assertEqual(cards[0]["name"], "奇幻盛宴‧愛麗絲")
        self.assertEqual(cards[0]["aliases"], ["奇境庆典·爱丽丝", "奇幻盛宴‧爱丽丝"])
        self.assertEqual(cards[1]["name"], "紋章：奇幻盛宴‧愛麗絲")
        self.assertEqual(cards[2], unknown)
        self.assertEqual([c["deck_code_id"] for c in cards], ["aaaa", "bbbb", "cccc"])


if __name__ == "__main__":
    unittest.main()
