"""回合制戰鬥的命中與傷害。這裡不呼叫 AI。"""

import random

from ai.services.content import (
    DEFEND_DC_BONUS,
    ENEMY_ATTACK_BONUS,
    ENEMY_DAMAGE,
    ENEMY_DEFENSE_DC,
    OUTCOME_LABELS,
    PLAYER_BASE_DAMAGE,
    SWORD_ATTACK_BONUS,
)
from ai.services.dice import ability_modifier, judge_roll, signed


def apply_damage(hp, damage):
    """傷害不會把生命值扣到 0 以下，負的傷害也不會補血。"""

    return max(0, int(hp) - max(0, int(damage)))


class AttackRoll:
    def __init__(self, natural, ability_modifier, weapon_bonus, total, dc, outcome, damage):
        self.natural = natural
        self.ability_modifier = ability_modifier
        self.modifier = ability_modifier
        self.weapon_bonus = weapon_bonus
        self.total = total
        self.dc = dc
        self.outcome = outcome
        self.damage = damage

    @property
    def label(self):
        return OUTCOME_LABELS[self.outcome]

    @property
    def is_hit(self):
        return self.outcome in ("success", "critical_success")


class MonsterRoll:
    def __init__(self, natural, attack_bonus, total, dc, outcome, damage):
        self.natural = natural
        self.attack_bonus = attack_bonus
        self.modifier = attack_bonus
        self.total = total
        self.dc = dc
        self.outcome = outcome
        self.damage = damage

    @property
    def label(self):
        return OUTCOME_LABELS[self.outcome]


def resolve_player_attack(strength, has_sword, rng=None, dc=ENEMY_DEFENSE_DC):
    """玩家攻擊。總計 = D20 + 力量調整值 + 武器加成。"""

    rng = rng or random
    natural = rng.randint(1, 20)
    ability_mod = ability_modifier(strength)
    weapon_bonus = SWORD_ATTACK_BONUS if has_sword else 0
    total = natural + ability_mod + weapon_bonus
    outcome = judge_roll(natural, total, dc)
    damage = 0
    if outcome in ("success", "critical_success"):
        damage = max(1, PLAYER_BASE_DAMAGE + ability_mod)
        if outcome == "critical_success":
            damage *= 2
    return AttackRoll(natural, ability_mod, weapon_bonus, total, dc, outcome, damage)


def player_defense_dc(dexterity, defending):
    dc = 10 + ability_modifier(dexterity)
    if defending:
        dc += DEFEND_DC_BONUS
    return dc


def resolve_monster_attack(dexterity, defending, rng=None):
    """骷髏攻擊。傷害固定，大成功只保證命中；防禦時傷害減半。"""

    rng = rng or random
    natural = rng.randint(1, 20)
    total = natural + ENEMY_ATTACK_BONUS
    dc = player_defense_dc(dexterity, defending)
    outcome = judge_roll(natural, total, dc)
    damage = 0
    if outcome in ("success", "critical_success"):
        damage = ENEMY_DAMAGE
        if defending:
            damage = max(1, damage // 2)
    return MonsterRoll(natural, ENEMY_ATTACK_BONUS, total, dc, outcome, damage)


def format_player_attack(result):
    return (
        "攻擊判定\n"
        f"骰面：{result.natural}\n"
        f"能力加成：{signed(result.ability_modifier)}\n"
        f"武器加成：{signed(result.weapon_bonus)}\n"
        f"總計：{result.total}\n"
        f"難度：{result.dc}\n"
        f"結果：{result.label}\n"
        f"傷害：{result.damage}"
    )


def format_monster_attack(result):
    return (
        "空洞骷髏的攻擊\n"
        f"骰面：{result.natural}\n"
        f"攻擊加成：{signed(result.attack_bonus)}\n"
        f"總計：{result.total}\n"
        f"你的防禦難度：{result.dc}\n"
        f"結果：{result.label}\n"
        f"傷害：{result.damage}"
    )
