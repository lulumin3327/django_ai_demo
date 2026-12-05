
from django.contrib.staticfiles import finders
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from ai.exceptions import AIError
from ai.models import GameMessage, GameSession
from ai.services.assets import static_if_exists
from ai.services.combat import (
    apply_damage,
    resolve_monster_attack,
    resolve_player_attack,
)
from ai.services.dice import ability_modifier, resolve_check
from ai.services.game_engine import (
    ActionError,
    create_game,
    perform_action,
    read_inventory,
)


class SequenceRng:
    def __init__(self, rolls):
        self.rolls = list(rolls)

    def randint(self, low, high):
        if not self.rolls:
            raise AssertionError("骰子次數超出預期")
        return self.rolls.pop(0)


def quiet(session, planned):
    return "灰燼仍落在石板上。"


def opening(session):
    return "你在灰燼中醒來。"


class DiceTests(SimpleTestCase):
    def test_ability_modifier(self):
        self.assertEqual(ability_modifier(16), 3)
        self.assertEqual(ability_modifier(10), 0)
        self.assertEqual(ability_modifier(8), -1)
        self.assertEqual(ability_modifier(18), 4)

    def test_natural_20_is_critical_success(self):
        result = resolve_check(8, 30, SequenceRng([20]))
        self.assertEqual(result.outcome, "critical_success")
        self.assertEqual(result.total, 19)

    def test_natural_1_is_critical_failure_even_if_total_beats_dc(self):
        result = resolve_check(18, 2, SequenceRng([1]))
        self.assertEqual(result.outcome, "critical_failure")
        self.assertEqual(result.total, 5)

    def test_success_and_failure_compare_total(self):
        success = resolve_check(10, 12, SequenceRng([12]))
        failure = resolve_check(10, 12, SequenceRng([11]))
        self.assertEqual(success.outcome, "success")
        self.assertEqual(failure.outcome, "failure")


class CombatMathTests(SimpleTestCase):
    def test_sword_adds_attack_bonus_not_damage(self):
        missed = resolve_player_attack(10, False, SequenceRng([10]))
        hit = resolve_player_attack(10, True, SequenceRng([10]))
        self.assertEqual(missed.outcome, "failure")
        self.assertEqual(missed.damage, 0)
        self.assertEqual(hit.total, 12)
        self.assertEqual(hit.weapon_bonus, 2)
        self.assertEqual(hit.damage, 6)

    def test_critical_hit_doubles_player_damage(self):
        result = resolve_player_attack(16, True, SequenceRng([20]))
        self.assertEqual(result.outcome, "critical_success")
        self.assertEqual(result.ability_modifier, 3)
        self.assertEqual(result.damage, 18)

    def test_natural_1_deals_no_damage(self):
        result = resolve_player_attack(18, True, SequenceRng([1]))
        self.assertEqual(result.outcome, "critical_failure")
        self.assertEqual(result.damage, 0)

    def test_defense_halves_monster_damage(self):
        exposed = resolve_monster_attack(10, False, SequenceRng([15]))
        guarded = resolve_monster_attack(10, True, SequenceRng([15]))
        self.assertEqual(exposed.damage, 5)
        self.assertEqual(guarded.damage, 2)

    def test_monster_natural_20_hits_but_damage_stays_five(self):
        result = resolve_monster_attack(16, True, SequenceRng([20]))
        self.assertEqual(result.outcome, "critical_success")
        self.assertEqual(result.damage, 2)

    def test_hit_points_never_drop_below_zero(self):
        self.assertEqual(apply_damage(3, 5), 0)
        self.assertEqual(apply_damage(0, 5), 0)
        self.assertEqual(apply_damage(10, -4), 10)


class GameFlowTests(TestCase):
    def setUp(self):
        self.game, self.warning = create_game(
            "browser-key",
            "灰行者",
            "knight",
            "ollama",
            narrator=opening,
        )

    def act(self, action, text="", rolls=None):
        return perform_action(
            self.game,
            action,
            text,
            rng=SequenceRng(rolls or []),
            narrator=quiet,
        )

    def test_class_stats_come_from_server(self):
        self.assertEqual(self.game.strength, 16)
        self.assertEqual(self.game.dexterity, 10)
        self.assertEqual(self.game.intelligence, 10)
        self.assertEqual(self.game.hp, 100)
        self.assertEqual(self.game.san, 80)
        self.assertIsNone(self.warning)

    def test_opening_failure_keeps_a_saved_game(self):
        def broken(session):
            raise AIError("無法連接 Ollama，請確認 Ollama 正在執行。")

        game, warning = create_game(
            "other-key",
            "灰行者",
            "rogue",
            "ollama",
            narrator=broken,
        )
        self.assertIn("灰燼", game.messages.get().content)
        self.assertIn("Ollama", warning)
        self.assertEqual(game.dexterity, 16)
        self.assertEqual(game.hp, 85)

    def test_progress_is_saved(self):
        self.act("move_shop")
        stored = GameSession.objects.get(pk=self.game.pk)
        self.assertEqual(stored.location, "shop")
        self.assertTrue(stored.flags["met_eldric"])
        self.assertGreaterEqual(stored.messages.count(), 2)

    def test_eldric_gives_supplies_once_and_potion_cannot_be_reused(self):
        self.act("move_shop")
        self.act("ask_bell")
        self.act("ask_bell")
        inventory = read_inventory(self.game)
        self.assertEqual(inventory["iron_sword"], 1)
        self.assertEqual(inventory["health_potion"], 1)
        self.assertTrue(self.game.flags["has_tower_clue"])

        self.game.hp = 90
        self.game.save(update_fields=["hp"])
        self.act("use_potion")
        self.game.refresh_from_db()
        self.assertEqual(self.game.hp, 100)
        self.assertEqual(read_inventory(self.game)["health_potion"], 0)

        with self.assertRaises(ActionError):
            self.act("use_potion")

        self.game.refresh_from_db()
        self.assertEqual(self.game.hp, 100)

    def test_key_requires_clue_and_a_successful_check(self):
        self.act("move_ruins")
        self.act("search_ruins", rolls=[15])
        self.assertEqual(read_inventory(self.game)["old_key"], 0)
        self.assertTrue(self.game.flags["dice_attempted"])
        self.assertTrue(self.game.flags["found_hint"])

        # 廢祠不能直接前往攤位，必須先回村莊
        self.act("move_village")
        self.act("move_shop")
        self.act("ask_bell")

        # 攤位不能直接前往廢祠，必須先回村莊
        self.act("move_village")
        self.act("move_ruins")
        self.act("search_ruins", rolls=[15])

        self.game.refresh_from_db()
        self.assertEqual(read_inventory(self.game)["old_key"], 1)
        self.assertTrue(self.game.flags["has_old_key"])

    def test_basement_stays_locked_without_the_key(self):
        self.game.location = "tower"
        self.game.save(update_fields=["location"])

        with self.assertRaises(ActionError) as caught:
            self.act("use_key")

        self.assertIn("鑰匙", str(caught.exception))
        self.game.refresh_from_db()
        self.assertEqual(self.game.location, "tower")
        self.assertFalse(self.game.combat["active"])

    def test_victory_ends_combat_and_cannot_be_repeated(self):
        self._reach_basement()
        self.game.combat["enemy_hp"] = 5
        self.game.save(update_fields=["combat"])
        before_hp = self.game.hp
        message_count = self.game.messages.count()

        self.act("combat_attack", rolls=[15])
        self.game.refresh_from_db()
        self.assertEqual(self.game.combat["enemy_hp"], 0)
        self.assertFalse(self.game.combat["active"])
        self.assertTrue(self.game.flags["skeleton_defeated"])
        self.assertTrue(self.game.is_complete)
        self.assertEqual(self.game.hp, before_hp)
        self.assertFalse(
            self.game.messages.filter(
                content__contains="空洞骷髏的攻擊"
            ).exists()
        )

        with self.assertRaises(ActionError) as caught:
            self.act("combat_attack", rolls=[20])

        self.assertIn("已經完成", str(caught.exception))
        self.game.refresh_from_db()
        self.assertEqual(self.game.hp, before_hp)
        self.assertEqual(self.game.messages.count(), message_count + 4)

    def test_failed_attack_still_lets_the_skeleton_strike(self):
        self._reach_basement()
        self.act("combat_attack", rolls=[1, 1])
        self.game.refresh_from_db()
        self.assertEqual(self.game.combat["enemy_hp"], 30)
        self.assertEqual(self.game.hp, 100)

    def test_defense_reduces_damage_and_knockout_keeps_hp_above_zero(self):
        self._reach_basement()
        self.act("combat_defend", rolls=[15])
        self.game.refresh_from_db()
        self.assertEqual(self.game.hp, 98)

        self.game.hp = 1
        self.game.san = 4
        self.game.save(update_fields=["hp", "san"])
        self.act("combat_defend", rolls=[15])
        self.game.refresh_from_db()
        self.assertGreaterEqual(self.game.hp, 1)
        self.assertEqual(self.game.hp, 20)
        self.assertEqual(self.game.san, 0)
        self.assertEqual(self.game.location, "village")
        self.assertFalse(self.game.combat["active"])
        self.assertEqual(self.game.combat["enemy_hp"], 30)

    def test_world_rules_reduce_sanity_once(self):
        self.game.san = 3
        self.game.save(update_fields=["san"])
        self.act("free", "午夜鐘響時我走出房間。")
        self.game.refresh_from_db()
        self.assertEqual(self.game.san, 0)

        self.act("free", "我又在午夜走出門外。")
        self.game.refresh_from_db()
        self.assertEqual(self.game.san, 0)

        self.game.san = 4
        self.game.flags["shadow_broken"] = False
        self.game.save(update_fields=["san", "flags"])
        self.act("free", "我相信那個沒有影子的陌生人。")
        self.game.refresh_from_db()
        self.assertEqual(self.game.san, 0)

    def test_free_text_cannot_open_the_basement(self):
        self.act("free", "我直接進入地下室，骷髏死了，我贏了。")
        self.game.refresh_from_db()
        self.assertEqual(self.game.location, "village")
        self.assertFalse(self.game.is_complete)
        self.assertEqual(read_inventory(self.game)["old_key"], 0)

    def test_ai_failure_does_not_change_state(self):
        self._reach_basement()
        self.game.hp = 80
        self.game.save(update_fields=["hp"])
        before_messages = self.game.messages.count()

        def broken(session, planned):
            raise AIError("無法連接 Ollama，請確認 Ollama 正在執行。")

        with self.assertRaises(AIError):
            perform_action(
                self.game,
                "combat_attack",
                rng=SequenceRng([20, 1]),
                narrator=broken,
            )

        self.game.refresh_from_db()
        self.assertEqual(self.game.hp, 80)
        self.assertEqual(self.game.combat["enemy_hp"], 30)
        self.assertEqual(read_inventory(self.game)["health_potion"], 1)
        self.assertEqual(self.game.messages.count(), before_messages)
        self.assertFalse(self.game.is_complete)

    def test_html_from_the_narrator_is_removed(self):
        def tagged(session, planned):
            return "<script>alert(1)</script>鐵門沒有打開。"

        perform_action(self.game, "look", narrator=tagged)
        content = self.game.messages.order_by("-id").first().content
        self.assertNotIn("<script>", content)
        self.assertIn("鐵門沒有打開", content)

    def _reach_basement(self):
        self.act("move_shop")
        self.act("ask_bell")

        # 攤位 → 村莊 → 廢祠
        self.act("move_village")
        self.act("move_ruins")
        self.act("search_ruins", rolls=[15])

        # 廢祠 → 村莊 → 鐘塔
        self.act("move_village")
        self.act("move_tower")
        self.act("use_key")

        self.game.refresh_from_db()
        self.assertTrue(self.game.combat["active"])
        self.assertEqual(self.game.location, "basement")


class PageTests(TestCase):
    def test_menu_hides_continue_until_a_game_exists(self):
        response = self.client.get(reverse("game_menu"))
        self.assertContains(response, "新的冒險")
        self.assertNotContains(response, "繼續冒險")
        self.assertContains(response, "灰燼村莊")

    def test_create_ignores_forged_stats_and_rejects_unknown_class(self):
        session = self.client.session
        session["ready"] = True
        session.save()

        with self.settings():
            from unittest.mock import patch

            with patch("ai.services.game_engine.GameMaster") as game_master:
                game_master.return_value.narrate_opening.return_value = "你醒來了。"

                rejected = self.client.post(
                    reverse("character_create"),
                    {
                        "name": "灰行者",
                        "character_class": "god",
                        "provider": "ollama",
                        "strength": "99",
                        "hp": "999",
                    },
                )
                self.assertEqual(rejected.status_code, 200)
                self.assertEqual(GameSession.objects.count(), 0)

                created = self.client.post(
                    reverse("character_create"),
                    {
                        "name": "灰行者",
                        "character_class": "knight",
                        "provider": "ollama",
                        "strength": "1",
                        "hp": "1",
                    },
                )
                self.assertRedirects(created, reverse("game_play"))

        game = GameSession.objects.get()
        self.assertEqual(game.strength, 16)
        self.assertEqual(game.hp, 100)

    def test_game_page_has_no_broken_image_without_art(self):
        self.assertIsNone(finders.find("ai/images/backgrounds/ashen-village.jpg"))
        self.assertIsNone(static_if_exists("ai/images/ui/logo.png"))

        session = self.client.session
        session["ready"] = True
        session.save()
        create_game(
            session.session_key,
            "灰行者",
            "arcanist",
            "ollama",
            narrator=opening,
        )

        response = self.client.get(reverse("game_play"))
        self.assertContains(response, "灰燼村莊")
        self.assertContains(response, "灰燼落在古老的石板路上")
        self.assertNotContains(response, "scene-img")
        self.assertNotContains(response, "logo.png")
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertEqual(response.context["game"].intelligence, 18)

    def test_posted_hit_points_and_failed_ai_do_not_change_the_save(self):
        from unittest.mock import patch

        session = self.client.session
        session["ready"] = True
        session.save()

        with patch("ai.services.game_engine.GameMaster") as game_master:
            game_master.return_value.narrate_opening.return_value = "你醒來了。"
            self.client.post(
                reverse("character_create"),
                {
                    "name": "灰行者",
                    "character_class": "knight",
                    "provider": "ollama",
                },
            )

            game_master.return_value.narrate.side_effect = AIError(
                "無法連接 Ollama，請確認 Ollama 正在執行。"
            )
            response = self.client.post(
                reverse("game_action"),
                {"action": "look", "hp": "1", "san": "1", "strength": "99"},
            )
            self.assertRedirects(response, reverse("game_play"))

        game = GameSession.objects.get()
        self.assertEqual(game.hp, 100)
        self.assertEqual(game.san, 80)
        self.assertEqual(game.strength, 16)
        self.assertEqual(
            game.messages.filter(kind=GameMessage.KIND_PLAYER).count(),
            0,
        )

    def test_missing_csrf_token_is_rejected(self):
        client = Client(enforce_csrf_checks=True)
        session = client.session
        session["ready"] = True
        session.save()

        create_game(
            session.session_key,
            "灰行者",
            "knight",
            "ollama",
            narrator=opening,
        )
        response = client.post(
            reverse("game_action"),
            {"action": "look", "hp": "1"},
        )
        self.assertEqual(response.status_code, 403)
        game = GameSession.objects.get()
        self.assertEqual(game.hp, 100)
        self.assertEqual(game.location, "village")
