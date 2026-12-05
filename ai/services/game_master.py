"""把已經結算完的事件交給現有的 AI Provider 改寫成敘事。"""

import re

from ai.exceptions import AIError
from ai.services.content import (
    CLASSES,
    ITEMS,
    LOCATIONS,
    NPC_BRIEF,
    RULES,
    WORLD_BIBLE,
)
from mysite.ai.registry import get_provider


def clean_narrative(text):
    """確認 AI 回傳的是可用文字，並去掉 HTML。"""

    if not isinstance(text, str):
        raise AIError("AI 回傳的內容不是文字。")

    cleaned = re.sub(r"<[^>]+>", "", text)
    cleaned = cleaned.replace("\x00", "").strip()
    if not cleaned:
        raise AIError("AI 回傳了空白內容。")
    if len(cleaned) > 1800:
        cleaned = cleaned[:1800].rstrip() + "…"
    return cleaned


def _clip(text, limit=220):
    compact = " ".join(str(text).split())
    if len(compact) <= limit:
        return compact
    return compact[:limit] + "…"


def _inventory_text(inventory):
    lines = []
    for code, meta in ITEMS.items():
        quantity = inventory.get(code, 0)
        if quantity:
            lines.append(f"- {meta['name']} x{quantity}：{meta['description']}")
    if not lines:
        return "背包是空的。"
    return "\n".join(lines)


def _recent_lines(session):
    recent = list(session.messages.order_by("-id")[:6])
    recent.reverse()
    speakers = {
        "player": "玩家",
        "gm": "說書人",
        "dice": "骰子",
        "system": "系統",
    }
    if not recent:
        return "（還沒有先前的紀錄。）"
    return "\n".join(
        f"{speakers.get(message.kind, '紀錄')}：{_clip(message.content)}"
        for message in recent
    )


def build_prompt(session, planned):
    """組裝一次說書所需的短上下文，不附上全部歷史。"""

    job = CLASSES[session.character_class]
    place = LOCATIONS[planned.location]
    rules = "\n".join(f"- {rule}" for rule in RULES)
    combat = planned.combat
    if combat.get("active"):
        combat_text = f"戰鬥進行中。空洞骷髏剩餘生命 {combat.get('enemy_hp', 0)} / 30。"
    elif planned.is_complete:
        combat_text = "空洞骷髏已被擊敗，第一章結束。"
    else:
        combat_text = "目前沒有戰鬥。"

    npc_text = "玩家還沒有和艾德里克深談。"
    if planned.flags.get("met_eldric"):
        npc_text = NPC_BRIEF
        if planned.flags.get("supplies_received"):
            npc_text += "\n鐵劍與藥水的交易已經完成，他不會再給一次。"
        if planned.flags.get("has_tower_clue"):
            npc_text += "\n他已經告訴玩家：鑰匙在村外廢祠。"

    return f"""
你是《灰燼誓約 ASHEN OATH》的遊戲主持人。請用繁體中文（台灣用語）寫 80 到 160 字的黑暗奇幻敘事。
以第二人稱「你」稱呼玩家。不要使用 Markdown 標題，不要輸出 HTML。
結尾用 2 到 3 行建議下一步，每行以「・」開頭，而且只能建議玩家現在做得到的事。

{WORLD_BIBLE}

世界規則：
{rules}

玩家：{session.character_name}
職業：{job['name']}（{job['english']}）
力量 {session.strength}、敏捷 {session.dexterity}、智力 {session.intelligence}
生命 {planned.hp}/{session.max_hp}，理智 {planned.san}/{session.max_san}
地點：{place['name']}。{place['caption']}
劇情階段：{planned.stage}
{combat_text}

背包：
{_inventory_text(planned.inventory)}

NPC：
{npc_text}

最近紀錄：
{_recent_lines(session)}

系統結算（這是唯一事實，請沿用其中的數字與結果，不要改寫）：
{planned.event_summary}

請只描寫這次結算的結果與當下氣氛。
""".strip()


def build_opening_prompt(session):
    job = CLASSES[session.character_class]
    return f"""
你是《灰燼誓約 ASHEN OATH》的遊戲主持人。請用繁體中文寫 80 到 140 字的開場。
玩家名為{session.character_name}，職業是{job['name']}，剛剛在灰燼村莊的石板上醒來，記憶殘缺，遠處有一座被恐懼包圍的鐘塔。
不要發放物品，不要開始戰鬥，不要跳到結局。
結尾給 2 到 3 個下一步，每行以「・」開頭。不要使用 HTML。

{WORLD_BIBLE}
""".strip()


class GameMaster:
    """沿用 get_provider(name).generate(prompt)。"""

    def narrate_opening(self, session):
        provider = get_provider(session.provider)
        return clean_narrative(provider.generate(build_opening_prompt(session)))

    def narrate(self, session, planned):
        provider = get_provider(session.provider)
        return clean_narrative(provider.generate(build_prompt(session, planned)))
