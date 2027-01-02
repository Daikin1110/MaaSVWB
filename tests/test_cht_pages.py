"""Page reading on the Traditional Chinese Steam client.

Words and positions were transcribed from live 1280x720 frames on 2027-01-01. Scores are synthetic,
so these tests cover wording and layout, not OCR quality. Player names and IDs are left out.
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
from maa.define import OCRResult, Rect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from battle_controls import BattleControls, CardInfo, Selection  # noqa: E402
from daily.cht_text import simplify  # noqa: E402
from daily.observation import Reader  # noqa: E402
from daily.planner import candidates, forced_random  # noqa: E402
from daily.screen import Word  # noqa: E402
from routine import Platform  # noqa: E402
from runtime.backend import MaaBackend  # noqa: E402
from runtime.battle_runner import BattleRunner  # noqa: E402
from runtime.control_settings import _Settings  # noqa: E402
from runtime.paths import load_layout  # noqa: E402

NAV = [("單人遊戲", 270, 684), ("對戰", 394, 684), ("競技場", 516, 684), ("主頁面", 640, 684),
       ("卡片", 763, 684), ("商店", 886, 684), ("樂園", 1009, 684)]
STAGE = [("征戰迷城", 156, 53), ("第2層", 86, 213), ("STAGE 4", 179, 437), ("皮雅希", 206, 490),
         ("眼前也有美景", 933, 75), ("進行4次以上進化或超進化並獲勝", 868, 332), ("已領取", 1181, 328),
         ("首次完成獎勵", 736, 551), ("完成獎勵", 1037, 551), ("挑戰", 933, 638), *NAV]
DECK_CONFIRM = [("確認牌組", 640, 70), ("使用以下牌組進行遊玩。", 642, 167), ("範例三", 532, 341), ("確認牌組", 828, 299),
                ("主戰者造型", 421, 396), ("變更", 578, 396), ("卡背", 684, 396), ("變更", 872, 396),
                ("使用簡易場景（減輕耗電量）", 484, 505), ("取消", 511, 632), ("決定", 768, 632)]
DECKS = [("選擇牌組　征戰迷城", 640, 75), ("我的牌組", 369, 138), ("主題牌組", 912, 138), ("指定系列", 296, 189),
         ("無限制", 659, 189), ("起始系列", 1020, 190), ("指定系列1", 640, 231), ("範例一", 274, 359),
         ("範例二", 640, 359), ("範例三", 1006, 359), ("範例四", 274, 495), ("創建新牌組", 640, 459)]


def words(rows):
    return [Word.from_ocr((x - 20, y - 8, 40, 16), .99, text) for text, x, y in rows]


class ChtPageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.reader = Reader(ROOT / "assets" / "resource" / "layouts" / "daily.json", platform=Platform.STEAM)

    def read(self, rows, *, lit=True, cues=frozenset(), **options):
        return self.reader.read(words(rows), 1, 0.0, lit, cues=frozenset(cues), **options)

    def test_home_offers_solo_and_the_pass(self) -> None:
        rows = [("收藏等級", 148, 77), ("59", 277, 76), ("活動一覽", 214, 160), ("對戰通行證 Season 19", 190, 218),
                ("廣場", 999, 538), *NAV]
        home = self.read(rows, cues=frozenset({"gift_icon"}))
        self.assertEqual((home.page, [key for key, _ in home.options]), ("home", ["gift_box", "free_pass"]))
        self.assertEqual(self.read(rows, solo_target="dungeon").button, (270, 684))

    def test_missions_reach_the_planner(self) -> None:
        rows = [("任務", 126, 52), ("一般", 550, 102), ("對戰通行證", 1012, 102), ("離下次任務更新還有", 698, 584),
                ("16小時15分鐘", 896, 584), *NAV]
        goals = ("在隨機對戰中獲得1勝", "使用15次法術卡", "進行6次進化或超進化")
        for x, goal, total, coins, ether in zip((472, 780, 1088), goals, (1, 15, 6), (100, 100, 70), (70, 70, 50)):
            rows += [(f"進度 0/{total}", x - 84, 162), (goal, x, 218), ("－獎勵－", x, 262), (f"{coins}金幣", x, 382),
                     (f"紅色乙太 {ether}個", x, 407), ("挑戰", x, 466), ("變更", x, 534)]
        page = self.read(rows)
        self.assertEqual([m.label for m in page.missions],
                         ["在随机对战中获得1次胜利", "使用15次法术", "进化或超进化6次"])
        self.assertEqual([m.mode for m in page.missions], ["pvp", "battle", "battle"])
        self.assertEqual([m.coins for m in page.missions], [100, 100, 70])
        self.assertTrue(forced_random(page.missions[0]))
        self.assertEqual([candidates(m) for m in page.missions], [(), ("dungeon",), ("dungeon",)])

    def test_empty_gift_box_and_pass(self) -> None:
        gift = self.read([("禮物", 126, 52), ("禮物", 174, 102), ("領取紀錄", 440, 102),
                          ("超過領取期限的禮物將自動刪除。", 200, 154), ("一次可領取的禮物上限為100件。", 196, 176),
                          ("全部領取", 1155, 165), ("已領取所有禮物。", 640, 411), *NAV])
        self.assertEqual((gift.page, gift.button), ("gift_box", None))
        reward_pass = self.read([("對戰通行證", 171, 52), ("Season 19", 447, 134), ("購買等級", 1135, 139),
                                 ("一般", 425, 321), ("通行證", 425, 338), ("高級", 425, 490), ("通行證", 425, 507),
                                 ("高級通行證獎勵", 175, 524), ("購買高級通行證", 193, 585), ("對戰通行證任務", 882, 585),
                                 ("全部領取", 1135, 585), *NAV], cues=frozenset({"pass_disabled"}))
        self.assertEqual((reward_pass.page, reward_pass.status, reward_pass.button), ("free_pass", "empty", None))

    def test_shop_never_offers_a_purchase(self) -> None:
        self.assertEqual(self.read([("商店", 93, 57), ("購買卡包", 445, 498), ("附加內容商店", 834, 498), *NAV]).page, "shop")
        packs = self.read([("購買卡包", 155, 52), ("詳細", 1208, 116), ("兌換券", 1208, 213), ("交換", 1208, 232),
                           ("特殊兌換券！", 722, 521), ("特殊兌換券！", 939, 521), ("特殊兌換券！", 1156, 521),
                           ("以兌換券購買", 722, 550), ("購買", 939, 550), ("每日限定1次", 1155, 549),
                           ("消費", 658, 579), ("1", 802, 579), ("消費", 876, 579), ("500", 1006, 579),
                           ("限定1包", 1104, 579), ("50", 1232, 579), *NAV])
        self.assertEqual((packs.page, packs.status, packs.button), ("packs", "regular_purchase", None))

    def test_park_lobby_and_weekly_board(self) -> None:
        lobby = self.read([("闇影詩章樂園", 136, 57), ("廣場一覽", 751, 93), ("傳送代碼", 860, 93), ("課題", 969, 93),
                           ("好友", 1078, 93), ("訊息", 1187, 93), ("公會交誼區", 250, 507), ("廣場", 640, 510),
                           ("私人", 1029, 510), *NAV])
        self.assertEqual((lobby.page, lobby.status, lobby.button), ("park_lobby", "ready", (969, 93)))

        rows = [("課題", 126, 34), ("樂園課題", 103, 139), ("每週課題", 128, 203), ("每日課題", 1008, 203),
                ("本週獲得點數", 152, 616), ("80/100", 177, 654), ("剩餘時間2天", 842, 570),
                ("剩餘時間16小時14分鐘", 1114, 570), ("移動至樂園寶箱前", 1085, 621), ("持有", 1040, 663), ("328", 1134, 663)]
        cards = [
            (65, 227, "3/3", ("進入樂園3天",), "20pt", "CLEAR"),
            (348, 227, "5/5", ("在樂園以隨機對戰或對戰桌進行", "5次對戰（不可過早放棄對戰）"), "40pt", "CLEAR"),
            (631, 227, "0/1", ("與好友或公會成員在對戰桌進行", "對戰（不可過早放棄對戰）"), "30pt", ""),
            (65, 395, "1/1", ("傳送訊息給好友或公會成員",), "10pt", "CLEAR"),
            (348, 395, "1/1", ("在樂園中觀看對戰",), "10pt", "CLEAR"),
            (631, 395, "0/1", ("在廣場中與歐絲進行對戰（不可", "放棄對戰）"), "20pt", ""),
            (945, 227, "0/1", ("進入樂園",), "寶箱鑰匙1把", ""),
            (945, 395, "0/1", ("在對戰桌進行對戰（不可過早放", "棄對戰）"), "寶箱鑰匙1把", ""),
        ]
        for x, y, progress, title, reward, control in cards:
            rows.append((f"進度 {progress}", x + 60, y + 19))
            rows += [(line, x + 120, y + 43 + 21 * i) for i, line in enumerate(title)]
            rows.append((reward, x + 220, y + 108))
            if control:
                rows.append((control, x + 70, y + 144))
        page = self.read(rows, lit=False)
        self.assertEqual((page.page, page.status), ("park_tasks", "visit"))
        assert page.park is not None
        self.assertEqual([(c.key, c.state) for c in page.park.cards], [
            ("visits", "complete"), ("matches", "complete"), ("friends", "incomplete"),
            ("park_guild_emote", "complete"), ("park_spectate", "complete"), ("park_oz", "incomplete"),
            ("entry", "incomplete"), ("table", "incomplete")])
        self.assertEqual((page.park.points, page.park.keys, page.park.weekly_days_left), ((80, 100), 328, 2))

    def test_plaza_menu_and_way_home(self) -> None:
        header = [("訊息", 1025, 94), ("課題", 1131, 94), ("對戰", 1195, 162), ("綜合專區", 1195, 184), ("賽事", 1195, 270)]
        plaza = self.read(header, lit=False)
        self.assertEqual((plaza.page, plaza.button), ("park", (1131, 94)))
        menu = self.read([("主頁面選單", 1045, 587), ("編輯牌組", 881, 676), ("購買卡包", 990, 673), ("其他選單", 1099, 673),
                          ("返回", 1209, 665), ("主頁面", 1209, 682)], lit=False)
        self.assertEqual((menu.page, menu.button), ("park_menu", (1209, 665)))
        leave = self.read([*header, ("返回主頁面", 389, 113), ("是否要退出闇影詩章樂園", 640, 332),
                           ("並返回主頁面？", 640, 367), ("取消", 517, 597), ("返回主頁面", 763, 597)], lit=False)
        self.assertEqual((leave.page, leave.button), ("park_exit", (763, 597)))

    def test_guild_chat_sends_only_a_verified_greeting(self) -> None:
        channel = [("訊息", 126, 34), ("公會", 152, 95), ("測試公會（26）", 290, 95), ("管理好友", 335, 668)]
        chat = [*channel, ("測試公會", 567, 105), ("請輸入訊息", 743, 654), ("送出", 1179, 654)]
        empty = self.read([*channel, ("尚未選擇訊息", 869, 411)], lit=False)
        self.assertEqual((empty.page, empty.status, empty.button), ("park_chat", "select", (152, 95)))
        self.assertEqual(self.read(chat, lit=False, cues=frozenset({"guild_selected", "picker_closed"})).status, "guild")
        # Another sticker set is open. Without the greeting there is nothing to press.
        picker = self.read(chat, lit=False, cues=frozenset({"guild_selected", "picker_open"}))
        self.assertEqual((picker.status, picker.button), ("picker", None))

    def test_public_spectating(self) -> None:
        tabs = [("對戰綜合專區", 166, 34), ("快速遊玩", 104, 112), ("對戰空間", 103, 178), ("對戰紀錄", 100, 245)]
        battles = self.read([*tabs, ("樂園課題", 890, 51), ("任務", 1141, 51), ("階級對戰", 290, 108), ("連勝制對戰", 859, 105),
                             ("對戰", 648, 300)], lit=False)
        self.assertEqual((battles.page, battles.button), ("park_battle_menu", (103, 178)))
        listing = self.read([*tabs, ("對戰空間", 275, 97), ("選擇中的類別", 319, 150), ("ALL", 695, 150),
                             ("篩選類別", 1124, 152), ("觀戰", 1100, 249), ("觀戰", 1100, 367)], lit=False)
        self.assertEqual((listing.page, listing.button), ("park_spectators", (1100, 249)))
        room = [("私人對戰", 155, 52), ("公開觀戰", 729, 57), ("室長觀戰", 894, 57), ("觀戰人數", 1062, 59), ("室長", 98, 119),
                ("對戰中", 452, 118), ("對戰中", 826, 118), ("訪客", 1182, 118)]
        ready = self.read([*room, ("準備觀戰", 641, 517)], lit=False)
        self.assertEqual((ready.page, ready.status, ready.button), ("park_spectator_room", "ready", (641, 517)))
        watching = self.read([("訪客", 1164, 305), ("回合", 1164, 339), ("PP", 1116, 208), ("10/10", 1190, 208),
                              ("PP", 1125, 436), ("0/10", 1185, 436)], lit=False)
        self.assertEqual(watching.page, "park_watching")
        menu = self.read([("對戰選單", 640, 88), ("結束觀戰", 640, 150), ("設定", 640, 221), ("返回對戰", 640, 279)], lit=False)
        self.assertEqual((menu.page, menu.button), ("park_spectator_menu", (640, 150)))
        end = self.read([("結束觀戰", 640, 177), ("確定要結束觀戰嗎？", 640, 350), ("取消", 511, 537), ("結束", 768, 537)], lit=False)
        self.assertEqual((end.page, end.button), ("park_spectator_end", (768, 537)))
        leave = self.read([*room, ("退出對戰室", 640, 177), ("確定要退出對戰室嗎？", 640, 350), ("取消", 511, 537),
                           ("退出", 768, 537)], lit=False)
        self.assertEqual((leave.page, leave.button), ("park_room_exit", (768, 537)))

    def test_daily_key_is_claimable_after_entry(self) -> None:
        rows = [("課題", 126, 34), ("樂園課題", 103, 139), ("每週課題", 128, 203), ("每日課題", 1008, 203),
                ("進度 1/1", 1005, 246), ("進入樂園", 989, 271), ("寶箱鑰匙1把", 1159, 334), ("領取", 1081, 368)]
        page = self.read(rows, lit=False)
        self.assertEqual((page.page, page.status, page.button), ("park_tasks", "claimable", (1081, 368)))

    def test_route_to_the_dungeon(self) -> None:
        solo = self.read([("單人遊戲", 126, 57), ("實戰演練", 251, 497), ("劇情", 639, 497), ("對戰指南", 1029, 495), *NAV])
        self.assertEqual((solo.page, solo.status, solo.button), ("solo", "computer", (251, 497)))
        computer = self.read([("實戰演練", 156, 52), ("練習模式", 694, 472), ("征戰迷城", 971, 472), *NAV])
        self.assertEqual((computer.page, computer.button), ("computer", (971, 472)))
        floor = [("征戰迷城", 156, 53), ("舉辦期間至 第12彈卡包登場為止", 222, 108), ("規則", 970, 153), ("確認", 1088, 153),
                 ("任務", 1088, 171), ("商店", 1205, 162), *NAV]
        first = self.read([*floor, ("第1層", 660, 213), ("STAGE 1", 512, 437), ("STAGE 2", 980, 437)])
        self.assertEqual((first.page, first.status), ("dungeon", "ready"))
        # The list opens on the next stage. A daily run must not take stage 4 for stage 1.
        self.assertEqual(self.read([*floor, ("第2層", 418, 213), ("STAGE 3", 71, 437), ("STAGE 4", 512, 437),
                                    ("STAGE 5", 979, 437)]).page, "unknown")

    def test_dim_home_label_and_current_stage_from_a_live_log(self) -> None:
        # Scores and boxes from the Steam log of 2027-01-01. 主頁面 is the only tab read below 0.84.
        def scored(rows):
            return [Word.from_ocr(box, score, text) for text, score, box in rows]

        tabs = [("單人遊戲", .9996, (212, 665, 117, 33)), ("競技場", .998, (480, 668, 70, 28)), ("對戰", .9905, (366, 668, 54, 29)),
                ("卡片", .999, (740, 669, 42, 25)), ("商店", .999, (864, 669, 44, 29)), ("樂園", .999, (985, 669, 48, 27))]
        home = ("主頁面", .8307, (606, 671, 67, 23))
        solo = [("單人遊戲", .9992, (13, 34, 175, 38)), ("實戰演練", .996, (200, 476, 101, 28)),
                ("劇情", .9994, (612, 475, 53, 30)), ("對戰指南", .9999, (977, 479, 101, 27)), *tabs]
        page = self.reader.read(scored([*solo, home]), 1, 0.0, True, solo_target="dungeon")
        self.assertEqual((page.page, page.status, page.button), ("solo", "computer", (250, 490)))
        for bad in (("主頁面", .6, home[2]), ("主真面", .8307, home[2]), ("主頁面", .8307, (606, 300, 67, 23))):
            self.assertEqual(self.reader.read(scored([*solo, bad]), 1, 0.0, True, solo_target="dungeon").page, "unknown")

        lock = ("完成前一關卡即開放", .9997, (680, 378, 240, 27))
        stages = [("征戰迷城", .9986, (96, 35, 117, 28)), ("第3層", .9999, (49, 194, 71, 34)), ("第4層", .9996, (738, 194, 70, 34)),
                  ("STAGE 7", .9487, (586, 422, 111, 24)), ("STAGE 6", .9597, (124, 424, 106, 23)), *tabs, home]
        listed = self.reader.read(scored([*stages, lock]), 1, 0.0, True, solo_target="dungeon")
        self.assertEqual((listed.page, listed.button), ("dungeon", (177, 435)))
        # No lock on screen proves nothing. An open stage panel, or a daily run, must not pick another stage.
        self.assertEqual(self.reader.read(scored(stages), 1, 0.0, True, solo_target="dungeon").page, "unknown")
        panel = [*stages, lock, ("挑戰", .99, (900, 480, 66, 24))]
        self.assertEqual(self.reader.read(scored(panel), 1, 0.0, True, solo_target="dungeon").page, "unknown")
        self.assertEqual(self.reader.read(scored([*stages, lock]), 1, 0.0, True).page, "unknown")

    def test_stage_panel_and_deck_dialogs(self) -> None:
        stage = [(t.replace("2", "1") if t == "第2層" else t.replace("4", "1") if t == "STAGE 4" else t, x, y)
                 for t, x, y in STAGE]
        stage[1] = ("第1層", 420, 213)
        ready = self.read(stage, lit=False)
        self.assertEqual((ready.page, ready.button), ("stage", (933, 638)))
        confirm = self.read(DECK_CONFIRM, lit=False)
        self.assertEqual((confirm.page, confirm.status, confirm.deck_name, confirm.button),
                         ("deck_confirm", "ready", "範例三", (768, 632)))
        for title in (DECKS[:1], [("選擇牌組", 566, 75), ("征戰迷城", 714, 75)]):
            grid = self.read([*title, *DECKS[1:]], lit=False)
            self.assertEqual((grid.page, grid.status), ("deck_choice", "ranked"))
            self.assertEqual([name for name, _ in grid.options], ["範例一", "範例二", "範例三", "範例四"])
            self.assertEqual([key for key, _ in grid.deck_tabs], ["unlimited", "ranked"])

    def test_standalone_dungeon_nodes_accept_both_clients(self) -> None:
        nodes = json.loads((ROOT / "assets/resource/pipeline/dungeon.json").read_text(encoding="utf-8"))

        def hit(name, rows):
            x, y, w, h = nodes[name]["roi"]
            expected = nodes[name]["expected"]
            patterns = [expected] if isinstance(expected, str) else expected
            return any(re.search(p, text) for text, tx, ty in rows for p in patterns
                       if x <= tx < x + w and y <= ty < y + h)

        for name in ("识别_地城标题", "识别_地城单人模式", "识别_地城挑战文字", "识别_地城已选关卡", "识别_地城通关奖励"):
            self.assertTrue(hit(name, STAGE), name)
        for name in ("识别_地城牌组决定", "识别_地城确认牌组标题"):
            self.assertTrue(hit(name, DECK_CONFIRM), name)
        # Defeat on 2027-01-01. Zero silver proves only that the match ended.
        result = [("RESULT", 642, 72), ("獲得銀幣 +0", 1078, 201), ("確認品項", 1100, 267), ("累計迷城銀幣", 823, 249),
                  ("使用牌組", 745, 404), ("確認", 912, 405), ("再戰", 1110, 468), ("對戰紀錄", 742, 636), ("任務", 949, 636),
                  ("返回迷城", 1156, 636)]
        for name in ("识别_地城再战按钮", "识别_地城返回按钮"):
            self.assertTrue(hit(name, result), name)
        battle = json.loads((ROOT / "assets/resource/pipeline/battle.json").read_text(encoding="utf-8"))
        nodes.update(battle)
        for name in ("识别_基础战斗胜利结算", "识别_基础战斗失败结算", "识别_基础战斗异常提示"):
            self.assertFalse(hit(name, result), name)
        # Victory on 2027-01-01. The silver gain alone must prove it, as the WIN art may not be read.
        won = [("獲得銀幣 +3750", 1078, 201), ("挑戰下個敵人吧！", 1165, 596), *result[2:]]
        for name in ("识别_基础战斗胜利结算", "识别_地城再战按钮", "识别_地城返回按钮"):
            self.assertTrue(hit(name, won), name)
        for name in ("识别_基础战斗失败结算", "识别_基础战斗异常提示"):
            self.assertFalse(hit(name, won), name)
        # The round button wraps over two lines and must name exactly one side.
        for label, side in (("敵方", "识别_基础战斗对方回合"), ("結束", "识别_基础战斗玩家回合")):
            button = [(label, 1165, 305), ("回合", 1165, 339)]
            self.assertEqual([name for name in ("识别_基础战斗玩家回合", "识别_基础战斗对方回合") if hit(name, button)], [side])
        for rows in (STAGE, DECK_CONFIRM, DECKS):
            self.assertFalse(hit("识别_地城冲突提示", rows))

    def test_simplified_text_is_unchanged(self) -> None:
        for path in ("agent/daily/observation.py", "agent/daily/reward_pages.py", "agent/daily/menu.py"):
            source = (ROOT / path).read_text(encoding="utf-8")
            for text in re.findall(r'"([\u4e00-\u9fff]+)"', source):
                if not set(text) & set("對戰經練試煉盤謎獎勵麗開幣"):
                    with self.subTest(text=text):
                        self.assertIn(simplify(text), {text, simplify(simplify(text))})

    def test_purchase_words_stay_dangerous(self) -> None:
        for text in ("確認購買", "消費", "支付", "鑽石", "兌換券", "階級對戰", "隨機對戰"):
            self.assertRegex(simplify(text), "购买|消费|支付|钻石|卡包券|阶位|随机")

    def test_daily_reset_pages_from_live_screenshots(self) -> None:
        # Text, scores and centres read by the pinned OCR model on 2027-01-02.
        pages = json.loads((ROOT / "tests" / "fixtures" / "cht_daily_pages.json").read_text(encoding="utf-8"))
        for name, page in pages.items():
            with self.subTest(name):
                rows = [Word.from_ocr((x, y, 0, 0), score, text) for text, score, x, y in page["words"]]
                seen = self.reader.read(rows, 1, 0.0, page["nav"], cues=frozenset(page["cues"]))
                self.assertEqual([seen.page, seen.status, list(seen.button) if seen.button else None], page["want"])
        # A paid confirmation in the same place must never look free.
        confirm = pages["confirm"]
        paid = [Word.from_ocr((x, y, 0, 0), score, text.replace("免費購買1包", "消費500購買1包"))
                for text, score, x, y in confirm["words"]]
        self.assertNotEqual(self.reader.read(paid, 1, 0.0, False).page, "login_pack_confirm")

    def test_early_turn_extra_pp_button_requires_its_lit_color(self) -> None:
        # Mean RGB of the same patch on 2027-01-02. Turns 1 to 5 add a countdown, which the template rejects.
        nodes = json.loads((ROOT / "assets" / "resource" / "pipeline" / "battle.json").read_text(encoding="utf-8"))
        self.assertIn("识别_繁中额外能量倒数样式可用", nodes["识别_基础战斗额外能量可用"]["any_of"])
        color, text = nodes["识别_繁中额外能量倒数样式可用"]["all_of"]
        self.assertTrue(re.search(text["expected"], "PP+1"))
        for state, rgb, lit in (("available", (199, 80, 0), True), ("switched on", (254, 159, 22), True),
                                ("used", (110, 110, 109), False), ("opponent turn", (88, 38, 0), False)):
            with self.subTest(state):
                inside = all(low <= c <= high for low, c, high in zip(color["lower"], rgb, color["upper"]))
                self.assertEqual(inside, lit)

    def test_glowing_decide_button_from_a_live_run(self) -> None:
        # Text and scores from the Steam log of 2027-01-02, where this step stopped.
        def dialog(label, score, box=(736, 614, 62, 34), title="確認牌組"):
            return [Word.from_ocr(b, s, t) for t, s, b in (
                (title, .999, (576, 50, 122, 32)), ("使用以下牌組進行遊玩。", .999, (510, 153, 252, 23)),
                ("夜魔", .999, (486, 327, 92, 22)), ("取消", 1.0, (481, 615, 57, 32)), (label, score, box))]

        def button(rows):
            return self.reader.read(rows, 1, 0.0, False, solo_target="dungeon").button

        self.assertEqual(button(dialog("決定", .911)), (767, 631))
        self.assertEqual(button(dialog("决定", .926)), (767, 631))  # OCR may return the Simplified glyph.
        self.assertIsNone(button(dialog("決定", .6)))
        self.assertEqual(button(dialog("决定", .774)), (767, 631))
        self.assertIsNone(button(dialog("決定", .911, (700, 614, 62, 34))))
        self.assertIsNone(button(dialog("决定", .911, title="确认牌组")))

    def test_battle_key_settings_from_live_screens(self) -> None:
        # Regions and text read by the pinned OCR model on 2027-01-02.
        backend = MagicMock()
        rows = {(545, 52, 190, 40): "按鍵設定", (468, 618, 87, 37): "取消", (115, 383, 200, 34): "顯示卡片資訊視窗",
                (115, 446, 60, 34): "選擇", (719, 257, 242, 34): "點擊右鍵", (719, 319, 242, 34): "點擊右鍵"}

        def read(info, selection):
            shown = {**rows, (719, 383, 242, 34): info, (719, 446, 242, 34): selection}

            def recognize(node, override, *, frame):
                x, y, width, height = override[node]["roi"]
                roi = (x, y, width, height)
                return SimpleNamespace(all_results=[OCRResult(text=shown[roi], box=Rect(*roi), score=.93)])

            backend.recognize.side_effect = recognize
            return _Settings(backend).bindings(MagicMock())

        for text, info in (("點擊左鍵", CardInfo.LEFT), ("長按左鍵", CardInfo.HOLD), ("按下滑鼠中鍵", CardInfo.MIDDLE),
                           ("游標自動提示", CardInfo.HOVER)):
            self.assertEqual(read(text, "拖曳"), BattleControls(info, Selection.DRAG))
        self.assertEqual(read("點擊左鍵", "點擊"), BattleControls(CardInfo.LEFT, Selection.CLICK))
        self.assertEqual(read("點擊左鍵", "拖曳・點擊"), BattleControls(CardInfo.LEFT, Selection.BOTH))
        self.assertIsNone(read("點擊右鍵", "拖曳"))  # The same button also plays cards.


class ExpandedHandTests(unittest.TestCase):
    def test_low_stat_badges_still_mark_a_follower(self):
        """On the live Steam fan (2027-01-02) both badges sit about 40 pixels below the reference."""
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        for x in (420, 560):
            frame[570:591, x-11:x+12] = (20, 180, 80)
        frame[648:674, 413:427] = (200, 50, 20)
        frame[686:711, 413:427] = (20, 50, 200)
        backend = object.__new__(MaaBackend)
        backend.layout = load_layout(ROOT)
        self.assertEqual(backend.hand_cost_gems(frame), ((420, 580, True), (560, 580, False)))

    def test_foliage_beside_the_fan_is_not_a_cost_gem(self):
        """Colours and columns measured on a raw STAGE 6 frame (2027-01-02); JPEG copies hide this."""
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        frame[555:580, 248:281] = (80, 139, 100)
        for x in (316, 454):
            frame[566:597, x-15:x+16] = (40, 165, 90)
        backend = object.__new__(MaaBackend)
        backend.layout = load_layout(ROOT)
        self.assertEqual([gem[0] for gem in backend.hand_cost_gems(frame)], [316, 454])

    def test_opening_fan_is_waited_for_instead_of_clicked_again(self):
        fan = ((316, 580, True), (453, 581, True))
        states = [(), fan[:1], ((330, 590, True), (460, 590, True)), fan, fan, fan]
        runner = object.__new__(BattleRunner)
        runner.backend = MagicMock()
        runner.backend.is_stopping.return_value = False
        runner.backend.hand_cost_gems.side_effect = lambda frame: states[frame]
        runner.backend.capture_frame.side_effect = range(1, 6)
        with patch("runtime.battle_runner.time.sleep"):
            self.assertEqual(runner._settled_fan(0, 2), 4)
        runner.backend.tap.assert_not_called()


if __name__ == "__main__":
    unittest.main()
