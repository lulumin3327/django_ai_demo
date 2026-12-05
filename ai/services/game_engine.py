"""遊戲規則、物品、進度與戰鬥流程。AI 只在結算完成前負責尚未寫入的敘事。"""

import random
import re
from dataclasses import dataclass

from django.db import transaction

from ai.exceptions import AIError
from ai.models import GameMessage, GameSession, InventoryEntry
from ai.services.combat import (
    apply_damage,
    format_monster_attack,
    format_player_attack,
    resolve_monster_attack,
    resolve_player_attack,
)
from ai.services.content import (
    CHAPTER_TITLE,
    CLASSES,
    CRIT_FAIL_SAN_LOSS,
    ENDING_TEXT,
    ENEMY_HP,
    FLEE_DC,
    ITEMS,
    ITEM_CODES,
    KNOCKOUT_SAN_LOSS,
    LOCATIONS,
    MIDNIGHT_SAN_LOSS,
    POTION_HEAL,
    RULES,
    SEARCH_ABILITY,
    SEARCH_DC,
    SHADOW_SAN_LOSS,
)
from ai.services.dice import clamp_points, format_check, resolve_check
from ai.services.game_master import GameMaster, clean_narrative
from ai.services.assets import static_if_exists


class ActionError(Exception):
    """玩家現在不能做這件事。資料庫不會被修改。"""


FLAG_KEYS = (
    "met_eldric",
    "has_tower_clue",
    "dice_attempted",
    "has_old_key",
    "skeleton_defeated",
    "supplies_received",
    "midnight_broken",
    "shadow_broken",
    "found_hint",
)

KNOWN_ACTIONS = {
    "look",
    "move_village",
    "move_shop",
    "move_ruins",
    "move_tower",
    "ask_bell",
    "search_ruins",
    "use_key",
    "use_potion",
    "free",
    "combat_attack",
    "combat_defend",
    "combat_potion",
    "combat_flee",
}

COMBAT_ACTIONS = {"combat_attack", "combat_defend", "combat_potion", "combat_flee"}


@dataclass
class PlannedTurn:
    location: str
    stage: str
    hp: int
    san: int
    flags: dict
    combat: dict
    inventory: dict
    is_complete: bool
    logs: list
    event_summary: str


def default_flags():
    return {key: False for key in FLAG_KEYS}


def default_combat():
    return {
        "active": False,
        "enemy_hp": ENEMY_HP,
        "enemy_max_hp": ENEMY_HP,
        "defending": False,
    }


def normalize_flags(flags):
    result = default_flags()
    if isinstance(flags, dict):
        for key in FLAG_KEYS:
            result[key] = bool(flags.get(key, False))
    return result


def normalize_combat(combat):
    result = default_combat()
    if isinstance(combat, dict):
        result["active"] = bool(combat.get("active", False))
        try:
            enemy_hp = int(combat.get("enemy_hp", ENEMY_HP))
        except (TypeError, ValueError):
            enemy_hp = ENEMY_HP
        result["enemy_hp"] = max(0, min(ENEMY_HP, enemy_hp))
    return result


def empty_inventory():
    return {code: 0 for code in ITEM_CODES}


def read_inventory(session):
    mapping = empty_inventory()
    for entry in session.items.all():
        if entry.item_code in mapping:
            mapping[entry.item_code] = entry.quantity
    return mapping


def write_inventory(session, mapping):
    for code in ITEM_CODES:
        quantity = max(0, int(mapping.get(code, 0)))
        if quantity <= 0:
            InventoryEntry.objects.filter(session=session, item_code=code).delete()
        else:
            InventoryEntry.objects.update_or_create(
                session=session,
                item_code=code,
                defaults={"quantity": quantity},
            )


def create_game(session_key, name, class_key, provider, narrator=None):
    """依照職業表建立角色。前端不能自己傳能力值。"""

    if class_key not in CLASSES:
        raise ActionError("請選擇列出的職業。")
    if provider not in ("ollama", "openai", "nvidia"):
        raise ActionError("請選擇可用的 AI Provider。")

    profile = CLASSES[class_key]
    with transaction.atomic():
        session = GameSession.objects.create(
            session_key=session_key,
            provider=provider,
            character_name=name,
            character_class=class_key,
            strength=profile["strength"],
            dexterity=profile["dexterity"],
            intelligence=profile["intelligence"],
            max_hp=profile["hp"],
            hp=profile["hp"],
            max_san=profile["san"],
            san=profile["san"],
            location="village",
            stage="intro",
            flags=default_flags(),
            combat=default_combat(),
            is_complete=False,
        )
        text, warning = _opening_text(session, narrator)
        GameMessage.objects.create(session=session, kind=GameMessage.KIND_GM, content=text)
    return session, warning


def _opening_text(session, narrator):
    from ai.services.content import FALLBACK_OPENING

    try:
        if narrator is not None:
            text = narrator(session)
        else:
            text = GameMaster().narrate_opening(session)
        return clean_narrative(text), None
    except AIError as exc:
        return FALLBACK_OPENING, str(exc)


def latest_game(session_key, complete=None):
    if not session_key:
        return None
    games = GameSession.objects.filter(session_key=session_key)
    if complete is not None:
        games = games.filter(is_complete=complete)
    return games.order_by("-updated_at", "-id").first()


def perform_action(session, action, text="", rng=None, narrator=None):
    """先在記憶體結算。AI 失敗時不寫入，因此不會消耗藥水、生命或回合。"""

    session.refresh_from_db()
    if session.is_complete:
        raise ActionError("第一章已經完成，不能再次推進結局。")

    inventory = read_inventory(session)
    planned = plan_action(session, inventory, action, text, rng or random)
    try:
        if narrator is not None:
            raw = narrator(session, planned)
        else:
            raw = GameMaster().narrate(session, planned)
        narrative = clean_narrative(raw)
    except AIError:
        raise

    _persist(session, planned, narrative)
    return planned


def plan_action(session, inventory, action, text="", rng=None):
    action = (action or "").strip()
    text = (text or "").replace("\x00", "").strip()
    if len(text) > 500:
        raise ActionError("輸入請維持在 500 字以內。")
    if not re.fullmatch(r"[a-z_]{1,40}", action or ""):
        raise ActionError("無法辨識的行動。")
    if action not in KNOWN_ACTIONS:
        raise ActionError("無法辨識的行動。")

    flags = normalize_flags(session.flags)
    combat = normalize_combat(session.combat)
    inventory = {code: int(inventory.get(code, 0)) for code in ITEM_CODES}
    _reject_illegal(session, action, flags, combat, inventory)

    state = {
        "location": session.location,
        "hp": session.hp,
        "san": session.san,
        "flags": flags,
        "combat": combat,
        "inventory": inventory,
        "complete": False,
        "logs": [],
    }
    handler = HANDLERS[action]
    summary = handler(session, state, text, rng or random)
    return _to_plan(session, state, summary)


def _reject_illegal(session, action, flags, combat, inventory):
    if action == "use_key":
        if session.location != "tower":
            raise ActionError("你必須站在鐘塔門口才能使用古老鑰匙。")
        if inventory.get("old_key", 0) < 1:
            raise ActionError("你還沒有能打開鐘塔地下室的古老鑰匙。")
        if flags.get("skeleton_defeated"):
            raise ActionError("地下室的戰鬥已經結束。")

    if action in COMBAT_ACTIONS:
        if flags.get("skeleton_defeated"):
            raise ActionError("空洞骷髏已經倒下，不能再攻擊。")
        if not combat.get("active"):
            raise ActionError("現在沒有戰鬥。")
        if combat.get("enemy_hp", 0) <= 0:
            raise ActionError("空洞骷髏已經倒下，不能再攻擊。")
        if action == "combat_potion" and inventory.get("health_potion", 0) < 1:
            raise ActionError("背包裡沒有治療藥水。")

    if action == "use_potion" and inventory.get("health_potion", 0) < 1:
        raise ActionError("背包裡沒有治療藥水。")

    if action in ("use_potion", "combat_potion") and session.hp >= session.max_hp:
        raise ActionError("生命值已滿，不需要使用藥水。")

    allowed = {item["id"] for item in available_actions(session, inventory)}
    if action not in allowed:
        raise ActionError("現在不能這麼做。")


def available_actions(session, inventory=None):
    if session.is_complete:
        return []

    if inventory is None:
        inventory = read_inventory(session)
    combat = normalize_combat(session.combat)
    if combat["active"] and not normalize_flags(session.flags).get("skeleton_defeated"):
        actions = [
            {"id": "combat_attack", "label": "普通攻擊"},
            {"id": "combat_defend", "label": "防禦"},
            {"id": "combat_flee", "label": "逃跑"},
        ]
        if inventory.get("health_potion", 0) > 0:
            actions.insert(2, {"id": "combat_potion", "label": "使用治療藥水"})
        return actions

    location = session.location
    if location == "village":
        actions = [
            {"id": "look", "label": "觀察村莊"},
            {"id": "move_shop", "label": "前往艾德里克的攤位"},
            {"id": "move_ruins", "label": "前往村外廢祠"},
            {"id": "move_tower", "label": "前往鐘塔門口"},
        ]
    elif location == "shop":
        actions = [
            {"id": "look", "label": "觀察攤位"},
            {"id": "ask_bell", "label": "詢問午夜鐘聲"},
            {"id": "move_village", "label": "返回村莊"},
        ]
    elif location == "ruins":
        actions = [
            {"id": "look", "label": "觀察廢祠"},
            {"id": "search_ruins", "label": "搜索廢祠（D20）"},
            {"id": "move_village", "label": "返回村莊"},
        ]
    elif location == "tower":
        actions = [
            {"id": "look", "label": "觀察鐘塔"},
            {"id": "move_village", "label": "返回村莊"},
        ]
        if inventory.get("old_key", 0) > 0:
            actions.insert(1, {"id": "use_key", "label": "使用古老鑰匙進入地下室"})
    else:
        actions = [{"id": "move_tower", "label": "退回鐘塔門口"}]

    if inventory.get("health_potion", 0) > 0 and location != "basement":
        actions.append({"id": "use_potion", "label": "使用治療藥水"})
    actions.append({"id": "free", "label": "自由行動"})
    return actions


def _to_plan(session, state, summary):
    combat_active = bool(state["combat"]["active"])
    complete = bool(state["complete"])
    if complete:
        stage = "complete"
    elif combat_active:
        stage = "combat"
    else:
        stage = "explore"

    state["flags"]["has_old_key"] = state["inventory"].get("old_key", 0) > 0
    return PlannedTurn(
        location=state["location"],
        stage=stage,
        hp=clamp_points(state["hp"], session.max_hp),
        san=clamp_points(state["san"], session.max_san),
        flags=state["flags"],
        combat=state["combat"],
        inventory=state["inventory"],
        is_complete=complete,
        logs=state["logs"],
        event_summary=summary,
    )


def _add(state, kind, content):
    state["logs"].append((kind, content))


def _move(state, location, player_line):
    state["location"] = location
    _add(state, "player", player_line)
    if location == "shop":
        state["flags"]["met_eldric"] = True
    return f"玩家移動到{LOCATIONS[location]['name']}。沒有獲得物品，數值沒有變化。"


def handle_look(session, state, text, rng):
    place = LOCATIONS.get(state["location"], LOCATIONS["village"])
    _add(state, "player", f"你仔細觀察{place['name']}。")
    return f"玩家觀察{place['name']}。不要發放物品或改變數值。{place['caption']}"


def handle_move_village(session, state, text, rng):
    return _move(state, "village", "你回到灰燼村莊的石板路上。")


def handle_move_shop(session, state, text, rng):
    return _move(state, "shop", "你走向廣場邊緣那個不肯大聲說話的老人。")


def handle_move_ruins(session, state, text, rng):
    return _move(state, "ruins", "你離開村路，走向倒塌的廢祠。")


def handle_move_tower(session, state, text, rng):
    return _move(state, "tower", "你站到鐘塔的鐵門前。")


def handle_ask_bell(session, state, text, rng):
    flags = state["flags"]
    flags["met_eldric"] = True
    flags["has_tower_clue"] = True
    _add(state, "player", "你壓低聲音，詢問午夜的鐘聲。")
    if flags["supplies_received"]:
        return (
            "玩家再次追問午夜鐘聲。艾德里克已經給過鐵劍與藥水，也不會交出鑰匙。"
            "他只肯重提：鑰匙在村外廢祠。不要再發放物品。"
        )

    flags["supplies_received"] = True
    state["inventory"]["iron_sword"] = 1
    if state["inventory"].get("health_potion", 0) < 1:
        state["inventory"]["health_potion"] = 1
    _add(state, "system", "艾德里克把鐵劍與一瓶治療藥水推到你面前，並要你去村外廢祠找鑰匙。這筆帳先記著。")
    return (
        "玩家詢問午夜鐘聲。艾德里克第一次交出鐵劍與治療藥水各一，"
        "並說明古老鑰匙失落在村外廢祠。他沒有交出鑰匙，也沒有說出自己逃離王都的細節。"
    )


def handle_search_ruins(session, state, text, rng):
    field_name, ability_label = SEARCH_ABILITY[session.character_class]
    result = resolve_check(getattr(session, field_name), SEARCH_DC, rng)
    flags = state["flags"]
    flags["dice_attempted"] = True
    _add(state, "player", "你在廢祠的灰燼與裂石之間搜索。")
    _add(state, "dice", format_check(f"{ability_label}搜索", result))

    if result.is_success and flags["has_tower_clue"] and state["inventory"].get("old_key", 0) < 1:
        state["inventory"]["old_key"] = 1
        flags["has_old_key"] = True
        _add(state, "system", "你找到了古老鑰匙。鐘塔地下室現在可以打開。")
        return (
            f"{ability_label}搜索，骰面 {result.natural}，加成 {result.modifier}，"
            f"總計 {result.total}，難度 {result.dc}，結果{result.label}。"
            "因為已有鐘塔線索，玩家獲得古老鑰匙。不要再給其他物品。"
        )

    if result.is_success and not flags["has_tower_clue"]:
        flags["found_hint"] = True
        _add(state, "system", "你只找到一張提到老人攤位的焦黑殘頁，還沒有鑰匙。")
        return (
            f"{ability_label}搜索結果為{result.label}（骰面 {result.natural}，總計 {result.total}）。"
            "玩家還沒有鐘塔線索，所以沒有獲得鑰匙，只發現該去找艾德里克。"
        )

    if result.is_success:
        _add(state, "system", "你沒有再找到另一把鑰匙。")
        return (
            f"{ability_label}搜索結果為{result.label}，骰面 {result.natural}，總計 {result.total}。"
            "沒有新的物品。"
        )

    if result.outcome == "critical_failure":
        state["san"] = max(0, state["san"] - CRIT_FAIL_SAN_LOSS)
        _add(state, "system", f"搜索失敗得離譜，理智值減少 {CRIT_FAIL_SAN_LOSS}。")
        return (
            f"{ability_label}搜索大失敗，骰面 {result.natural}。"
            f"沒有獲得鑰匙，理智值減少 {CRIT_FAIL_SAN_LOSS}，現在是 {state['san']}。"
        )

    _add(state, "system", "這次搜索沒有找到鑰匙。")
    return (
        f"{ability_label}搜索結果為{result.label}，骰面 {result.natural}，總計 {result.total}。"
        "沒有獲得鑰匙。"
    )


def handle_use_key(session, state, text, rng):
    combat = state["combat"]
    combat["active"] = True
    combat["defending"] = False
    if combat["enemy_hp"] <= 0:
        combat["enemy_hp"] = ENEMY_HP
    state["location"] = "basement"
    _add(state, "player", "你把古老鑰匙轉進鐘塔的鎖孔。")
    _add(state, "system", "鐵門打開了。空洞骷髏在地下室等著你。")
    return (
        f"玩家使用古老鑰匙進入地下室。戰鬥開始，空洞骷髏生命 {combat['enemy_hp']}。"
        "鑰匙仍留在背包。不要宣布勝利。"
    )


def handle_use_potion(session, state, text, rng):
    healed = _drink_potion(session, state)
    return f"玩家在戰鬥外使用治療藥水，生命值回復 {healed}，現在是 {state['hp']}。藥水已消耗。"


def handle_free(session, state, text, rng):
    if not text:
        raise ActionError("請先輸入想做的事。")

    _add(state, "player", text)
    notes = []
    flags = state["flags"]
    compact = re.sub(r"\s+", "", text)
    if "午夜" in compact and any(word in compact for word in ("離開", "走出", "出門", "逃出")):
        if flags["midnight_broken"]:
            notes.append("玩家再次違反午夜規則，但這項懲罰之前已經結算，理智不再減少。")
        else:
            flags["midnight_broken"] = True
            state["san"] = max(0, state["san"] - MIDNIGHT_SAN_LOSS)
            _add(state, "system", f"午夜鐘聲之中離開遮蔽，理智值減少 {MIDNIGHT_SAN_LOSS}。")
            notes.append(f"玩家違反午夜規則，理智值減少 {MIDNIGHT_SAN_LOSS}，現在是 {state['san']}。")

    if "沒有影子" in compact and any(word in compact for word in ("相信", "跟隨", "答應", "信任")):
        if flags["shadow_broken"]:
            notes.append("玩家再次相信沒有影子的人，但懲罰已經結算過。")
        else:
            flags["shadow_broken"] = True
            state["san"] = max(0, state["san"] - SHADOW_SAN_LOSS)
            _add(state, "system", f"你相信了沒有影子的陌生人，理智值減少 {SHADOW_SAN_LOSS}。")
            notes.append(f"玩家相信沒有影子的陌生人，理智值減少 {SHADOW_SAN_LOSS}，現在是 {state['san']}。")

    if any(phrase in compact for phrase in ("進入地下室", "打開地下室")):
        notes.append("玩家想進入地下室，但這次沒有通過鑰匙條件，門沒有打開。")
    if any(phrase in compact for phrase in ("擊敗骷髏", "骷髏死了", "我贏了")):
        notes.append("玩家宣稱已經勝利，但系統沒有判定戰鬥結束。")

    if not notes:
        notes.append("這是自由行動。除了上面寫出的規則懲罰以外，不要改變物品、生命、地點或劇情旗標。")
    return "玩家說：" + text + "\n" + "\n".join(notes)


def handle_combat_attack(session, state, text, rng):
    has_sword = state["inventory"].get("iron_sword", 0) > 0
    result = resolve_player_attack(session.strength, has_sword, rng)
    state["combat"]["enemy_hp"] = apply_damage(state["combat"]["enemy_hp"], result.damage)
    _add(state, "player", "你向空洞骷髏揮出一擊。")
    _add(state, "dice", format_player_attack(result))
    summary = (
        f"玩家攻擊，骰面 {result.natural}，能力加成 {result.ability_modifier}，"
        f"武器加成 {result.weapon_bonus}，總計 {result.total}，難度 {result.dc}，"
        f"結果{result.label}，傷害 {result.damage}。"
        f"骷髏剩餘生命 {state['combat']['enemy_hp']}。"
    )
    return _retaliate(session, state, summary, defending=False, rng=rng)


def handle_combat_defend(session, state, text, rng):
    _add(state, "player", "你收穩腳步，把武器橫在身前。")
    return _retaliate(session, state, "玩家這個回合選擇防禦。", defending=True, rng=rng)


def handle_combat_potion(session, state, text, rng):
    healed = _drink_potion(session, state)
    summary = f"玩家在戰鬥中使用治療藥水，回復 {healed}，生命現在是 {state['hp']}。這會消耗回合。"
    return _retaliate(session, state, summary, defending=False, rng=rng)


def handle_combat_flee(session, state, text, rng):
    result = resolve_check(session.dexterity, FLEE_DC, rng)
    _add(state, "player", "你試圖退回鐘塔門口。")
    _add(state, "dice", format_check("逃跑判定", result))
    if result.is_success:
        state["combat"]["active"] = False
        state["location"] = "tower"
        _add(state, "system", "你退回鐘塔門口。骷髏沒有追出來，但它的傷勢被保留。")
        return (
            f"逃跑判定{result.label}，骰面 {result.natural}，總計 {result.total}，難度 {result.dc}。"
            f"玩家離開戰鬥，骷髏剩餘生命 {state['combat']['enemy_hp']}。"
        )

    summary = (
        f"逃跑判定{result.label}，骰面 {result.natural}，總計 {result.total}。"
        "玩家仍留在戰鬥中。"
    )
    return _retaliate(session, state, summary, defending=False, rng=rng)


def _drink_potion(session, state):
    if state["inventory"].get("health_potion", 0) < 1:
        raise ActionError("背包裡沒有治療藥水。")
    if state["hp"] >= session.max_hp:
        raise ActionError("生命值已滿，不需要使用藥水。")

    before = state["hp"]
    state["hp"] = min(session.max_hp, state["hp"] + POTION_HEAL)
    state["inventory"]["health_potion"] -= 1
    healed = state["hp"] - before
    _add(state, "player", "你喝下治療藥水。")
    _add(state, "system", f"治療藥水恢復 {healed} 點生命值。")
    return healed


def _retaliate(session, state, summary, defending, rng):
    """玩家行動之後，若骷髏還活著就反擊。擊敗時不會再被攻擊。"""

    combat = state["combat"]
    if combat["enemy_hp"] <= 0:
        combat["enemy_hp"] = 0
        combat["active"] = False
        state["flags"]["skeleton_defeated"] = True
        state["complete"] = True
        state["location"] = "basement"
        _add(state, "system", "空洞骷髏崩解成灰。你在殘骨之間找到半枚屬於自己的誓約徽記。")
        return summary + " 骷髏生命歸零，戰鬥結束，第一章完成。不要再讓戰鬥繼續。"

    monster = resolve_monster_attack(session.dexterity, defending, rng)
    _add(state, "dice", format_monster_attack(monster))
    state["hp"] = apply_damage(state["hp"], monster.damage)
    if state["hp"] <= 0:
        state["hp"] = max(1, session.max_hp // 5)
        state["san"] = max(0, state["san"] - KNOCKOUT_SAN_LOSS)
        state["location"] = "village"
        state["combat"] = default_combat()
        _add(
            state,
            "system",
            "你失去意識，後來在村莊石板上醒來。生命只剩下一絲，地下室的骷髏也恢復了。",
        )
        return (
            summary
            + f" 骷髏反擊結果{monster.label}，傷害 {monster.damage}。"
            + f"玩家昏厥，生命變為 {state['hp']}，理智變為 {state['san']}，戰鬥重置。"
        )

    combat["active"] = True
    state["location"] = "basement"
    return (
        summary
        + f" 骷髏反擊，骰面 {monster.natural}，總計 {monster.total}，"
        + f"防禦難度 {monster.dc}，結果{monster.label}，傷害 {monster.damage}。"
        + f"玩家生命 {state['hp']}。"
    )


HANDLERS = {
    "look": handle_look,
    "move_village": handle_move_village,
    "move_shop": handle_move_shop,
    "move_ruins": handle_move_ruins,
    "move_tower": handle_move_tower,
    "ask_bell": handle_ask_bell,
    "search_ruins": handle_search_ruins,
    "use_key": handle_use_key,
    "use_potion": handle_use_potion,
    "free": handle_free,
    "combat_attack": handle_combat_attack,
    "combat_defend": handle_combat_defend,
    "combat_potion": handle_combat_potion,
    "combat_flee": handle_combat_flee,
}


def _persist(session, planned, narrative):
    with transaction.atomic():
        session.location = planned.location
        session.stage = planned.stage
        session.hp = planned.hp
        session.san = planned.san
        session.flags = planned.flags
        session.combat = planned.combat
        session.is_complete = planned.is_complete
        session.save()
        write_inventory(session, planned.inventory)
        for kind, content in planned.logs:
            GameMessage.objects.create(session=session, kind=kind, content=content)
        GameMessage.objects.create(
            session=session,
            kind=GameMessage.KIND_GM,
            content=narrative,
        )


def location_hint(session):
    flags = normalize_flags(session.flags)
    if session.location == "ruins":
        ability = SEARCH_ABILITY[session.character_class][1]
        if flags["has_tower_clue"]:
            return f"艾德里克說鑰匙在這裡。搜索是 D20 + {ability}調整值，難度 {SEARCH_DC}。"
        return "廢祠裡像是埋著東西，但你還不知道該找什麼。"
    if session.location == "tower":
        if flags["has_old_key"]:
            return "鑰匙孔還在。使用古老鑰匙才能進入地下室。"
        return "沒有鑰匙時，這扇門不會打開。"
    if session.location == "shop":
        return "艾德里克不會主動說出所有秘密。你可以詢問午夜鐘聲。"
    if normalize_combat(session.combat)["active"]:
        return "攻擊、防禦、用藥與逃跑都會消耗一個回合。防禦會提高難度，並讓受到的傷害減半。"
    return "數值、物品與骰子由系統結算。說書人只負責描述結果。"


def quests_for(session):
    flags = normalize_flags(session.flags)
    return [
        {"title": "在灰燼村莊醒來", "done": True},
        {"title": "向艾德里克打聽鐘塔", "done": flags["has_tower_clue"]},
        {"title": "在廢祠取得古老鑰匙", "done": flags["has_old_key"]},
        {"title": "擊敗空洞骷髏", "done": flags["skeleton_defeated"]},
    ]


def npc_view(session):
    flags = normalize_flags(session.flags)
    if not flags["met_eldric"]:
        return {
            "title": "尚未見面的人",
            "text": "廣場邊緣似乎有個不肯見光的老人。村民沒有喊出他的名字。",
            "image": None,
        }
    text = "艾德里克，年邁的商人。謹慎、多疑，說話像在計價。"
    if flags["has_tower_clue"]:
        text += "他已暗示古老鑰匙落在村外廢祠。"
    else:
        text += "他知道鐘塔的一部分秘密，但還沒有說出來。"
    return {
        "title": "艾德里克",
        "text": text,
        "image": static_if_exists("ai/images/characters/eldric.png"),
    }


def _percent(current, maximum):
    if maximum <= 0:
        return 0
    return max(0, min(100, round(current * 100 / maximum)))


def _scene_for(session):
    from ai.services.content import ENEMY

    combat = normalize_combat(session.combat)
    if combat["active"]:
        scene = dict(ENEMY)
    else:
        scene = dict(LOCATIONS.get(session.location, LOCATIONS["village"]))
    scene["image_url"] = static_if_exists(scene.get("image"))
    return scene


def build_play_context(session):
    from ai.services.dice import ability_modifier, signed

    inventory = read_inventory(session)
    combat = normalize_combat(session.combat)
    items = []
    for code, meta in ITEMS.items():
        quantity = inventory.get(code, 0)
        if quantity <= 0:
            continue
        items.append(
            {
                "code": code,
                "name": meta["name"],
                "english": meta["english"],
                "description": meta["description"],
                "quantity": quantity,
                "image_url": static_if_exists(meta["image"]),
            }
        )

    job = CLASSES[session.character_class]
    return {
        "game": session,
        "job": job,
        "modifiers": {
            "strength": signed(ability_modifier(session.strength)),
            "dexterity": signed(ability_modifier(session.dexterity)),
            "intelligence": signed(ability_modifier(session.intelligence)),
        },
        "hp_percent": _percent(session.hp, session.max_hp),
        "san_percent": _percent(session.san, session.max_san),
        "scene": _scene_for(session),
        "items": items,
        "actions": available_actions(session, inventory),
        "chronicle": list(session.messages.order_by("id"))[-40:],
        "quests": quests_for(session),
        "rules": RULES,
        "npc": npc_view(session),
        "hint": location_hint(session),
        "in_combat": combat["active"] and not session.is_complete,
        "combat": combat,
        "enemy_percent": _percent(combat["enemy_hp"], combat["enemy_max_hp"]),
        "free_placeholder": (
            "向艾德里克提問，或描述你想做的事"
            if session.location == "shop"
            else "描述你想做的事（最多 500 字）"
        ),
    }


def build_ending_context(session):
    inventory = read_inventory(session)
    items = []
    for code, meta in ITEMS.items():
        quantity = inventory.get(code, 0)
        if quantity:
            items.append(f"{meta['name']} x{quantity}")
    chronicle = list(session.messages.order_by("-id")[:6])
    chronicle.reverse()
    return {
        "game": session,
        "job": CLASSES[session.character_class],
        "items": items or ["沒有留下物品"],
        "dice_count": session.messages.filter(kind=GameMessage.KIND_DICE).count(),
        "chronicle": chronicle,
        "ending_text": ENDING_TEXT,
        "chapter": CHAPTER_TITLE,
    }
