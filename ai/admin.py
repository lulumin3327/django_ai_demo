from django.contrib import admin

from ai.models import GameMessage, GameSession, InventoryEntry


class InventoryEntryInline(admin.TabularInline):
    model = InventoryEntry
    extra = 0


class GameMessageInline(admin.TabularInline):
    model = GameMessage
    extra = 0
    fields = ("kind", "content", "created_at")
    readonly_fields = ("created_at",)


@admin.register(GameSession)
class GameSessionAdmin(admin.ModelAdmin):
    list_display = (
        "character_name",
        "character_class",
        "location",
        "stage",
        "hp",
        "san",
        "is_complete",
        "updated_at",
    )
    list_filter = ("character_class", "is_complete", "location")
    inlines = [InventoryEntryInline, GameMessageInline]


@admin.register(InventoryEntry)
class InventoryEntryAdmin(admin.ModelAdmin):
    list_display = ("session", "item_code", "quantity")


@admin.register(GameMessage)
class GameMessageAdmin(admin.ModelAdmin):
    list_display = ("session", "kind", "created_at")
    list_filter = ("kind",)
