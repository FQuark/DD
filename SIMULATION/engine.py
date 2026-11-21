"""Bounded event simulation. Public information only for policy evaluation.

No third-party packages. Rules are frozen to the source hashes in manifest.json.
The engine models the printed starters; policies intentionally are heuristics.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass, field
import math
import random

CHARS = ('Zane', 'Charo', 'Sui')
COMMON = ['Strategic Planning', 'Emergency Guard', 'Power Surge', 'Absolute Negation',
          'First Aid Kit', 'Time Warp', 'Adrenaline Rush']
SPECIAL = {
    'Zane': ['Bring It All', 'Consecutive Punches', 'Path of the Unrivaled'],
    'Charo': ['Tactical Retreat', 'Draw the String', 'Reposition'],
    'Sui': ['Verdant Bloom', 'Grass That Endures', 'Whispering Briars'],
}
SKILLS = {
    'Zane': [('That was a warm-up', 2), ('Fair and Square', 1), ('Super Reflect', 1), ('The Built Different', 2)],
    'Charo': [('Calm the Breath', 2), ('Retrieving Arrows', 2), ('Breeze Steps', 2), ('From this range, I never miss!', 1)],
    'Sui': [('Grasping Roots', 1), ('Earthen Sanctuary', 2), ('Verdant Pulse', 2), ("The Plains' Reprisal", 1)],
}
INSTANTS = {'Bring It All', 'Tactical Retreat', 'Grass That Endures', 'Emergency Guard', 'Absolute Negation'}
TRIBUTE = {'Bring It All', 'Tactical Retreat', 'Verdant Bloom'}
DISCARD = {'Strategic Planning', 'Absolute Negation'}

@dataclass
class Config:
    mode: str = 'full'  # full / skills / attack
    cooldown_extra: bool = True
    zane_stacks: bool = True
    punches_own_turn: bool = True
    fatigue_priority: str = 'draw'  # both lose simultaneously -> draw / lethal / fatigue
    counter_after_check: bool = False  # optional whole-defense post-reveal stress mode, not in suite
    counter_vs_mystic: bool = False
    timewarp_ready: bool = False
    mulligan: bool = True
    perks: bool = True
    max_turns: int = 240

@dataclass
class Player:
    name: str
    rng: random.Random
    profile: str = 'balanced'
    hp: int = 40
    energy: int = 0
    deck: list = field(default_factory=list)
    main: list = field(default_factory=list)
    hand: list = field(default_factory=list)
    prepared: list = field(default_factory=list)  # (name, preparation global turn)
    spent: Counter = field(default_factory=Counter)
    cooldown: list = field(default_factory=lambda: [0]*4)
    ready: list = field(default_factory=lambda: [True]*4)
    hold: Counter = field(default_factory=Counter)
    temp: Counter = field(default_factory=Counter)
    permanent: Counter = field(default_factory=Counter)
    skill_used: bool = False
    art_used: bool = False
    counter_lock: bool = False
    own_turns: int = 0
    prev_attack: str | None = None
    current_attack: str | None = None
    known_top: str | None = None
    stats: Counter = field(default_factory=Counter)

    @property
    def cap(self):
        return 15 if self.name == 'Charo' else 20

    def stat(self, key, perks=True):
        base = {'pow': 5 if self.name == 'Zane' else 4, 'def': 2,
                'cp': 6 if self.name == 'Charo' else 4, 'hc': 1,
                'eg': 2 if self.name == 'Sui' else 0}.get(key, 0)
        return base + (int(perks) if key in ('pow', 'def') else 0) + self.hold[key] + self.temp[key] + self.permanent[key]

class Game:
    def __init__(self, a, b, seed, first=0, profiles=('balanced', 'balanced'), config=None, trace=False):
        self.config = config or Config()
        self.seed, self.first, self.turn, self.active = seed, first, 0, first
        # Seat-independent streams within a pair; different streams for mirror copies.
        self.players = [Player(n, random.Random(seed*1009 + CHARS.index(n)*101 + (i*17 if a == b else 0)), profiles[i]) for i, n in enumerate((a,b))]
        self.trace_enabled = trace
        self.trace = []
        self.winner = None
        self.reason = None
        self.max_chain = 0
        self.in_combat_check = False
        for p in self.players:
            p.deck = ['N']*28 + ['C']*12
            p.rng.shuffle(p.deck)
            if self.config.mode != 'attack':
                p.main = (SPECIAL[p.name] + COMMON)*3
                p.rng.shuffle(p.main)
                self.draw(p, 3)
                # All return one-copy dead/redundant pieces before reveal; no deck peeking.
                rejected = []
                for card in list(p.hand) if self.config.mulligan else []:
                    if card in ('Time Warp', 'Adrenaline Rush', 'First Aid Kit', 'Strategic Planning') or p.hand.count(card)>1:
                        p.hand.remove(card)
                        rejected.append(card)
                self.draw(p, len(rejected))
                p.main.extend(rejected)
                p.rng.shuffle(p.main)
                p.stats['mulligan_cards'] = len(rejected)
        self.log('setup', seed=seed, first=first, chars=[a,b], profiles=list(profiles), hands=[list(p.hand) for p in self.players])

    def log(self, event, **kw):
        if self.trace_enabled:
            self.trace.append({'turn': self.turn, 'event': event, **kw})

    def index(self, p):
        return 0 if p is self.players[0] else 1

    def other(self, p):
        return self.players[1-self.index(p)]

    def gain(self, p, amount):
        amount = max(0, amount)
        effective = min(amount, p.cap-p.energy)
        p.energy += effective
        p.stats['energy_gained'] += effective
        p.stats['energy_overflow'] += amount-effective

    def draw(self, p, count=1):
        for _ in range(count):
            if not p.main:
                p.stats['failed_draws'] += 1
                continue
            card = p.main.pop()
            p.stats['cards_drawn'] += 1
            if len(p.hand) < 5:
                p.hand.append(card)
            else:
                p.stats['hand_overflow'] += 1
                self.log('overflow', player=self.index(p), card=card)

    def crit_prob(self, p):
        n, c = len(p.deck), p.deck.count('C')  # composition is public, ordering is not
        h = min(n, p.stat('hc', self.config.perks))
        if not h or not n:
            return 0.
        if p.known_top == 'C':
            return 1.
        if p.known_top == 'N':
            n, h = n-1, h-1
        if h <= 0:
            return 0.
        return 1-math.comb(n-c,h)/math.comb(n,h) if n-c >= h else 1.

    def attack_damage(self, attacker, defender, kind):
        raw = attacker.stat('pow',self.config.perks) + (attacker.stat('cp',self.config.perks) if kind=='C' else 0) - defender.stat('def',self.config.perks)
        buff = attacker.temp['dmg']
        if attacker.name == 'Zane' and kind == 'N':
            buff += 1
        if attacker.temp['fair']:
            buff += 2 if kind=='N' else 1
        dmg = max(0, raw+buff) if raw>0 else 0
        shield = defender.temp['shield'] + defender.temp['critshield' if kind=='C' else 'normalshield']
        return max(0, dmg-shield)

    def expected(self, a, d):
        pc = self.crit_prob(a)
        return (1-pc)*self.attack_damage(a,d,'N') + pc*self.attack_damage(a,d,'C')

    def hp_value(self, p):
        # Utility units approximately HP; profile changes preferences, not game rules.
        base = {'aggressive': .70, 'balanced': 1.0, 'defensive': 1.40}[p.profile]
        return base * (1.55 if p.hp<=10 else 1.)

    def energy_value(self, p):
        return {'Zane': .24, 'Charo': .20, 'Sui': .28}[p.name]

    def card_value(self, p, card):
        values = {'Absolute Negation':1.3, 'First Aid Kit':min(2,40-p.hp)*self.hp_value(p),
                  'Time Warp':.6, 'Adrenaline Rush':min(3,p.cap-p.energy)*self.energy_value(p),
                  'Draw the String':3*self.crit_prob(p), 'Consecutive Punches':1.7,
                  'Path of the Unrivaled':1.5, 'Reposition':1.7, 'Bring It All':2.3,
                  'Tactical Retreat':1.4, 'Grass That Endures':1.0}
        return values.get(card, 1.)

    def discard_one(self, p):
        card = min(p.hand, key=lambda c:self.card_value(p,c))
        p.hand.remove(card)
        p.stats['discard_cost'] += 1
        self.log('discard_cost', player=self.index(p), card=card)

    def can_art(self, p, card, source):
        if self.config.mode!='full' or p.art_used or p.counter_lock:
            return False
        if source == 'hand' and self.index(p)!=self.active:
            return False
        if card in TRIBUTE and 'C' not in p.deck:
            return False
        # Art itself is still on hand at validation.
        return card not in DISCARD or len(p.hand) >= (2 if source=='hand' else 1)

    def available_instants(self,p):
        cards = [('prepared',c) for c,t in p.prepared if t<self.turn]
        if self.index(p)==self.active:
            cards += [('hand',c) for c in p.hand if c in INSTANTS]
        return [(s,c) for s,c in cards if self.can_art(p,c,s)]

    def take_art(self,p,card,source):
        if source=='hand':
            p.hand.remove(card)
        else:
            i = next(i for i,(c,t) in enumerate(p.prepared) if c==card and t<self.turn)
            p.prepared.pop(i)
        p.art_used=True
        p.stats['art_uses'] += 1
        p.stats['art:'+card] += 1
        if card in DISCARD:
            self.discard_one(p)
        if card in TRIBUTE:
            p.deck.remove('C')
            p.spent['C']+=1
            p.rng.shuffle(p.deck)
            p.known_top=None
            p.stats['tributes']+=1
        self.log('art',player=self.index(p),card=card,source=source)

    def use_art(self,p,card,source='hand',worth=1.):
        self.take_art(p,card,source)
        q=self.other(p)
        # Narrow policy: use Negation only to cancel an opposing art worth its cost.
        counters=[(s,c) for s,c in self.available_instants(q) if c=='Absolute Negation']
        threshold = 1.5 if q.profile=='aggressive' else 1.15
        if counters and worth>=threshold:
            s,c=counters[0]
            self.take_art(q,c,s)
            q.stats['negations']+=1
            p.stats['arts_negated']+=1
            self.max_chain=max(self.max_chain,2)
            self.log('negate',player=self.index(q),target=card)
        else:
            self.max_chain=max(self.max_chain,1)
            self.resolve_art(p,card)
        self.check_end('effect')

    def stack_top(self,p,kind):
        if kind not in p.deck:
            return False
        p.deck.remove(kind)
        p.rng.shuffle(p.deck)
        p.deck.append(kind)
        p.known_top=kind
        return True

    def resolve_art(self,p,c):
        if c=='Strategic Planning': self.draw(p,2)
        elif c=='First Aid Kit':
            heal=min(2,40-p.hp);p.hp+=heal;p.stats['healed']+=heal
        elif c=='Adrenaline Rush': self.gain(p,3)
        elif c=='Power Surge': p.temp['pow']+=1
        elif c=='Emergency Guard': p.temp['def']+=1
        elif c=='Bring It All': p.temp['def']+=3
        elif c=='Tactical Retreat': p.temp['critshield']+=4
        elif c=='Grass That Endures': self.gain(p,math.ceil(p.stats['last_damage']/2))
        elif c=='Consecutive Punches':
            previous = p.prev_attack if self.config.punches_own_turn else None
            p.temp['dmg']+=2 if previous=='N' else 1
        elif c=='Path of the Unrivaled': self.stack_top(p,'N');self.draw(p)
        elif c=='Draw the String': p.temp['cp']+=3
        elif c=='Reposition':
            p.temp['pow']+=1
            if p.deck:
                p.known_top=p.deck[-1]
                if p.known_top=='N':
                    p.rng.shuffle(p.deck);p.known_top=None
        elif c=='Verdant Bloom': self.draw(p);p.temp['bloom']+=1
        elif c=='Whispering Briars': self.damage(p,self.other(p),1,'mystic',False);self.gain(p,1)
        elif c=='Time Warp':
            candidates=[i for i in range(3) if p.cooldown[i]>0]
            if candidates:
                # Prefer useful core attack skill, otherwise largest cooldown.
                fav={'Zane':1,'Charo':0,'Sui':0}[p.name]
                i=max(candidates,key=lambda i:(int(i==fav),p.cooldown[i]))
                p.cooldown[i]-=1
                if self.config.timewarp_ready and p.cooldown[i]==0:p.ready[i]=True

    def skill_legal(self,p,i):
        if self.config.mode=='attack' or p.skill_used or not p.ready[i]: return False
        if i==2 and p.name in ('Zane','Charo') and (p.art_used or p.counter_lock):return False
        if i==3 and (p.energy<p.cap or (p.name=='Charo' and 'C' not in p.deck)): return False
        if p.name=='Charo' and i==0 and not p.hand: return False
        return True

    def use_skill(self,p,i):
        if self.config.counter_vs_mystic and p.name=='Sui' and i in (0,3):
            q=self.other(p)
            if q.name=='Zane' and self.skill_legal(q,2):self.use_skill(q,2)
        p.skill_used=True;p.ready[i]=False;p.cooldown[i]=SKILLS[p.name][i][1]
        p.stats['skill:'+SKILLS[p.name][i][0]]+=1
        p.stats['skill_uses']+=1
        self.log('skill',player=self.index(p),card=SKILLS[p.name][i][0])
        if i==3:
            p.energy-=p.cap;p.stats['ult_uses']+=1
            if not p.stats['first_ult_turn']: p.stats['first_ult_turn']=self.turn;p.stats['first_ult_own_turn']=p.own_turns
            self.log('ultimate',player=self.index(p),energy=p.energy)
        if p.name=='Zane':
            if i==0:p.hold['pow']+=1;p.hold['def']+=1
            elif i==1:p.temp['fair']+=1
            elif i==2:p.temp['shield']+=1;p.counter_lock=True
            elif self.config.zane_stacks or not p.permanent['pow']:
                p.permanent['pow']+=1;p.permanent['def']+=1
        elif p.name=='Charo':
            if i==0:self.discard_one(p);p.temp['hc']+=1
            elif i==1:
                p.temp['pow']+=1
                if p.spent['C']:
                    p.spent['C']-=1;p.deck.append('C');p.rng.shuffle(p.deck);p.known_top=None;p.stats['recycled']+=1
            elif i==2:p.temp['normalshield']+=2;p.counter_lock=True
            else:self.stack_top(p,'C')
        else:
            if i==0:self.damage(p,self.other(p),2,'mystic',True)
            elif i==1:p.hold['def']+=1;p.hold['eg']+=2
            elif i==2:self.gain(p,4)
            else:self.damage(p,self.other(p),5,'mystic',True)
        self.check_end('effect')

    def skill_score(self,p,i,can_attack):
        q=self.other(p);ev=self.expected(p,q) if can_attack else 0
        w=self.hp_value(p)
        if i==3:
            if p.name=='Zane': return 3.0 if self.config.zane_stacks or not p.permanent['pow'] else -1
            if p.name=='Charo':return (1-self.crit_prob(p))*(p.stat('cp',self.config.perks)+.6) if can_attack else -1
            return 5.0 if q.hp>5 else 100
        if p.name=='Zane':
            return [(.95 if can_attack else 0)+w, (2-self.crit_prob(p)) if can_attack else -1,-1][i]
        if p.name=='Charo':
            if i==0:
                if not can_attack:return -1
                before=self.crit_prob(p);p.temp['hc']+=1;after=self.crit_prob(p);p.temp['hc']-=1
                return (after-before)*(p.stat('cp',self.config.perks)+.6)-.65
            return (1.0+.15*int(bool(p.spent['C']))) if i==1 and can_attack else -1
        if i==0:return 100 if q.hp<=2 else 2.
        if i==1:return w + min(2,p.cap-p.energy)*self.energy_value(p)
        return min(4,p.cap-p.energy)*self.energy_value(p)

    def art_score(self,p,c,can_attack):
        q=self.other(p);w=self.hp_value(p);ev=self.expected(p,q) if can_attack else 0
        if c in INSTANTS:return -1
        if c=='First Aid Kit':return min(2,40-p.hp)*w
        if c=='Strategic Planning':return .65 if len(p.hand)<=3 and len(p.main)>=2 else .05
        if c=='Time Warp':return .75 if any(p.cooldown[:3]) else -1
        if c=='Adrenaline Rush':return min(3,p.cap-p.energy)*self.energy_value(p)
        if c=='Whispering Briars':return 100 if q.hp<=1 else 1+min(1,p.cap-p.energy)*self.energy_value(p)
        if not can_attack:return -1
        if c=='Power Surge':return 1.
        if c=='Draw the String':return 3*self.crit_prob(p)
        if c=='Consecutive Punches':return 2. if self.config.punches_own_turn and p.prev_attack=='N' else 1.
        if c=='Path of the Unrivaled':return self.attack_damage(p,q,'N')-ev+(.85 if len(p.hand)<=4 else .1)
        if c=='Reposition':return 1.+(1-self.crit_prob(p))*(self.crit_prob(p))*p.stat('cp',self.config.perks)
        if c=='Verdant Bloom':return 1.0+(.75 if len(p.hand)<=4 else .1)-.45
        return -1

    def main_actions(self,p,can_attack):
        # Recompute after each action; order is part of the heuristic, not optimal play.
        for _ in range(3):
            candidates=[]
            for i in (0,1,3,2):
                if self.skill_legal(p,i):
                    score=self.skill_score(p,i,can_attack)
                    candidates.append((score,'skill',i))
            for c in dict.fromkeys(p.hand):
                if self.can_art(p,c,'hand'):
                    candidates.append((self.art_score(p,c,can_attack),'art',c))
            if not candidates:break
            score,kind,action=max(candidates,key=lambda x:x[0])
            if score<=.10:break
            if kind=='skill':self.use_skill(p,action)
            else:self.use_art(p,action,worth=score)
            if self.reason:return

    def prepare(self,p):
        if self.config.mode!='full':return
        for c in sorted(list(p.hand),key=lambda c:self.card_value(p,c),reverse=True):
            if len(p.prepared)>=3:break
            if c in INSTANTS:
                p.hand.remove(c);p.prepared.append((c,self.turn));p.stats['prepared']+=1
                self.log('prepare',player=self.index(p),card=c)

    def defense(self,a,d,revealed=None):
        before=self.expected(a,d) if revealed is None else self.attack_damage(a,d,revealed)
        def evaluate():return self.expected(a,d) if revealed is None else self.attack_damage(a,d,revealed)
        options=[]
        if d.name in ('Zane','Charo') and self.skill_legal(d,2) and not d.art_used:
            key='shield' if d.name=='Zane' else 'normalshield';amount=1 if d.name=='Zane' else 2
            d.temp[key]+=amount;prevented=before-evaluate();d.temp[key]-=amount
            options.append((prevented*self.hp_value(d),'skill',2))
        for s,c in self.available_instants(d):
            if c not in ('Emergency Guard','Bring It All','Tactical Retreat'):continue
            key='def' if c!='Tactical Retreat' else 'critshield';amount={'Emergency Guard':1,'Bring It All':3,'Tactical Retreat':4}[c]
            d.temp[key]+=amount;prevented=before-evaluate();d.temp[key]-=amount
            # Critical Tribute has attack-deck opportunity cost. No hidden top-card lookup.
            value=prevented*self.hp_value(d)-(.35 if c in TRIBUTE else .08)
            options.append((value,'art',(s,c,prevented)))
        if not options:return
        value,kind,action=max(options,key=lambda x:x[0])
        if value<=.10:return
        if kind=='skill':self.use_skill(d,action)
        else:
            s,c,prevented=action
            self.use_art(d,c,s,worth=prevented)

    def damage(self,source,target,amount,kind,duelist):
        # Mystic bypasses DEF; generic Shield still applies and is consumed on event.
        attempted=max(0,amount)
        if kind=='mystic':
            amount=max(0,amount-target.temp['shield']);target.temp['shield']=0
        actual=max(0,amount)
        target.hp-=actual
        source.stats['damage_dealt']+=actual;target.stats['damage_taken']+=actual
        source.stats['damage_'+kind]+=actual
        source.stats['max_damage_event']=max(source.stats['max_damage_event'],actual)
        if kind=='attack':source.stats['max_attack_damage']=max(source.stats['max_attack_damage'],actual)
        target.stats['last_damage']=actual
        self.log('damage',source=self.index(source),target=self.index(target),kind=kind,amount=actual,hp=target.hp)
        if actual>0:
            if kind!='mystic':self.gain(target,actual+target.stat('eg',self.config.perks))
            if duelist and source.name=='Sui':self.gain(source,1);source.stats['passive_energy']+=1
            if target.hp>0 and self.config.mode=='full':
                opts=[(s,c) for s,c in self.available_instants(target) if c=='Grass That Endures']
                if opts and target.energy<target.cap and math.ceil(actual/2)*self.energy_value(target)>.1:
                    s,c=opts[0];self.use_art(target,c,s,worth=math.ceil(actual/2)*self.energy_value(target))
        return actual

    def check_end(self,context):
        if self.reason:return True
        dead=[p.hp<=0 for p in self.players]
        fatigue=[len(p.deck)==0 and not (self.in_combat_check and self.index(p)==self.active) for p in self.players]
        if context=='effect' or context=='combat':
            losers=[dead[i] or fatigue[i] for i in (0,1)]
            if all(losers) and any(dead) and any(fatigue):
                if self.config.fatigue_priority=='lethal':losers=dead
                elif self.config.fatigue_priority=='fatigue':losers=fatigue
            if any(losers):
                self.winner=None if all(losers) else (1 if losers[0] else 0)
                self.reason='simultaneous' if all(losers) else ('hp' if dead[1-self.winner] else 'fatigue')
                self.log('end',winner=self.winner,reason=self.reason)
                return True
        return False

    def combat(self,a,d):
        a.stats['attacks']+=1
        self.log('call',player=self.index(a))
        if not self.config.counter_after_check:self.defense(a,d)
        else:
            # This variant moves the whole defensive decision window after reveal;
            # it is explicitly a stress test, not a reading of the current rulebook.
            pass
        if self.reason:return
        if a.temp['bloom']:
            self.damage(a,d,a.temp['bloom'],'mystic',True)
            # Fatigue here was already checked for any Tribute during Call.
            if self.check_end('effect'):return
        count=min(len(a.deck),a.stat('hc',self.config.perks))
        cards=[a.deck.pop() for _ in range(count)];a.known_top=None
        self.in_combat_check=True
        # Exposed cards stay outside the deck until Complete; no arbitrary arts after Check.
        a.stats['attack_cards_checked']+=count
        if not cards:
            self.in_combat_check=False
            self.check_end('combat');return
        kind=max(set(cards),key=lambda k:(self.attack_damage(a,d,k),k=='C'))
        a.current_attack=kind
        self.log('check',player=self.index(a),cards=cards,chosen=kind)
        if self.config.counter_after_check:
            self.defense(a,d,kind)
            if self.reason:return
        value=self.attack_damage(a,d,kind)
        a.stats['critical_attacks' if kind=='C' else 'normal_attacks']+=1
        a.stats['zero_damage_attacks']+=int(value==0)
        key='critshield' if kind=='C' else 'normalshield'
        generic,typed=d.temp['shield'],d.temp[key]
        d.temp['shield']=0;d.temp[key]=0
        unshielded=self.attack_damage(a,d,kind)
        d.stats['shield_prevented']+=unshielded-value
        if unshielded<=0:d.temp['shield']=generic;d.temp[key]=typed
        self.damage(a,d,value,'attack',True)
        # Passive critical draw applies even at zero damage, after battle.
        if a.name=='Charo' and kind=='C':self.draw(a);a.stats['passive_draws']+=1
        a.spent.update(cards)
        self.in_combat_check=False
        self.check_end('combat')

    def run(self):
        while not self.reason and self.turn<self.config.max_turns:
            self.turn+=1
            self.active=self.first if self.turn%2 else 1-self.first
            a=self.players[self.active];d=self.other(a)
            for p in self.players:p.art_used=False;p.skill_used=False;p.counter_lock=False;p.temp.clear()
            a.hold.clear();a.own_turns+=1;a.current_attack=None
            damage_before=a.stats['damage_dealt']
            for i in range(4):
                if a.cooldown[i]>0:
                    a.cooldown[i]-=1
                    if not self.config.cooldown_extra and a.cooldown[i]==0:a.ready[i]=True
                else:a.ready[i]=True
            if self.config.mode!='attack' and not (self.turn==2):self.draw(a)
            self.log('turn_start',player=self.active,hp=[p.hp for p in self.players],energy=[p.energy for p in self.players],hand=list(a.hand),cooldown=list(a.cooldown),ready=list(a.ready))
            can_attack=self.turn!=1
            self.main_actions(a,can_attack)
            if self.reason:
                a.stats['max_own_turn_damage']=max(a.stats['max_own_turn_damage'],a.stats['damage_dealt']-damage_before)
                break
            self.prepare(a)
            if can_attack:self.combat(a,d)
            if not self.reason:
                a.stats['observed_end_turns']+=1
                a.stats['end_hand_sum']+=len(a.hand)
                a.stats['end_prepared_sum']+=len(a.prepared)
                a.stats['act_full_turns']+=int(len(a.prepared)==3)
                a.stats['empty_hand_turns']+=int(not a.hand)
                a.stats['energy_full_turns']+=int(a.energy==a.cap)
                a.prev_attack=a.current_attack
                self.log('turn_end',player=self.active,hp=[p.hp for p in self.players],energy=[p.energy for p in self.players],attack_remaining=[len(p.deck) for p in self.players])
            a.stats['max_own_turn_damage']=max(a.stats['max_own_turn_damage'],a.stats['damage_dealt']-damage_before)
        if not self.reason:self.reason='turn_limit';self.winner=None
        return self.result()

    def result(self):
        return {'seed':self.seed,'first':self.first,'chars':[p.name for p in self.players],
                'profiles':[p.profile for p in self.players],'winner':self.winner,'reason':self.reason,
                'turns':self.turn,'max_art_chain':self.max_chain,
                'players':[{'name':p.name,'hp':p.hp,'energy':p.energy,'attack_remaining':len(p.deck),'main_remaining':len(p.main),
                            'hand':len(p.hand),'prepared':len(p.prepared),'own_turns':p.own_turns,'stats':dict(p.stats)} for p in self.players]}
