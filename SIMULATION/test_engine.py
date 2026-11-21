"""Deterministic invariants for the bounded simulation, independent of win rates.

The tests intentionally use tiny hand-built states to make the printed rules
observable. Ambiguous rulings are named as assumptions rather than certified.
"""
from collections import Counter
import unittest

from engine import Config, Game


class RuleTests(unittest.TestCase):
    def game(self, a='Zane', b='Charo', **config):
        g = Game(a, b, 101, config=Config(**config), trace=True)
        g.turn = 3
        for p in g.players:
            p.hand.clear()
            p.prepared.clear()
            p.main.clear()
            p.stats.clear()
        return g

    def disable_defense(self, g):
        for p in g.players:
            p.ready[2] = False
            p.prepared.clear()
            p.hand.clear()

    def test_printed_perks_and_initial_damage(self):
        expected = {'Zane': (6, 4, 7, 4.9), 'Charo': (5, 2, 8, 3.8), 'Sui': (5, 2, 6, 3.2)}
        for char, (power, normal, critical, mean) in expected.items():
            with self.subTest(char=char):
                g = self.game(char, 'Zane')
                a, d = g.players
                self.assertEqual(a.stat('pow'), power)
                self.assertEqual(d.stat('def'), 3)
                self.assertEqual(g.attack_damage(a, d, 'N'), normal)
                self.assertEqual(g.attack_damage(a, d, 'C'), critical)
                self.assertAlmostEqual(g.expected(a, d), mean)

    def test_hc2_probability_is_without_replacement(self):
        g = self.game('Charo', 'Zane')
        p = g.players[0]
        p.temp['hc'] = 1
        self.assertAlmostEqual(g.crit_prob(p), 1-(28*27)/(40*39))
        self.assertAlmostEqual(g.expected(p, g.players[1]), 5.092307692307692)

    def test_known_top_changes_probability_not_hidden_shuffle(self):
        g = self.game('Charo', 'Zane')
        p = g.players[0]
        before = g.crit_prob(p)
        p.deck.reverse()
        self.assertAlmostEqual(g.crit_prob(p), before)
        p.known_top = 'C'
        self.assertEqual(g.crit_prob(p), 1)
        p.known_top = 'N'
        self.assertEqual(g.crit_prob(p), 0)
        p.temp['hc'] = 1
        self.assertAlmostEqual(g.crit_prob(p), 12/39)

    def test_bonus_cannot_create_damage_through_def(self):
        g = self.game()
        a, d = g.players
        d.temp['def'] = 30
        a.temp['dmg'] = 100
        a.temp['fair'] = 1
        self.assertEqual(g.attack_damage(a, d, 'N'), 0)
        self.assertEqual(g.attack_damage(a, d, 'C'), 0)

    def test_zane_fair_and_square_normal_and_crit(self):
        g = self.game()
        a, d = g.players
        g.use_skill(a, 1)
        self.assertEqual(g.attack_damage(a, d, 'N'), 6)
        self.assertEqual(g.attack_damage(a, d, 'C'), 8)
        self.assertAlmostEqual(g.expected(a, d), 6.6)

    def test_damage_energy_adds_eg_once_and_caps_at_ult(self):
        g = self.game('Zane', 'Sui')
        a, d = g.players
        g.damage(a, d, 3, 'attack', True)
        self.assertEqual(d.energy, 5)
        d.energy = 19
        g.damage(a, d, 3, 'attack', True)
        self.assertEqual(d.energy, 20)
        self.assertEqual(d.stats['energy_overflow'], 4)

    def test_zero_damage_gives_no_energy_even_with_eg(self):
        g = self.game('Zane', 'Sui')
        g.damage(g.players[0], g.players[1], 0, 'attack', True)
        self.assertEqual(g.players[1].energy, 0)

    def test_mystic_bypasses_def_and_does_not_feed_victim(self):
        g = self.game('Sui', 'Zane')
        a, d = g.players
        d.temp['def'] = 100
        g.use_skill(a, 0)
        self.assertEqual(d.hp, 38)
        self.assertEqual(d.energy, 0)
        self.assertEqual(a.energy, 1)

    def test_sui_art_damage_is_not_duelist_damage(self):
        g = self.game('Sui', 'Zane')
        a, d = g.players
        g.resolve_art(a, 'Whispering Briars')
        self.assertEqual(d.hp, 39)
        self.assertEqual(a.energy, 1)  # printed restore only; no passive
        self.assertEqual(a.stats['passive_energy'], 0)

    def test_bloom_two_damage_events_give_two_passive_energy(self):
        g = self.game('Sui', 'Zane')
        self.disable_defense(g)
        a, d = g.players
        a.temp['bloom'] = 1
        a.deck = ['N', 'N']
        g.combat(a, d)
        self.assertEqual(d.hp, 37)  # Mystic1 + Normal2
        self.assertEqual(a.energy, 2)
        self.assertEqual(a.stats['passive_energy'], 2)
        self.assertEqual(d.energy, 2)  # Mystic does not feed victim

    def test_generic_shield_can_be_consumed_by_bloom_before_attack(self):
        g = self.game('Sui', 'Zane')
        self.disable_defense(g)
        a, d = g.players
        a.temp['bloom'] = 1
        d.temp['shield'] = 1
        a.deck = ['N', 'N']
        g.combat(a, d)
        self.assertEqual(d.hp, 38)
        self.assertEqual(a.stats['passive_energy'], 1)

    def test_grass_restores_ceiling_after_damage_without_eg_bonus(self):
        g = self.game('Zane', 'Sui')
        a, d = g.players
        d.prepared = [('Grass That Endures', 1)]
        g.damage(a, d, 3, 'attack', True)
        self.assertEqual(d.energy, 7)  # 3+EG2 then ceil(3/2)=2
        self.assertTrue(d.art_used)

    def test_grass_does_not_save_lethal_damage(self):
        g = self.game('Zane', 'Sui')
        a, d = g.players
        d.hp = 2
        d.prepared = [('Grass That Endures', 1)]
        g.damage(a, d, 3, 'attack', True)
        self.assertFalse(d.art_used)
        self.assertEqual(len(d.prepared), 1)

    def test_draw_limit_discards_incoming_not_existing_card(self):
        g = self.game()
        p = g.players[0]
        p.hand = ['a', 'b', 'c', 'd', 'e']
        p.main = ['incoming']
        g.draw(p)
        self.assertEqual(p.hand, ['a', 'b', 'c', 'd', 'e'])
        self.assertEqual(p.main, [])
        self.assertEqual(p.stats['hand_overflow'], 1)
        self.assertIsNone(g.reason)

    def test_empty_main_deck_does_not_lose(self):
        g = self.game()
        g.draw(g.players[0], 2)
        self.assertEqual(g.players[0].stats['failed_draws'], 2)
        self.assertFalse(g.check_end('effect'))

    def test_healing_cannot_exceed_printed_hp(self):
        g = self.game()
        p = g.players[0]
        p.hp = 39
        g.resolve_art(p, 'First Aid Kit')
        self.assertEqual(p.hp, 40)
        self.assertEqual(p.stats['healed'], 1)

    def test_critical_tribute_removes_and_spends_real_card(self):
        g = self.game()
        p = g.players[0]
        p.hand = ['Bring It All']
        g.use_art(p, 'Bring It All')
        self.assertEqual(len(p.deck), 39)
        self.assertEqual(p.deck.count('C'), 11)
        self.assertEqual(p.spent['C'], 1)
        self.assertEqual(p.temp['def'], 3)

    def test_no_tribute_without_critical(self):
        g = self.game()
        p = g.players[0]
        p.hand = ['Bring It All']
        p.deck = ['N']*4
        self.assertFalse(g.can_art(p, 'Bring It All', 'hand'))

    def test_negation_preserves_paid_cost_and_uses_both_art_quotas(self):
        g = self.game()
        a, d = g.players
        a.hand = ['Bring It All']
        d.prepared = [('Absolute Negation', 1)]
        d.hand = ['First Aid Kit']
        g.use_art(a, 'Bring It All', worth=3)
        self.assertEqual(a.temp['def'], 0)
        self.assertEqual(a.deck.count('C'), 11)
        self.assertTrue(a.art_used)
        self.assertTrue(d.art_used)
        self.assertEqual(d.hand, [])
        self.assertEqual(d.stats['negations'], 1)
        self.assertEqual(g.max_chain, 2)

    def test_instants_own_hand_only_and_prepared_age(self):
        g = self.game()
        a, d = g.players
        a.hand = ['Emergency Guard']
        d.hand = ['Emergency Guard']
        d.prepared = [('Absolute Negation', g.turn), ('Emergency Guard', g.turn-1)]
        self.assertIn(('hand', 'Emergency Guard'), g.available_instants(a))
        self.assertNotIn(('hand', 'Emergency Guard'), g.available_instants(d))
        self.assertNotIn(('prepared', 'Absolute Negation'), g.available_instants(d))
        self.assertIn(('prepared', 'Emergency Guard'), g.available_instants(d))

    def test_counter_locks_art_and_consumes_skill_quota(self):
        g = self.game('Charo', 'Zane')
        a, d = g.players
        g.use_skill(d, 2)
        self.assertTrue(d.skill_used)
        self.assertTrue(d.counter_lock)
        d.prepared = [('Emergency Guard', 1)]
        self.assertEqual(g.available_instants(d), [])
        self.assertFalse(g.skill_legal(d, 0))

    def test_defense_cannot_counter_after_art(self):
        g = self.game('Charo', 'Zane')
        a, d = g.players
        d.art_used = True
        g.defense(a, d)
        self.assertFalse(d.skill_used)

    def test_prepare_capacity_no_silent_eviction(self):
        g = self.game()
        p = g.players[0]
        p.prepared = [('Absolute Negation', 0)]*3
        p.hand = ['Emergency Guard', 'Bring It All']
        g.prepare(p)
        self.assertEqual(len(p.prepared), 3)
        self.assertEqual(len(p.hand), 2)

    def test_charo_hc2_selects_one_and_spends_both(self):
        g = self.game('Charo', 'Zane')
        self.disable_defense(g)
        a, d = g.players
        a.temp['hc'] = 1
        a.deck = ['N', 'N', 'C']
        a.main = ['Power Surge']
        g.combat(a, d)
        self.assertEqual(d.hp, 32)
        self.assertEqual(a.spent['N'], 1)
        self.assertEqual(a.spent['C'], 1)
        self.assertEqual(len(a.deck), 1)
        self.assertEqual(a.hand, ['Power Surge'])

    def test_charo_critical_draws_even_when_damage_zero(self):
        g = self.game('Charo', 'Zane')
        self.disable_defense(g)
        a, d = g.players
        a.deck = ['N', 'C']
        a.main = ['Power Surge']
        d.temp['def'] = 100
        g.combat(a, d)
        self.assertEqual(d.hp, 40)
        self.assertEqual(a.hand, ['Power Surge'])
        self.assertEqual(a.stats['passive_draws'], 1)

    def test_retrieving_returns_only_available_spent_crit(self):
        g = self.game('Charo', 'Zane')
        p = g.players[0]
        p.spent['C'] = 2
        before = len(p.deck)
        g.use_skill(p, 1)
        self.assertEqual(len(p.deck), before+1)
        self.assertEqual(p.spent['C'], 1)
        self.assertEqual(p.temp['pow'], 1)

    def test_time_warp_never_targets_ultimate_or_readies_immediately(self):
        g = self.game()
        p = g.players[0]
        p.cooldown = [1, 0, 0, 2]
        p.ready = [False, True, True, False]
        g.resolve_art(p, 'Time Warp')
        self.assertEqual(p.cooldown, [0, 0, 0, 2])
        self.assertFalse(p.ready[0])

    def test_zane_ultimate_repeated_effects_stack_literal_baseline(self):
        g = self.game()
        p = g.players[0]
        for _ in range(2):
            p.energy = 20
            p.skill_used = False
            p.ready[3] = True
            g.use_skill(p, 3)
        self.assertEqual(p.permanent['pow'], 2)
        self.assertEqual(p.permanent['def'], 2)
        self.assertEqual(p.energy, 0)

    def test_effect_depletion_finishes_effect_then_fatigue(self):
        g = self.game('Sui', 'Zane')
        p = g.players[0]
        p.deck = ['C']
        p.main = ['Power Surge']
        p.hand = ['Verdant Bloom']
        g.use_art(p, 'Verdant Bloom')
        self.assertEqual(p.hand, ['Power Surge'])
        self.assertEqual(p.temp['bloom'], 1)
        self.assertEqual(g.winner, 1)
        self.assertEqual(g.reason, 'fatigue')

    def test_last_attack_finishes_damage_before_fatigue(self):
        g = self.game('Charo', 'Zane')
        self.disable_defense(g)
        a, d = g.players
        a.deck = ['C']
        a.main = ['Power Surge']
        g.combat(a, d)
        self.assertEqual(d.hp, 32)
        self.assertEqual(a.hand, ['Power Surge'])
        self.assertEqual(a.spent['C'], 1)
        self.assertEqual(g.winner, 1)
        self.assertEqual(g.reason, 'fatigue')

    def test_last_attack_grass_response_still_finishes_battle(self):
        g = self.game('Charo', 'Sui')
        self.disable_defense(g)
        a, d = g.players
        a.deck = ['C']
        a.main = ['Power Surge']
        d.prepared = [('Grass That Endures', 1)]
        g.combat(a, d)
        self.assertTrue(d.art_used)
        self.assertEqual(a.spent['C'], 1)
        self.assertEqual(a.hand, ['Power Surge'])
        self.assertFalse(g.in_combat_check)
        self.assertEqual(g.winner, 1)
        self.assertEqual(g.reason, 'fatigue')

    def test_counter_vs_mystic_is_explicit_optional_ruling(self):
        g = self.game('Sui', 'Zane', counter_vs_mystic=True)
        a, d = g.players
        g.use_skill(a, 0)
        self.assertEqual(d.hp, 39)
        self.assertTrue(d.counter_lock)
        self.assertEqual(a.energy, 1)

    def test_timewarp_immediate_ready_is_explicit_optional_ruling(self):
        g = self.game(timewarp_ready=True)
        p = g.players[0]
        p.cooldown = [1, 0, 0, 2]
        p.ready = [False, True, True, False]
        g.resolve_art(p, 'Time Warp')
        self.assertTrue(p.ready[0])
        self.assertEqual(p.cooldown[3], 2)

    def test_simultaneous_lethal_and_fatigue_baseline_is_draw_assumption(self):
        g = self.game('Zane', 'Charo')
        self.disable_defense(g)
        a, d = g.players
        a.deck = ['C']
        d.hp = 1
        g.combat(a, d)
        self.assertEqual(g.reason, 'simultaneous')
        self.assertIsNone(g.winner)


class RefreshAndLoopTests(unittest.TestCase):
    def probe(self, **config):
        class ProbeGame(Game):
            def main_actions(self, p, can_attack):
                self.snapshots.append((self.turn, self.active, tuple(p.cooldown), tuple(p.ready), p.hold.copy(), p.skill_used, p.art_used))
                self.other_holds.append((self.turn, self.active, self.other(p).hold.copy()))
            def combat(self, a, d):
                pass
        g = ProbeGame('Zane', 'Sui', 30, config=Config(max_turns=7, **config), trace=True)
        g.snapshots = []
        g.other_holds = []
        return g

    def test_cd1_zero_then_wait_one_refresh(self):
        g = self.probe(mode='skills')
        p = g.players[0]
        p.cooldown[1] = 1
        p.ready[1] = False
        g.run()
        own = [s for s in g.snapshots if s[1] == 0]
        self.assertEqual(own[0][2][1], 0)
        self.assertFalse(own[0][3][1])
        self.assertTrue(own[1][3][1])

    def test_cd2_requires_three_owner_refreshes(self):
        g = self.probe(mode='skills')
        p = g.players[0]
        p.cooldown[0] = 2
        p.ready[0] = False
        g.run()
        own = [s for s in g.snapshots if s[1] == 0]
        self.assertEqual([s[2][0] for s in own[:3]], [1, 0, 0])
        self.assertEqual([s[3][0] for s in own[:3]], [False, False, True])

    def test_hold_expires_at_owner_start_not_opponent_start(self):
        g = self.probe(mode='skills')
        p = g.players[1]
        p.hold['def'] = 1
        g.run()
        # First active owner is Zane, so Sui's hold survives until Sui starts.
        self.assertEqual(g.other_holds[0][2]['def'], 1)
        self.assertEqual(g.snapshots[1][4]['def'], 0)

    def test_turn_quotas_reset_for_both_players(self):
        g = self.probe(mode='skills')
        for p in g.players:
            p.skill_used = True
            p.art_used = True
            p.counter_lock = True
        g.run()
        for snapshot in g.snapshots:
            self.assertFalse(snapshot[5])
            self.assertFalse(snapshot[6])

    def test_first_second_draw_asymmetry(self):
        g = self.probe()
        for p in g.players:
            p.main = ['Power Surge']*20
            p.hand.clear()
            p.stats.clear()
        g.run()
        self.assertEqual(g.players[0].stats['cards_drawn'], 4)
        self.assertEqual(g.players[1].stats['cards_drawn'], 2)

    def test_seed_reproduces_results_and_trace(self):
        a = Game('Zane', 'Charo', 504, trace=True)
        b = Game('Zane', 'Charo', 504, trace=True)
        self.assertEqual(a.run(), b.run())
        self.assertEqual(a.trace, b.trace)

    def test_small_seed_sweep_conserves_attack_cards_and_limits(self):
        for pair in [('Zane', 'Charo'), ('Zane', 'Sui'), ('Charo', 'Sui')]:
            for seed in range(12):
                with self.subTest(pair=pair, seed=seed):
                    g = Game(*pair, seed=seed, first=seed%2, trace=True)
                    result = g.run()
                    self.assertNotEqual(result['reason'], 'turn_limit')
                    for p in g.players:
                        self.assertEqual(p.deck.count('C')+p.spent['C'], 12)
                        self.assertEqual(p.deck.count('N')+p.spent['N'], 28)
                        self.assertLessEqual(p.energy, p.cap)
                        self.assertGreaterEqual(p.energy, 0)
                        self.assertLessEqual(len(p.hand), 5)
                        self.assertLessEqual(len(p.prepared), 3)
                    uses = Counter((e['turn'], e['player'], e['event']) for e in g.trace if e['event'] in ('art', 'skill'))
                    self.assertTrue(all(n <= 1 for n in uses.values()))


if __name__ == '__main__':
    unittest.main()
