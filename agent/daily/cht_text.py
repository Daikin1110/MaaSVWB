"""Map text read from the Traditional Chinese client to the wording of the Simplified client.

Page rules, safety checks and mission parsing stay in one language. Every mapping below was read
from the Steam client (2027-01-01) unless a comment says otherwise. Text without Traditional
characters is returned unchanged, apart from the labels below that are spelled alike in both scripts.
"""
from __future__ import annotations

import re

from battle_engine.cht_chars import TO_SIMPLIFIED

# Whole labels. Anything shorter than a phrase belongs here, never in _PHRASES.
_LABELS = {
    "詳細": "详情",
    "樂園課題": "乐园任务", "每週課題": "每周任务", "每日課題": "每日任务",
    "完成獎勵": "通关奖励", "首次完成獎勵": "首次通关奖励",
    "完成前一關卡即開放": "完成上一关卡后解锁",
    "創建新牌組": "新牌组",
    "練習模式": "练习",
    "附加內容商店": "装饰商店",
    "以兌換券購買": "用卡包券购买",
    "每日限定1次": "1天1次", "限定1包": "限购1包",
    "使用以下牌組進行遊玩。": "使用以下牌组进行对战。",
    "已領取所有禮物。": "已经领取所有礼物。",
    "領取紀錄": "领取记录",
    # Plaza menu, guild chat and public spectating.
    "對戰綜合專區": "对战入口", "綜合專區": "对战入口",
    "尚未選擇訊息": "未选择消息", "請輸入訊息": "请输入文字", "送出": "发送",
    "快速遊玩": "快速游戏", "對戰空間": "对战区域", "對戰紀錄": "回放", "連勝制對戰": "连胜对战",
    "選擇中的類別": "当前所选类别", "篩選類別": "筛选类别",
    "室長": "房主", "對戰中": "正在对战", "退出對戰室": "退出房间",
    "確定要退出對戰室嗎？": "确定要退出房间吗？", "確定要結束觀戰嗎？": "确定结束观战吗？",
    "傳送至歐絲的位置": "传送至欧丝",
    "是否要退出闇影詩章樂園": "要退出影之诗乐园", "並返回主頁面？": "并返回主界面吗？",
}
# Longest first. Applied inside longer lines such as deck titles and mission goals.
_PHRASES = (
    ("闇影詩章樂園", "影之诗乐园"),
    ("超過領取期限的禮物", "超过期限的礼物"),
    ("離下次任務更新還有", "离下一个任务更新还有"),
    ("征戰迷城", "地城试炼"), ("解謎學堂", "盘面解谜"), ("對戰教學", "对战教程"),
    ("實戰演練", "电脑对战"), ("單人遊戲", "单人模式"), ("活動一覽", "庆典一览"),
    ("公會交誼區", "公会休闲区"), ("起始系列", "基础系列"), ("主頁面", "主界面"), ("選單", "菜单"),
    ("階級", "阶位"), ("紅色乙太", "乙太"), ("登入", "登录"), ("訊息", "消息"),
    ("從者", "随从"), ("卡片", "卡牌"), ("兌換券", "卡包券"),
)
_TRADITIONAL = frozenset(map(chr, TO_SIMPLIFIED))
_STAGE = re.compile(r"STAGE(\d{1,2})", re.IGNORECASE)
_SEASON = re.compile(r"Season(\d{1,3})", re.IGNORECASE)


def _mission(text: str) -> str:
    """Goal titles differ in word order. The planner accepts only complete known sentences."""
    text = re.sub(r"(使用\d+次)(随从|法术|护符)卡(?!牌)", r"\1\2", text)
    text = re.sub(r"^进行(\d+)次(进化或超进化|超进化|进化)$", r"\2\1次", text)
    return re.sub(r"(^|中)获得(\d+)胜$", r"\1获得\2次胜利", text)


def label_score(text: str, score: float) -> float:
    """Steam logs put the unobstructed bottom tab 主頁面 at 0.81 to 0.93, while every other tab exceeds 0.98.

    An exact read of all three glyphs is accepted as a button label. Its position is still checked by each page.
    """
    return max(score, .95) if text == "主頁面" and score >= .75 else score


def simplify(text: str, x: int = 0) -> str:
    """Convert one whitespace-free OCR line. `x` is its centre on the 1280-pixel frame."""
    if match := _STAGE.fullmatch(text):
        return f"关卡{match[1]}"
    if re.fullmatch(r"[✓✔√]?CLEAR", text):
        return text.replace("CLEAR", "完成")
    if text == "課題":
        # The plaza header uses this word for its button, and the board for its page title.
        return "乐园任务" if x >= 600 else "任务"
    if match := _SEASON.fullmatch(text):
        return f"第{match[1]}赛季"
    if re.fullmatch(r"PP[\d/]*", text):
        return "能量点" + text[2:]
    if label := _LABELS.get(text.replace("?", "？")):
        return label
    if not _TRADITIONAL.intersection(text):
        return text
    for source, target in _PHRASES:
        text = text.replace(source, target)
    text = _SEASON.sub(r"第\1赛季", text)
    return _mission(text.translate(TO_SIMPLIFIED))
