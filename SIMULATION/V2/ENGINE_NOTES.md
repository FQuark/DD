# Engine implementation notes — Zane2 vs Charo2

This engine is a manual transcription of the source snapshots, with bounded
heuristic policies. It does not interpret Thai card text automatically and does
not implement a general game solver or every possible Chain priority choice.

## Policy definitions

All Zane policies attack after Payback. All skip the first player's compulsory
first Duel. Before Payback:

- `rush`: always attack when legally available.
- `charge`: skip every available attack until Grit reaches3.
- `alternate`: attack if the previous own turn was skipped; otherwise skip.
- `adaptive`: attack if expected current damage reaches enemy HP, or Ultimate
  is legal. Otherwise wait when HP is at least26, enemy HP is above12 and a
  setup resource is available. Setup resources are ready Warm-up/Fair or a
  Path/First Aid card on hand. With Grit2, wait to complete Payback if HP is
  greater than the opponent's expected attack damage+3 and a setup resource
  exists. If these tests fail, attack. This is a fixed illustrative policy,
  not a learned or proven best strategy.

Zane HP-preservation weights are .80 /1.20 /1.05 /1.00 for
 rush/charge/adaptive/alternate. Charo weights are .75/1.00/1.40 for
 aggressive/balanced/defensive. HP at or below12 multiplies the weight by1.7.
Effective Energy is valued at .16 HP units for Zane and .24 for Charo.

Main actions repeatedly choose the highest positive heuristic score above.1,
then recompute. Skill and Art can therefore occur in either order. At most12
iterations are allowed; initial hand maximum5 and one Skill mean this exceeds
the number of legal useful actions in these decks. Reset refunds quota but
the Art card is still spent. Duplicate Reposition is not played merely to
reveal an already known Critical.

Skill scores estimate immediate offense plus one incoming attack's mitigation.
Ult scores value extra damage over one ordinary attack; no full future tree is
searched. Charo avoids Ultimate if the top is already publicly known Critical,
preserving Energy instead of spending15 merely for CP1. This rule can miss a
rare CP1 lethal when no cheaper option exists and is a policy limitation.

Before Check, defensive Art is compared with expected damage prevented,
weighted by HP preservation and remaining ordinary attacks that turn. Zane
may reserve the option to Reflect: expected reflected damage is multiplied
by.85 and compared with defensive Art utility. Reflection itself is activated
after positive attack damage only if Zane survived, Counter is legal, and
post-DEF/post-generic-Shield reflected damage would be positive. Normal mode
therefore naturally leaves Reflect unused against many small attacks.
Lethal incoming branches have zero expected Reflect value, since they cannot
produce a legal post-battle Counter.

Zane chooses regular Blink over regular Punch when the enemy has activated an
Art in the current battle. Every available Payback Swift Punch is then played
if its immediate expected damage gain exceeds.2. These are hand-consuming
choices, not free extra cards. No long-horizon hand-conservation search exists.

Draw the String's opportunity value subtracts3 Energy at the Energy shadow
price. Main Art scores account for sacrificing the option to reroll. At an
actual failed Check, reroll if its expected gain minus that Energy value
exceeds.1, or it offers a positive-probability potential lethal. The exposed
cards are returned, the deck is shuffled, CP is granted, and Check is performed
again. Only the final revealed cards are spent. Art quota prevents repetition.

## Important implementation boundaries

- Public Attack composition and explicit top reveals are available to policy.
  Hidden order is read only by `peek()` for printed reveal effects and by the
  mechanical Check itself. Shuffling invalidates known top information.
- Timing/phase legality is enforced by the turn driver and policies, not by a
  universal validator in every helper. Direct method calls in tests must set
  up the intended legal phase/state.
- Persistent generic/Normal shields are separate from battle, turn and
  until-next-owner-start buffs. All applicable next-damage shields reduce and
  are consumed together on a positive qualifying incoming amount.
- Normal Reflect is fixed half-damage rounded up, minus target DEF, then generic
  Shield. It is not a Normal Attack and does not use typed Normal shields.
  Direct and Mystic alternatives bypass DEF; only Mystic suppresses the
  recipient's damage-based Energy. Damage includes overkill beyond remainingHP.
- New defensive Art and offensive Art are resolved before Check. These starter
  decks have no Negation, so additive numerical effects commute; the engine
  does not emit a complete LIFO stack trace or enumerate every possible pass.
  The defender can reconsider after an attacking Art creates a new response
  opportunity. General buffs cannot be saved until after Attack is revealed.
- In particular, Charo's policy passes the legal opportunity to play an
  own-hand Emergency Guard in response to Zane's post-battle Reflect. That
  response could raise DEF and reduce Normal Reflect if Art quota remained.
  The engine applies the reflected amount immediately instead of exploring
  this additional response branch. This is an explicit bounded-policy limit,
  not a claim the card game forbids that response.
- A Battle clears battle-duration Punch/Blink buffs. Onslaught is one additional
  Battle, never a new turn: Art/Skill quotas do not reset, and full-turn buffs
  remain. The defender's turn-long DEF can therefore mitigate both attacks.
- Fatigue after Check waits until battle completion; reroll can return the last
  exposed card before exhaustion is judged. Lethal prevents declaring Reflect.
  Simultaneous HP loss and attacker exhaustion is recorded as a draw.
- Preparation is greedy and only stores useful defensive Instants (Bring It
  All/Emergency Guard), up to3. No free replacement/return is allowed. Charo's
  Draw the String stays on hand for own-turn use; Rusted Arrow is Main-only.
- Incoming hand overflow is automatically spent. Empty Main Deck is not a
  loss. Mulligan rejects First Aid, Time Warp, Adrenaline, Draw the String and
  extra opening duplicates, using no hidden-deck information.
- Shuffle counts refer to effect/cost instructions, not physical riffles.
  Setup and mulligan shuffles do not trigger Charo CP. Repeated effect shuffles
  stack CP for that global turn. Grit has no maximum; its extra value stops
  increasing at Payback, but the engine retains the literal Counter amount.
- Completed end-turn observations exclude the terminal partial turn. HP,
  Energy and damage totals in the terminal result include the actual finish.
  No number in this simulation measures human thinking time or fun.
