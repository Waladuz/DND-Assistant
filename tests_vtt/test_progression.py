import unittest

from vtt.progression import LevelState, plan_level_up, proficiency_bonus
from vtt.rulebooks import LEGACY, RULEBOOKS, SRD_2014, SRD_2024


class ProgressionTests(unittest.TestCase):
    def test_fixed_hp_and_proficiency_threshold(self):
        state = LevelState(4, "Kämpfer", 14, 34, "champion")
        change = plan_level_up(state, RULEBOOKS[SRD_2024], None, None)
        self.assertEqual((change.level, change.base_hp, change.constitution_modifier, change.hp_max), (5, 6, 2, 42))
        self.assertEqual((proficiency_bonus(state.level), proficiency_bonus(change.level)), (2, 3))

    def test_hp_floor_and_invalid_rolls(self):
        state = LevelState(1, "Wizard (Bladesinger)", 1, 5, None)
        self.assertEqual(plan_level_up(state, RULEBOOKS[LEGACY], 1, None).hp_gain, 1)
        for value in (0, 7, True, 2.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                plan_level_up(state, RULEBOOKS[LEGACY], value, None)

    def test_subclass_unlock_by_rule_version(self):
        state = LevelState(1, "Magier", 12, 7, None)
        self.assertEqual(plan_level_up(state, RULEBOOKS[SRD_2014], None, "evocation").subclass_code, "evocation")
        with self.assertRaises(ValueError):
            plan_level_up(state, RULEBOOKS[SRD_2014], None, None)
        self.assertIsNone(plan_level_up(state, RULEBOOKS[SRD_2024], None, None).subclass_code)
        with self.assertRaises(ValueError):
            plan_level_up(state, RULEBOOKS[SRD_2024], None, "evocation")

    def test_paladin_slots_and_long_rest_by_rule_version(self):
        self.assertEqual(RULEBOOKS[SRD_2014].spell_slots("Paladin", 1), [0] * 9)
        self.assertEqual(RULEBOOKS[SRD_2024].spell_slots("Paladin", 1), [2] + [0] * 8)
        self.assertEqual(RULEBOOKS[SRD_2014].recovered_hit_dice(5, 4), 2)
        self.assertEqual(RULEBOOKS[SRD_2024].recovered_hit_dice(5, 4), 4)

    def test_missing_ability_and_maximum_level_are_rejected(self):
        for state in (LevelState(2, "Fighter", None, 18, None), LevelState(20, "Fighter", 14, 160, "champion")):
            with self.subTest(state=state), self.assertRaises(ValueError):
                plan_level_up(state, RULEBOOKS[SRD_2024], None, None)

    def test_ruleset_switch_preserves_existing_specializations(self):
        cleric = LevelState(1, "Kleriker", 12, 9, "life")
        self.assertEqual(plan_level_up(cleric, RULEBOOKS[SRD_2024], None, None).subclass_code, "life")
        bladesinger = LevelState(6, "Wizard (Bladesinger)", 12, 30, None)
        self.assertEqual(RULEBOOKS[SRD_2024].spell_slots(bladesinger.class_name, 6)[:3], [4, 3, 3])
        self.assertIsNone(plan_level_up(bladesinger, RULEBOOKS[SRD_2024], None, None).subclass_code)
