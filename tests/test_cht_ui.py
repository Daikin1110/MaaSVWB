from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
sys.path.insert(0, str(ROOT / "tools"))

from build_cht_ui import GLOSSARY, TARGET, convert, read  # noqa: E402
from card_data.cht_names import CHT_NAMES  # noqa: E402


class InterfaceTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rows = [line.split("\t") for line in TARGET.read_text(encoding="utf-8").splitlines()]
        cls.table = {row[0]: row[1] for row in cls.rows}
        cls.longest = max(map(len, cls.table))

    def show(self, text: str) -> str:
        return convert(text, self.table, self.longest)

    def test_every_row_has_one_source_and_one_target(self) -> None:
        self.assertTrue(all(len(row) == 2 and row[0] for row in self.rows))
        self.assertEqual(len(self.rows), len(self.table))

    def test_glossary_wins(self) -> None:
        for source, target in read(GLOSSARY).items():
            self.assertEqual(self.table[source], target)

    def test_game_and_taiwan_wording(self) -> None:
        for source, expected in {
            "地城试炼": "征戰迷城", "盘面解密": "盤面解謎", "对战教程": "對戰教學", "快攻梦魇": "快攻夜魔",
            "保存设置": "儲存設定", "返回历史记录": "返回歷史紀錄", "不支持": "不支援", "学习【启动】吧！": "學習【策動】吧！",
        }.items():
            self.assertEqual(self.show(source), expected)

    def test_official_titles_are_shown_and_stay_stable(self) -> None:
        index = json.loads((ROOT / "assets" / "cards" / "index.json").read_text(encoding="utf-8"))
        shown = {card["id"]: self.show(card["name"]) for card in index["cards"] if card["name"]}
        wrong = [(cid, name, shown[cid]) for cid, name in CHT_NAMES.items() if cid in shown and shown[cid] != name]
        self.assertEqual(wrong, [])
        self.assertEqual([n for n in CHT_NAMES.values() if self.show(n) != n], [])

    def test_interface_has_no_leftover_simplified_text(self) -> None:
        simplified = set("设启动开关战为这说连择项务场时")
        for path in (ROOT / "gui" / "MaaSVWB.Desktop" / "Views").glob("*.axaml"):
            for text in re.findall(r'"([^"]*[\u4e00-\u9fff][^"]*)"', path.read_text(encoding="utf-8")):
                left = set(self.show(text)) & simplified
                self.assertFalse(left, f"{path.name}: {text}")


if __name__ == "__main__":
    unittest.main()
