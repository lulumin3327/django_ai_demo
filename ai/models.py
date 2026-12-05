from django.db import models


class GameSession(models.Model):
    """一位玩家的第一章冒險進度。數值只由後端寫入。"""

    session_key = models.CharField("瀏覽器識別", max_length=40, db_index=True)
    provider = models.CharField("AI Provider", max_length=20)
    character_name = models.CharField("角色名稱", max_length=20)
    character_class = models.CharField("職業", max_length=20)
    strength = models.PositiveSmallIntegerField("力量")
    dexterity = models.PositiveSmallIntegerField("敏捷")
    intelligence = models.PositiveSmallIntegerField("智力")
    max_hp = models.PositiveSmallIntegerField("生命上限")
    hp = models.PositiveSmallIntegerField("生命值")
    max_san = models.PositiveSmallIntegerField("理智上限")
    san = models.PositiveSmallIntegerField("理智值")
    location = models.CharField("地點", max_length=40)
    stage = models.CharField("劇情階段", max_length=40)
    flags = models.JSONField("劇情旗標", default=dict)
    combat = models.JSONField("戰鬥狀態", default=dict)
    is_complete = models.BooleanField("已完成第一章", default=False)
    created_at = models.DateTimeField("建立時間", auto_now_add=True)
    updated_at = models.DateTimeField("更新時間", auto_now=True)

    class Meta:
        verbose_name = "遊戲進度"
        verbose_name_plural = "遊戲進度"
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.character_name}（{self.stage}）"


class InventoryEntry(models.Model):
    """背包中的一種物品與數量。"""

    session = models.ForeignKey(
        GameSession,
        verbose_name="遊戲進度",
        related_name="items",
        on_delete=models.CASCADE,
    )
    item_code = models.CharField("物品代碼", max_length=40)
    quantity = models.PositiveSmallIntegerField("數量", default=0)

    class Meta:
        verbose_name = "背包物品"
        verbose_name_plural = "背包物品"
        constraints = [
            models.UniqueConstraint(
                fields=["session", "item_code"],
                name="unique_session_item",
            )
        ]

    def __str__(self):
        return f"{self.item_code} x{self.quantity}"


class GameMessage(models.Model):
    """遊戲紀錄。包含玩家行動、系統結算、骰子與說書人敘事。"""

    KIND_PLAYER = "player"
    KIND_GM = "gm"
    KIND_DICE = "dice"
    KIND_SYSTEM = "system"

    KIND_CHOICES = [
        (KIND_PLAYER, "玩家"),
        (KIND_GM, "說書人"),
        (KIND_DICE, "骰子"),
        (KIND_SYSTEM, "系統"),
    ]

    session = models.ForeignKey(
        GameSession,
        verbose_name="遊戲進度",
        related_name="messages",
        on_delete=models.CASCADE,
    )
    kind = models.CharField("類型", max_length=20, choices=KIND_CHOICES)
    content = models.TextField("內容")
    created_at = models.DateTimeField("時間", auto_now_add=True)

    class Meta:
        verbose_name = "遊戲紀錄"
        verbose_name_plural = "遊戲紀錄"
        ordering = ["id"]

    def __str__(self):
        return f"{self.kind}: {self.content[:24]}"
