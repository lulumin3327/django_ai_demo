"""D20 判定。骰面只由 Python 的亂數產生。"""

import random

from ai.services.content import OUTCOME_LABELS


def ability_modifier(score):
    """能力調整值 = floor((能力 - 10) / 2)。"""

    return (int(score) - 10) // 2


def clamp_points(value, maximum):
    """把生命或理智限制在 0 到上限之間。"""

    return max(0, min(int(maximum), int(value)))


def judge_roll(natural, total, dc):
    """自然 20 為大成功，自然 1 為大失敗，其餘比較總計與難度。"""

    if natural == 20:
        return "critical_success"
    if natural == 1:
        return "critical_failure"
    if total >= dc:
        return "success"
    return "failure"


class CheckResult:
    def __init__(self, natural, modifier, total, dc, outcome):
        self.natural = natural
        self.modifier = modifier
        self.total = total
        self.dc = dc
        self.outcome = outcome

    @property
    def label(self):
        return OUTCOME_LABELS[self.outcome]

    @property
    def is_success(self):
        return self.outcome in ("success", "critical_success")


def resolve_check(ability_score, dc, rng=None):
    """進行一次能力判定。Total = D20 + 能力調整值。"""

    rng = rng or random
    natural = rng.randint(1, 20)
    modifier = ability_modifier(ability_score)
    total = natural + modifier
    outcome = judge_roll(natural, total, dc)
    return CheckResult(natural, modifier, total, dc, outcome)


def signed(number):
    if number >= 0:
        return f"+{number}"
    return str(number)


def format_check(title, result):
    return (
        f"{title}\n"
        f"骰面：{result.natural}\n"
        f"能力加成：{signed(result.modifier)}\n"
        f"總計：{result.total}\n"
        f"難度：{result.dc}\n"
        f"結果：{result.label}"
    )
