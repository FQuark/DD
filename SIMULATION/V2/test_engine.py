"""Deterministic mechanics tests for the bounded Zane2/Charo2 simulation.

These tests pin the declared interpretations. They do not certify optimal play,
all possible timing interactions, or human game balance.
"""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import Config, Game


class MechanicsTests(unittest.TestCase):
    def game(self, **cfg):
        g = Game(9821, config=Config(**cfg), trace=True)
        g.turn = 3
        g.active = 0
        for p in g.players:
            p.hand.clear()
            p.prepared.clear()
            p.main.clear()
            p.stats.clear()
            p.hold.clear()
            p.temp.clear()
            p.battle.clear()
            p.shields.clear()
            p.grit = 0
            p.prev_attacked = None
            p.prev_forced_skip = False
        return g

    def disable_reactions(self, g):
        for p in g.players:
            p.hand.clear()
            p.prepared.clear()
            p.ready[2] = False

    def test_printed_perks_stats_and_basic_attack_math(self):
        g = self.game()
        z, c = g.players
        self.assertEqual((z.hp, c.hp), (44, 40))
        self.assertEqual((z.cap, c.cap), (25, 15))
        self.assertEqual((z.stat('pow'), c.stat('pow')), (5, 5))
        self.assertEqual((z.stat('def'), c.stat('def')), (3, 3))
        self.assertEqual((z.stat('cp'), c.stat('cp')), (4, 6))
        self.assertEqual((g.attack_damage(z,c,'N'),g.attack_damage(z,c,'C')), (2,6))
        self.assertEqual((g.attack_damage(c,z,'N'),g.attack_damage(c,z,'C')), (2,8))
        self.assertAlmostEqual(g.expected(z,c), 3.6)
        self.assertAlmostEqual(g.expected(c,z), 4.4)

    def test_crit_probability_uses_public_composition_not_order(self):
        g = self.game(); z,c = g.players
        p = g.crit_prob(c)
        self.assertAlmostEqual(p, .4)
        c.deck.reverse()
        self.assertEqual(g.crit_prob(c), p)
        c.known_top = 'C'
        self.assertEqual(g.crit_prob(c), 1)
        c.known_top = 'N'
        self.assertEqual(g.crit_prob(c), 0)

    def test_setup_shuffles_do_not_grant_charo_cp(self):
        g = Game(21)
        self.assertEqual(g.players[1].stat('cp'), 6)

    def test_each_effect_shuffle_grants_stackable_cp_and_forgets_known_top(self):
        g = self.game(); c = g.players[1]
        c.known_top = 'C'
        g.shuffle(c)
        self.assertEqual(c.stat('cp'), 7)
        self.assertIsNone(c.known_top)
        g.shuffle(c)
        self.assertEqual(c.stat('cp'), 8)

    def test_calm_critical_branch_keeps_critical_and_buffs_power(self):
        g = self.game(); c = g.players[1]
        g.active = 1
        c.deck = ['N']*18 + ['C']*12
        g.use_skill(c,0)
        self.assertEqual(c.known_top, 'C')
        self.assertEqual(c.deck[-1], 'C')
        self.assertEqual(c.stat('pow'), 6)
        self.assertEqual(c.stat('cp'), 6)

    def test_calm_normal_branch_shuffles_and_grants_cp(self):
        g = self.game(); c = g.players[1]
        g.active = 1
        c.deck = ['C']*12 + ['N']*18
        g.use_skill(c,0)
        self.assertEqual(c.stat('pow'), 5)
        self.assertEqual(c.stat('cp'), 7)
        self.assertIsNone(c.known_top)
        self.assertEqual(Counter(c.deck), Counter({'N':18,'C':12}))

    def test_calm_expectation_independent_branch_calculation(self):
        p = Fraction(12,30)
        self.assertEqual(p + (1-p)*p, Fraction(16,25))
        # The deterministic critical branch and shuffle branch use engine damage.
        g = self.game(); z,c = g.players
        c.temp['pow'] = 1
        hit_if_initial_crit = g.attack_damage(c,z,'C')
        c.temp.clear(); c.temp['cp'] = 1
        after_shuffle = (1-p)*g.attack_damage(c,z,'N') + p*g.attack_damage(c,z,'C')
        self.assertEqual(p*hit_if_initial_crit+(1-p)*after_shuffle,Fraction(162,25))

    def test_charo_ultimate_shuffles_then_places_critical_last(self):
        g = self.game(); z,c = g.players
        g.active = 1; c.energy = 15
        g.use_skill(c,3)
        self.assertEqual(c.energy, 0)
        self.assertEqual(c.deck[-1], 'C')
        self.assertEqual(c.known_top, 'C')
        self.assertEqual(c.stat('cp'), 7)
        self.assertEqual(g.attack_damage(c,z,'C'), 9)

    def test_charo_ultimate_and_focus_give_twelve_before_defense(self):
        g = self.game(); z,c = g.players
        g.active = 1; c.energy = 15; c.hand = ['Focus']
        g.use_skill(c,3); g.use_art(c,'Focus')
        self.assertEqual(g.attack_damage(c,z,'C'), 12)
        self.assertTrue(c.skill_used)
        self.assertTrue(c.art_used)

    def test_rusted_arrow_returns_one_real_spent_critical_and_shuffles(self):
        g = self.game(); c = g.players[1]
        g.active = 1; c.hand = ['Rusted Arrow']
        c.deck.remove('C'); c.spent['C'] = 1
        g.use_art(c,'Rusted Arrow')
        self.assertEqual(c.spent['C'], 0)
        self.assertEqual(c.deck.count('C'), 12)
        self.assertEqual(c.stat('cp'), 7)

    def test_reposition_critical_refunds_quota_but_consumes_card(self):
        g = self.game(); c = g.players[1]
        g.active = 1; c.hand = ['Reposition']; c.deck = ['N','C']
        g.use_art(c,'Reposition')
        self.assertFalse(c.art_used)
        self.assertEqual(c.hand, [])
        self.assertEqual(c.art_spent['Reposition'], 1)
        self.assertEqual(c.known_top, 'C')

    def test_reposition_normal_shuffles_without_refunding_quota(self):
        g = self.game(); c = g.players[1]
        g.active = 1; c.hand = ['Reposition']; c.deck = ['C','N']
        g.use_art(c,'Reposition')
        self.assertTrue(c.art_used)
        self.assertEqual(c.stat('cp'), 7)

    def test_critical_tribute_removes_critical_shuffles_and_grants_cp(self):
        g = self.game(); c = g.players[1]
        g.active = 1; c.hand = ['Tactical Retreat']; c.main = ['Focus']
        g.use_art(c,'Tactical Retreat')
        self.assertEqual(c.deck.count('C'),11)
        self.assertEqual(c.spent['C'],1)
        self.assertEqual(c.stat('cp'),7)
        self.assertEqual(c.shields['generic'],2)
        self.assertEqual(c.hand,['Focus'])

    def test_no_tribute_without_a_critical_in_attack_deck(self):
        g = self.game(); c = g.players[1]
        g.active = 1; c.deck = ['N']*18; c.hand = ['Tactical Retreat']
        self.assertFalse(g.can_art(c,'Tactical Retreat'))

    def test_main_only_rusted_cannot_be_played_from_opponent_turn(self):
        g = self.game(); c = g.players[1]
        c.hand = ['Rusted Arrow']; c.prepared = [('Rusted Arrow',1)]
        self.assertFalse(g.can_art(c,'Rusted Arrow','hand'))
        self.assertFalse(g.can_art(c,'Rusted Arrow','prepared'))

    def test_draw_string_requires_three_energy_and_unused_art_quota(self):
        g = self.game(); c = g.players[1]
        g.active = 1; c.hand = ['Draw the String']; c.energy = 2
        self.assertFalse(g.can_art(c,'Draw the String'))
        c.energy = 3; c.art_used = True
        self.assertFalse(g.can_art(c,'Draw the String'))

    def test_warmup_payback_is_two_power_and_two_defense(self):
        g = self.game(); z,c = g.players
        z.grit = 3
        g.use_skill(z,0)
        self.assertEqual(z.stat('pow'),7)
        self.assertEqual(z.stat('def'),5)
        self.assertAlmostEqual(g.expected(z,c),5.6)

    def test_warmup_before_payback_is_one_power_one_defense(self):
        g = self.game(); z = g.players[0]
        g.use_skill(z,0)
        self.assertEqual(z.stat('pow'),6)
        self.assertEqual(z.stat('def'),4)

    def test_stay_steed_after_a_skipped_turn_holds_both_buffs(self):
        g = self.game(); z = g.players[0]
        z.prev_attacked = False; z.hand = ['Stay Steed']
        g.use_art(z,'Stay Steed')
        self.assertEqual(z.stat('pow'),6)
        self.assertEqual(z.stat('def'),4)
        self.assertEqual(z.hold['pow'],1)
        self.assertEqual(z.hold['def'],1)

    def test_path_shield_cap_is_per_grant_not_total(self):
        g = self.game(); z = g.players[0]
        z.grit = 8; z.shields['generic'] = 2; z.hand = ['Path of the Unrivaled']
        g.use_art(z,'Path of the Unrivaled')
        self.assertEqual(z.shields['generic'],5)

    def test_normal_shield_does_not_reduce_critical_attack(self):
        g = self.game(); z,c = g.players
        z.shields['normal'] = 20
        self.assertEqual(g.attack_damage(c,z,'N'),0)
        self.assertEqual(g.attack_damage(c,z,'C'),8)

    def test_generic_shield_reduces_both_attack_types(self):
        g = self.game(); z,c = g.players
        z.shields['generic'] = 3
        self.assertEqual(g.attack_damage(c,z,'N'),0)
        self.assertEqual(g.attack_damage(c,z,'C'),5)

    def test_damage_energy_caps_at_printed_ultimate_cost(self):
        g = self.game(); z,c = g.players
        z.energy = 24
        g.deal_damage(c,z,4,'attack','N')
        self.assertEqual(z.energy,25)
        self.assertGreaterEqual(z.stats['energy_overflow'],3)

    def test_zero_damage_does_not_restore_energy(self):
        g = self.game(); z,c = g.players
        g.deal_damage(c,z,0,'attack','N')
        self.assertEqual(z.energy,0)

    def test_healing_cannot_exceed_each_printed_max_hp(self):
        g = self.game(); z,c = g.players
        z.hp=43; z.hand=['First Aid Kit'];g.use_art(z,'First Aid Kit')
        self.assertEqual(z.hp,44)
        g.active=1;c.hp=39;c.hand=['First Aid Kit'];g.use_art(c,'First Aid Kit')
        self.assertEqual(c.hp,40)

    def test_hand_limit_discards_new_incoming_card(self):
        g = self.game(); z = g.players[0]
        z.hand=['a','b','c','d','e'];z.main=['Focus']
        g.draw(z)
        self.assertEqual(z.hand,['a','b','c','d','e'])
        self.assertEqual(z.main,[])

    def test_empty_main_does_not_cause_loss(self):
        g=self.game();g.draw(g.players[0],3);g.check_end()
        self.assertIsNone(g.reason)

    def test_time_warp_does_not_target_ultimate(self):
        g=self.game();z=g.players[0]
        z.cooldown=[0,0,0,2];z.ready=[True,True,True,False];z.hand=['Time Warp']
        g.use_art(z,'Time Warp')
        self.assertEqual(z.cooldown[3],2)
        self.assertFalse(z.ready[3])

    def test_time_warp_zero_does_not_ready_immediately(self):
        g=self.game();z=g.players[0]
        z.cooldown=[1,0,0,0];z.ready=[False,True,True,True];z.hand=['Time Warp']
        g.use_art(z,'Time Warp')
        self.assertEqual(z.cooldown[0],0)
        self.assertFalse(z.ready[0])

    def test_cd1_reaches_zero_then_waits_until_next_refresh(self):
        g=self.game();z=g.players[0]
        g.use_skill(z,0)
        self.assertEqual(z.cooldown[0],1)
        g.refresh(z)
        self.assertEqual(z.cooldown[0],0)
        self.assertFalse(z.ready[0])
        g.refresh(z)
        self.assertTrue(z.ready[0])

    def test_cd3_requires_four_owner_refreshes(self):
        g=self.game();z=g.players[0]
        z.energy=25;g.use_skill(z,3)
        for expected in (2,1,0):
            g.refresh(z)
            self.assertEqual(z.cooldown[3],expected)
            self.assertFalse(z.ready[3])
        g.refresh(z)
        self.assertTrue(z.ready[3])

    def test_first_start_does_not_grant_free_grit(self):
        g=Game(7,trace=True)
        g.begin_turn()
        self.assertEqual(g.players[0].grit,0)

    def test_previous_voluntary_skip_grants_grit_at_next_start(self):
        g=self.game();z=g.players[0]
        g.turn=2;z.own_turns=1;z.prev_attacked=False;z.prev_forced_skip=False
        g.begin_turn()
        self.assertEqual(z.grit,1)

    def test_previous_attack_does_not_grant_grit(self):
        g=self.game();z=g.players[0]
        g.turn=2;z.own_turns=1;z.prev_attacked=True
        g.begin_turn()
        self.assertEqual(z.grit,0)

    def test_forced_first_skip_counts_only_when_config_enabled(self):
        for flag in (True,False):
            with self.subTest(flag=flag):
                g=self.game(forced_skip_grit=flag);z=g.players[0]
                g.turn=2;z.own_turns=1;z.prev_attacked=False;z.prev_forced_skip=True
                g.begin_turn()
                self.assertEqual(z.grit,int(flag))

    def test_payback_persists_after_refresh_and_attack_history_changes(self):
        g=self.game();z=g.players[0]
        z.grit=3;z.prev_attacked=True;g.turn=2
        g.begin_turn()
        self.assertTrue(z.payback)
        self.assertEqual(z.grit,3)

    def test_hold_expires_only_at_owners_start_and_global_cp_expires_next_turn(self):
        g=self.game();z,c=g.players
        z.hold['def']=2;c.temp['cp']=4
        g.turn=1;g.begin_turn()  # global2 belongs to Charo
        self.assertEqual(z.stat('def'),5)
        self.assertEqual(c.stat('cp'),6)
        g.begin_turn()  # global3 belongs to Zane
        self.assertEqual(z.stat('def'),3)

    def test_global_turn_resets_both_players_quotas(self):
        g=self.game()
        for p in g.players:p.art_used=True;p.skill_used=True;p.counter_lock=True
        g.turn=1;g.begin_turn()
        for p in g.players:
            self.assertFalse(p.art_used)
            self.assertFalse(p.skill_used)
            self.assertFalse(p.counter_lock)

    def test_reflect_normal_hurts_for_half_minus_def_and_gives_energy(self):
        g=self.game();z,c=g.players
        g.active=1
        g.reflect(z,c,8)
        self.assertEqual(c.hp,39)
        self.assertEqual(c.energy,1)
        self.assertTrue(z.skill_used)
        self.assertTrue(z.counter_lock)

    def test_reflect_normal_is_not_normal_attack_for_typed_shield(self):
        g=self.game();z,c=g.players
        g.active=1;c.shields['normal']=10
        g.reflect(z,c,8)
        self.assertEqual(c.hp,39)
        self.assertEqual(c.shields['normal'],10)

    def test_generic_shield_can_block_reflect(self):
        g=self.game();z,c=g.players
        g.active=1;c.shields['generic']=1
        g.reflect(z,c,8)
        self.assertEqual(c.hp,40)
        self.assertEqual(c.energy,0)

    def test_mystic_reflect_alternative_bypasses_def_without_energy(self):
        g=self.game(reflect_mode='mystic');z,c=g.players
        g.active=1
        g.reflect(z,c,8)
        self.assertEqual(c.hp,36)
        self.assertEqual(c.energy,0)

    def test_direct_reflect_alternative_bypasses_def_with_energy(self):
        g=self.game(reflect_mode='direct');z,c=g.players
        g.active=1
        g.reflect(z,c,8)
        self.assertEqual(c.hp,36)
        self.assertEqual(c.energy,4)

    def test_dead_zane_cannot_reflect(self):
        g=self.game();z,c=g.players
        g.active=1;z.hp=0
        g.reflect(z,c,20)
        self.assertEqual(c.hp,40)
        self.assertFalse(z.skill_used)

    def test_reflect_cannot_follow_art_and_counter_blocks_further_art(self):
        g=self.game();z,c=g.players
        g.active=1;z.art_used=True
        g.reflect(z,c,20)
        self.assertEqual(c.hp,40)
        z.art_used=False;g.reflect(z,c,20)
        z.hand=['Consecutive Punches'];z.grit=3;g.active=0
        self.assertFalse(g.can_art(z,'Consecutive Punches'))

    def test_payback_swift_can_follow_used_art_quota(self):
        g=self.game();z=g.players[0]
        z.grit=3;z.art_used=True;z.hand=['Consecutive Punches']
        self.assertTrue(g.can_art(z,'Consecutive Punches'))

    def test_nonpayback_punch_cannot_follow_used_art_quota(self):
        g=self.game();z=g.players[0]
        z.art_used=True;z.hand=['Consecutive Punches']
        self.assertFalse(g.can_art(z,'Consecutive Punches'))

    def test_breeze_normal_branch_grants_persistent_normal_shield_three(self):
        g=self.game();z,c=g.players
        g.active=1;g.intend_attack=True;c.deck=['C']*12+['N']*18
        g.use_skill(c,2)
        self.assertEqual(c.shields['normal'],3)
        self.assertEqual(c.stat('cp'),7)
        self.assertIsNone(c.known_top)

    def test_fair_grants_shield_only_at_end_if_no_attack_and_can_stack(self):
        g=self.game();z=g.players[0]
        g.use_skill(z,1)
        self.assertEqual(z.shields['normal'],0)
        z.shields['normal']=2
        g.end_turn(z)
        self.assertEqual(z.shields['normal'],4)

    def test_fair_does_not_grant_shield_after_attacking(self):
        g=self.game();z=g.players[0]
        g.use_skill(z,1);z.current_attacks=1;g.end_turn(z)
        self.assertEqual(z.shields['normal'],0)

    def test_draw_string_returns_failed_card_then_spends_only_final_card(self):
        g=self.game();z,c=g.players
        self.disable_reactions(g);g.active=1
        c.hand=['Draw the String'];c.energy=3;c.deck=['C','N','N']
        observed=[]
        def force_critical_top(deck):
            observed.append(Counter(deck));deck.sort(reverse=True)
        c.rng.shuffle=force_critical_top
        g.combat(c,z)
        self.assertEqual(observed,[Counter({'N':2,'C':1})])
        self.assertEqual(c.energy,0)
        self.assertEqual(c.spent,Counter({'C':1}))
        self.assertEqual(Counter(c.deck),Counter({'N':2}))
        self.assertEqual(c.art_spent['Draw the String'],1)
        self.assertEqual(c.stats['attack_cards_checked'],2)
        self.assertEqual(c.stats['attack_cards_spent'],1)
        self.assertEqual(c.stats['rerolls'],1)
        self.assertEqual(c.stats['reroll_success'],1)
        self.assertEqual(z.hp,35)

    def test_draw_string_cannot_repeat_with_another_copy_when_reroll_misses(self):
        g=self.game();z,c=g.players
        self.disable_reactions(g);g.active=1
        c.hand=['Draw the String','Draw the String'];c.energy=15;c.deck=['C','N','N']
        c.rng.shuffle=lambda deck: None
        g.combat(c,z)
        self.assertEqual(c.stats['rerolls'],1)
        self.assertEqual(c.stats['reroll_success'],0)
        self.assertEqual(c.art_spent['Draw the String'],1)
        self.assertEqual(c.hand,['Draw the String'])
        self.assertEqual(c.energy,12)
        self.assertEqual(c.spent,Counter({'N':1}))

    def test_last_attack_finishes_damage_then_fatigue(self):
        g=self.game();z,c=g.players
        self.disable_reactions(g);g.active=1;c.deck=['N']
        g.combat(c,z)
        self.assertEqual(z.hp,42)
        self.assertEqual(c.spent['N'],1)
        self.assertEqual(g.winner,0)
        self.assertEqual(g.reason,'fatigue')

    def test_last_card_lethal_and_fatigue_is_explicit_simultaneous_draw(self):
        g=self.game();z,c=g.players
        self.disable_reactions(g);g.active=1;c.deck=['N'];z.hp=2
        g.combat(c,z)
        self.assertEqual(z.hp,0)
        self.assertIsNone(g.winner)
        self.assertEqual(g.reason,'simultaneous')

    def onslaught_game(self,payback=False,cards=()):
        g=Game(43,first=1,zane_policy='rush',config=Config(max_turns=2),trace=True)
        for p in g.players:
            p.hand.clear();p.prepared.clear();p.main.clear();p.ready[2]=False
        z,c=g.players;z.energy=25;z.grit=3 if payback else 0;z.hand=list(cards)
        z.deck=['N']*30
        def main_only_ultimate(p,attack):
            if p.index==0:
                g.use_skill(p,3)
                if 'Power Surge' in p.hand:g.use_art(p,'Power Surge')
        g.main_actions=main_only_ultimate
        return g

    def test_onslaught_one_readies_for_exactly_two_attacks(self):
        g=self.onslaught_game();r=g.run();z,c=g.players
        self.assertEqual(z.stats['attacks'],2)
        self.assertEqual(z.stats['onslaught_extra_attacks'],1)
        self.assertEqual(z.stats['ult_uses'],1)
        self.assertEqual(c.hp,36)
        self.assertEqual(len(z.deck),28)

    def test_punch_battle_buff_does_not_carry_to_second_onslaught_attack(self):
        g=self.onslaught_game(cards=['Consecutive Punches']);g.run()
        z,c=g.players
        self.assertEqual(z.stats['attacks'],2)
        self.assertEqual(c.hp,35)  # 3 first battle, 2 second battle
        self.assertEqual(z.art_spent['Consecutive Punches'],1)

    def test_power_surge_turn_buff_applies_to_both_onslaught_attacks(self):
        g=self.onslaught_game(cards=['Power Surge']);g.run()
        self.assertEqual(g.players[1].hp,34)  # 3+3, not 3+2

    def test_all_swift_punch_copies_spent_once_after_regular_art(self):
        g=self.onslaught_game(payback=True,cards=['Power Surge']+['Consecutive Punches']*3)
        g.run();z,c=g.players
        self.assertEqual(z.stats['swift_uses'],3)
        self.assertEqual(z.art_spent['Consecutive Punches'],3)
        self.assertEqual(z.art_spent['Power Surge'],1)
        self.assertEqual(c.hp,29)  # (2+ult1+surge1+punch3)+(2+ult1+surge1)

    def test_blink_condition_is_scoped_to_current_battle(self):
        g=self.game();z,c=g.players
        self.disable_reactions(g)
        z.hand=['A Moment of Blink','A Moment of Blink'];z.deck=['N']*4
        c.prepared=[('Emergency Guard',1)]
        g.combat(z,c)
        self.assertEqual(z.art_spent['A Moment of Blink'],1)
        self.assertEqual(c.hp,37)
        z.art_used=False  # Isolate condition scope from ordinary quota prohibition.
        g.combat(z,c)
        self.assertEqual(z.art_spent['A Moment of Blink'],1)
        self.assertEqual(z.hand,['A Moment of Blink'])
        self.assertEqual(c.hp,36)

    def test_prepare_capacity_and_no_same_turn_prepared_activation(self):
        g=self.game();z=g.players[0]
        z.hand=['Emergency Guard']*4;g.prepare(z)
        self.assertEqual(len(z.prepared),3)
        self.assertEqual(len(z.hand),1)
        g.active=1
        self.assertFalse(g.can_art(z,'Emergency Guard','prepared'))
        g.turn+=1
        self.assertTrue(g.can_art(z,'Emergency Guard','prepared'))

    def test_time_warp_immediate_ready_is_only_optional_config(self):
        g=self.game(timewarp_ready=True);z=g.players[0]
        z.cooldown=[1,0,0,0];z.ready=[False,True,True,True];z.hand=['Time Warp']
        g.use_art(z,'Time Warp')
        self.assertTrue(z.ready[0])


class PublicGameTests(unittest.TestCase):
    def test_same_seed_reproduces_results_and_trace(self):
        a=Game(420,trace=True);b=Game(420,trace=True)
        self.assertEqual(a.run(),b.run())
        self.assertEqual(a.trace,b.trace)

    def test_result_contract_and_terminal_state_caps(self):
        for seed in range(6):
            for first in (0,1):
                with self.subTest(seed=seed,first=first):
                    g=Game(seed,first=first);r=g.run()
                    for key in ('seed','first','winner','reason','turns','players'):
                        self.assertIn(key,r)
                    self.assertIn(r['winner'],(0,1,None))
                    self.assertEqual(len(r['players']),2)
                    self.assertGreater(r['turns'],0)
                    for i,p in enumerate(r['players']):
                        self.assertLessEqual(p['hp'],44 if i==0 else 40)
                        self.assertGreaterEqual(p['energy'],0)
                        self.assertLessEqual(p['energy'],25 if i==0 else 15)
                        self.assertGreaterEqual(p['attack_remaining'],0)
                        self.assertLessEqual(p['hand'],5)
                        self.assertLessEqual(p['prepared'],3)

    def test_seed_sweep_conserves_attack_cards_and_hand_act_limits(self):
        for seed in range(8):
            for policy in ('rush','charge','adaptive','alternate'):
                with self.subTest(seed=seed,policy=policy):
                    g=Game(seed,zane_policy=policy);g.run()
                    for p in g.players:
                        self.assertEqual(Counter(p.deck)+p.spent,Counter({'N':18,'C':12}))
                        self.assertTrue(all(v>=0 for v in p.spent.values()))
                        self.assertLessEqual(len(p.hand),5)
                        self.assertLessEqual(len(p.prepared),3)

    def test_main_cards_conserved_across_all_policies(self):
        for seed in range(8):
            for policy in ('rush','charge','adaptive','alternate'):
                g=Game(seed,zane_policy=policy);g.run()
                for p in g.players:
                    count=len(p.main)+len(p.hand)+len(p.prepared)+sum(p.art_spent.values())
                    self.assertEqual(count,30)


if __name__=='__main__':
    unittest.main()
