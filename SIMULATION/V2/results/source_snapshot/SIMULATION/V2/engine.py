"""Manual, bounded implementation of the current Zane2/Charo2 starter cards.

Policies are explicit short-horizon heuristics, not optimal play.  A shuffled
deck's order is never consulted by a policy; only peek() reveals its top card.
The engine deliberately models only these printed cards, not a general TCG.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass, field
import math
import random

CHARS = ('Zane', 'Charo')
COMMON = ['Emergency Guard', 'Power Surge', 'First Aid Kit', 'Time Warp', 'Adrenaline Rush']
SPECIAL = {
    'Zane': ['Bring It All', 'Consecutive Punches', 'Path of the Unrivaled', 'Stay Steed', 'A Moment of Blink'],
    'Charo': ['Tactical Retreat', 'Draw the String', 'Reposition', 'Rusted Arrow', 'Focus'],
}
SKILLS = {
    'Zane': [('That was a warm-up', 1), ('Fair and Square', 2), ('Super Reflect', 2), ('The Built Different', 3)],
    'Charo': [('Calm the Breath', 1), ('Retrieving Arrows', 2), ('Breeze Steps', 2), ('From this range, I never miss!', 1)],
}
INSTANTS = {'Bring It All', 'Consecutive Punches', 'A Moment of Blink', 'Emergency Guard', 'Draw the String'}
TRIBUTE = {'Bring It All', 'Tactical Retreat'}


@dataclass
class Config:
    reflect_mode: str = 'normal'
    forced_skip_grit: bool = True
    timewarp_ready: bool = False
    swift_after_quota: bool = True
    max_turns: int = 200
    mulligan: bool = True


@dataclass
class Player:
    name: str
    index: int
    rng: random.Random
    policy: str
    hp: int
    max_hp: int
    cap: int
    energy: int = 0
    deck: list = field(default_factory=list)
    main: list = field(default_factory=list)
    hand: list = field(default_factory=list)
    prepared: list = field(default_factory=list)
    spent: Counter = field(default_factory=Counter)
    art_spent: Counter = field(default_factory=Counter)
    cooldown: list = field(default_factory=lambda: [0]*4)
    ready: list = field(default_factory=lambda: [True]*4)
    hold: Counter = field(default_factory=Counter)
    temp: Counter = field(default_factory=Counter)
    battle: Counter = field(default_factory=Counter)
    shields: Counter = field(default_factory=Counter)
    grit: int = 0
    own_turns: int = 0
    prev_attacked: bool | None = None
    prev_forced_skip: bool = False
    current_attacks: int = 0
    known_top: str | None = None
    skill_used: bool = False
    art_used: bool = False
    counter_lock: bool = False
    stats: Counter = field(default_factory=Counter)

    @property
    def payback(self):
        return self.name == 'Zane' and self.grit >= 3

    def stat(self, key):
        base = {'pow': 5, 'def': 3, 'cp': 4 if self.name == 'Zane' else 6,
                'hc': 1, 'eg': 0}.get(key, 0)
        return base + self.hold[key] + self.temp[key] + self.battle[key]


class Game:
    def __init__(self, seed, first=0, zane_policy='adaptive', charo_policy='balanced', config=None, trace=False):
        self.config = config or Config()
        if self.config.reflect_mode not in ('normal', 'mystic', 'direct'):
            raise ValueError('reflect_mode must be normal, mystic or direct')
        if zane_policy not in ('rush', 'charge', 'adaptive', 'alternate'):
            raise ValueError('Unknown Zane policy')
        if charo_policy not in ('balanced', 'aggressive', 'defensive'):
            raise ValueError('Unknown Charo policy')
        self.seed, self.first, self.active, self.turn = seed, first, first, 0
        self.players = [Player('Zane', 0, random.Random(seed*1009+31), zane_policy, 44, 44, 25),
                        Player('Charo', 1, random.Random(seed*1009+173), charo_policy, 40, 40, 15)]
        self.trace_enabled, self.trace = trace, []
        self.winner, self.reason = None, None
        self.in_battle = False
        self.check_owner = None
        self.battle_number = 0
        self.intend_attack = False
        for p in self.players:
            p.deck = ['N']*18+['C']*12
            p.rng.shuffle(p.deck)
            p.main = (SPECIAL[p.name]+COMMON)*3
            p.rng.shuffle(p.main)
            self.draw(p,3)
            rejected=[]
            for c in list(p.hand) if self.config.mulligan else []:
                if c in ('First Aid Kit','Time Warp','Adrenaline Rush','Draw the String') or p.hand.count(c)>1:
                    p.hand.remove(c);rejected.append(c)
            self.draw(p,len(rejected))
            p.main.extend(rejected);p.rng.shuffle(p.main)
            p.stats['mulligan_cards']=len(rejected)
        self.log('setup',seed=seed,first=first,policies=[zane_policy,charo_policy],
                 hands=[list(p.hand) for p in self.players])

    def log(self,event,**kw):
        if self.trace_enabled:self.trace.append({'turn':self.turn,'event':event,**kw})

    def other(self,p):
        return self.players[1-p.index]

    def gain(self,p,n):
        n=max(0,n);actual=min(n,p.cap-p.energy)
        p.energy+=actual;p.stats['energy_gained']+=actual;p.stats['energy_overflow']+=n-actual
        return actual

    def draw(self,p,n=1):
        for _ in range(n):
            if not p.main:p.stats['failed_draws']+=1;continue
            c=p.main.pop();p.stats['cards_drawn']+=1
            if len(p.hand)<5:p.hand.append(c)
            else:
                p.art_spent[c]+=1;p.stats['hand_overflow']+=1
                self.log('hand_overflow',player=p.index,card=c)

    def shuffle(self,p):
        p.rng.shuffle(p.deck);p.known_top=None;p.stats['shuffles']+=1
        if p.name=='Charo':
            p.temp['cp']+=1;p.stats['passive_cp_triggers']+=1
        self.log('shuffle',player=p.index,remaining=len(p.deck),cp=p.stat('cp'))

    def peek(self,p):
        p.known_top=p.deck[-1] if p.deck else None
        self.log('reveal_top',player=p.index,card=p.known_top)
        return p.known_top

    def crit_prob(self,p):
        if not p.deck:return 0.
        if p.known_top is not None:return float(p.known_top=='C')
        return p.deck.count('C')/len(p.deck)

    def attack_damage(self,a,d,kind,include_shields=True):
        raw=max(0,a.stat('pow')+(a.stat('cp') if kind=='C' else 0)-d.stat('def'))
        if include_shields:
            raw=max(0,raw-d.shields['generic']-(d.shields['normal'] if kind=='N' else 0))
        return raw

    def expected(self,a,d):
        pc=self.crit_prob(a)
        return pc*self.attack_damage(a,d,'C')+(1-pc)*self.attack_damage(a,d,'N')

    def hp_value(self,p):
        w=({'rush':.8,'charge':1.2,'adaptive':1.05,'alternate':1.0}[p.policy] if p.name=='Zane'
           else {'aggressive':.75,'balanced':1.0,'defensive':1.4}[p.policy])
        return w*(1.7 if p.hp<=12 else 1.)

    def energy_value(self,p):
        return .16 if p.name=='Zane' else .24

    def shield_value(self,p,amount,kind='generic'):
        q=self.other(p);pc=self.crit_prob(q)
        if kind=='normal':return (1-pc)*min(amount,self.attack_damage(q,p,'N'))
        return pc*min(amount,self.attack_damage(q,p,'C'))+(1-pc)*min(amount,self.attack_damage(q,p,'N'))

    def reflect_amount(self,zane,attacker,received):
        amount=math.ceil(received/2)
        if self.config.reflect_mode=='normal':amount=max(0,amount-attacker.stat('def'))
        return max(0,amount-attacker.shields['generic'])

    def expected_reflect(self,zane,attacker):
        pc=self.crit_prob(attacker)
        def value(kind):
            received=self.attack_damage(attacker,zane,kind)
            return self.reflect_amount(zane,attacker,received) if received<zane.hp else 0.
        return pc*value('C')+(1-pc)*value('N')

    def refresh(self,p):
        for i in range(4):
            if p.cooldown[i]>0:p.cooldown[i]-=1
            else:p.ready[i]=True

    def begin_turn(self):
        self.turn+=1
        self.active=self.first if self.turn%2 else 1-self.first
        for p in self.players:
            p.temp.clear();p.battle.clear();p.skill_used=False;p.art_used=False;p.counter_lock=False
        a=self.players[self.active]
        if a.name=='Zane' and a.own_turns>0 and a.prev_attacked is False:
            if self.config.forced_skip_grit or not a.prev_forced_skip:
                a.grit+=1;a.stats['grit_gained']+=1
                self.log('grit',player=0,grit=a.grit)
                if a.payback and not a.stats['first_payback_own_turn']:
                    a.stats['first_payback_own_turn']=a.own_turns+1
                    a.stats['first_payback_global_turn']=self.turn
                    a.stats['payback_hp']=a.hp
                    self.log('payback',player=0,hp=a.hp,own_turn=a.own_turns+1)
        a.hold.clear();a.current_attacks=0;a.own_turns+=1
        self.refresh(a)
        if self.turn!=2:self.draw(a)
        self.log('turn_start',player=self.active,hp=[p.hp for p in self.players],
                 energy=[p.energy for p in self.players],grit=self.players[0].grit,
                 hand=list(a.hand),cooldown=list(a.cooldown),ready=list(a.ready),
                 shields=[dict(p.shields) for p in self.players])

    def skill_legal(self,p,i):
        if p.skill_used or not p.ready[i]:return False
        if p.name=='Zane' and i==2 and (p.art_used or p.counter_lock):return False
        if i==3:
            if p.energy<p.cap:return False
            if p.name=='Charo' and 'C' not in p.deck:return False
        return True

    def use_skill(self,p,i):
        if not self.skill_legal(p,i):raise ValueError('Illegal skill activation')
        p.skill_used=True;p.ready[i]=False;p.cooldown[i]=SKILLS[p.name][i][1]
        p.stats['skill_uses']+=1;p.stats['skill:'+SKILLS[p.name][i][0]]+=1
        self.log('skill',player=p.index,card=SKILLS[p.name][i][0])
        if i==3:
            p.energy-=p.cap;p.stats['ult_uses']+=1
            if not p.stats['first_ult_own_turn']:
                p.stats['first_ult_own_turn']=p.own_turns;p.stats['first_ult_hp']=p.hp
                p.stats['first_ult_global_turn']=self.turn
            self.log('ultimate',player=p.index,hp=p.hp,energy=p.energy)
        if p.name=='Zane':
            if i==0:
                n=2 if p.payback else 1;p.hold['pow']+=n;p.hold['def']+=n
            elif i==1:self.draw(p);p.temp['fair_pending']=1
            elif i==2:p.counter_lock=True
            else:p.temp['onslaught']=1;p.temp['pow']+=int(p.payback)
        else:
            if i==0:
                top=self.peek(p)
                if top=='C':p.temp['pow']+=1
                elif top=='N':self.shuffle(p)
            elif i==1:
                p.temp['pow']+=1
                if p.spent['C']:
                    p.spent['C']-=1;p.deck.append('C');p.stats['recycled']+=1;self.shuffle(p)
            elif i==2:
                top=self.peek(p)
                # Compare keeping known Critical with shuffling for persistent Shield.
                keep=self.expected(p,self.other(p)) if self.intend_attack else 0.
                n=len(p.deck);pc=p.deck.count('C')/n if n else 0.
                if n:
                    known=p.known_top;p.known_top=None;p.temp['cp']+=1
                    shuffled=self.expected(p,self.other(p)) if self.intend_attack else 0.
                    p.temp['cp']-=1;p.known_top=known
                    benefit=self.shield_value(p,3,'normal')*self.hp_value(p)
                    if top=='N' or shuffled+benefit>keep+.15:
                        self.shuffle(p);p.shields['normal']+=3;p.stats['normal_shield_granted']+=3
            else:
                p.deck.remove('C');self.shuffle(p);p.deck.append('C');p.known_top='C'
        self.check_end()

    def is_swift(self,p,c):
        return c=='Consecutive Punches' and p.payback

    def can_art(self,p,c,source='hand'):
        if p.counter_lock:return False
        swift=self.is_swift(p,c)
        if p.art_used and not(swift and self.config.swift_after_quota):return False
        if source=='hand':
            if self.active!=p.index or c not in p.hand:return False
        elif source=='prepared':
            if not any(card==c and t<self.turn for card,t in p.prepared):return False
            if c not in INSTANTS:return False
        else:return False
        if c not in INSTANTS and self.active!=p.index:return False
        if c in TRIBUTE and 'C' not in p.deck:return False
        if c=='Draw the String' and p.energy<3:return False
        if c=='Rusted Arrow' and not p.spent['C']:return False
        return True

    def use_art(self,p,c,source='hand'):
        if not self.can_art(p,c,source):raise ValueError('Illegal Art activation: '+c)
        if source=='hand':p.hand.remove(c)
        else:
            i=next(i for i,(card,t) in enumerate(p.prepared) if card==c and t<self.turn)
            p.prepared.pop(i)
        if not self.is_swift(p,c):p.art_used=True
        else:p.stats['swift_uses']+=1
        p.art_spent[c]+=1;p.stats['art_uses']+=1;p.stats['art:'+c]+=1
        if self.in_battle:p.battle['art_activations']+=1
        self.log('art',player=p.index,card=c,source=source,swift=self.is_swift(p,c))
        if c in TRIBUTE:
            p.deck.remove('C');p.spent['C']+=1;p.stats['tributes']+=1;self.shuffle(p)
        if c=='Draw the String':
            p.energy-=3;p.stats['energy_tribute']+=3;p.stats['energy_tribute_paid']+=3
        if c=='Bring It All':p.temp['def']+=3 if p.payback else 2
        elif c=='Consecutive Punches':p.battle['pow']+=1
        elif c=='A Moment of Blink':p.battle['pow']+=2
        elif c=='Path of the Unrivaled':
            n=min(3,p.grit);p.shields['generic']+=n;p.stats['generic_shield_granted']+=n
        elif c=='Stay Steed':
            p.hold['pow']+=1
            if p.prev_attacked is False:p.hold['def']+=1
        elif c=='Emergency Guard':p.temp['def']+=1
        elif c=='Power Surge':p.temp['pow']+=1
        elif c=='First Aid Kit':
            n=min(2,p.max_hp-p.hp);p.hp+=n;p.stats['healed']+=n
        elif c=='Time Warp':
            indices=[i for i in range(3) if p.cooldown[i]>0]
            if indices:
                favored=0
                i=max(indices,key=lambda i:(i==favored,p.cooldown[i]));p.cooldown[i]-=1
                if self.config.timewarp_ready and p.cooldown[i]==0:p.ready[i]=True
        elif c=='Adrenaline Rush':self.gain(p,3)
        elif c=='Tactical Retreat':
            self.draw(p);p.shields['generic']+=2;p.stats['generic_shield_granted']+=2
        elif c=='Focus':p.temp['cp']+=3
        elif c=='Reposition':
            top=self.peek(p)
            if top=='C':p.art_used=False;p.stats['resets']+=1;self.log('reset',player=p.index)
            elif top=='N':self.shuffle(p)
        elif c=='Rusted Arrow':
            p.spent['C']-=1;p.deck.append('C');p.stats['recycled']+=1;self.shuffle(p)
        # Draw the String's exposed-card handling is performed atomically in combat.
        self.check_end()

    def available_instants(self,p):
        result=[('prepared',c) for c,t in p.prepared if t<self.turn and self.can_art(p,c,'prepared')]
        if p.index==self.active:
            result += [('hand',c) for c in p.hand if c in INSTANTS and self.can_art(p,c,'hand')]
        return result

    def choose_attack(self,p):
        if self.turn==1:return False
        if p.name=='Charo' or p.payback or p.policy=='rush':return True
        q=self.other(p)
        if p.policy=='charge':return False
        if self.expected(p,q)>=q.hp:return True
        if self.skill_legal(p,3):return True
        if p.policy=='alternate':return p.prev_attacked is False
        # Adaptive waits while healthy, or when a final safe setup turn reaches Payback.
        danger=self.expected(q,p)
        support=(self.skill_legal(p,0) or self.skill_legal(p,1)
                 or any(c in p.hand for c in ('Path of the Unrivaled','First Aid Kit')))
        if p.grit==2 and p.hp>danger+3 and support:return False
        return not(p.hp>=26 and support and q.hp>12)

    def _charo_calm_gain(self,p):
        q=self.other(p);before=self.expected(p,q);pc=self.crit_prob(p)
        if p.known_top=='C':
            p.temp['pow']+=1;v=self.expected(p,q);p.temp['pow']-=1;return v-before
        # Reveal C keeps it and grants POW; reveal N shuffles and grants CP.
        p.temp['pow']+=1
        cvalue=self.attack_damage(p,q,'C');p.temp['pow']-=1
        known=p.known_top;p.known_top=None;p.temp['cp']+=1
        shuffled=self.expected(p,q)
        p.temp['cp']-=1;p.known_top=known
        return pc*cvalue+(1-pc)*shuffled-before

    def skill_score(self,p,i,attack):
        q=self.other(p);w=self.hp_value(p)
        if p.name=='Zane':
            if i==2:return -1.
            if i==0:
                n=2 if p.payback else 1
                return (n if attack else 0)+self.shield_value(p,n)*w
            if i==1:
                return (.9 if len(p.hand)<5 else .1)+(self.shield_value(p,2,'normal')*w if not attack else 0)
            if not attack:return -1.
            bonus=int(p.payback);p.temp['pow']+=bonus
            result=2*self.expected(p,q);p.temp['pow']-=bonus
            return result-self.expected(p,q)-.15
        if i==0:return self._charo_calm_gain(p) if attack else -.2
        if i==1:
            if not p.spent['C']:return 1. if attack else -.2
            before=self.expected(p,q)
            p.temp['pow']+=1;p.temp['cp']+=1
            known=p.known_top;p.known_top=None
            # Probability after recycling is public and differs from existing deck.
            pc=(p.deck.count('C')+1)/(len(p.deck)+1)
            after=pc*self.attack_damage(p,q,'C')+(1-pc)*self.attack_damage(p,q,'N')
            p.temp['pow']-=1;p.temp['cp']-=1;p.known_top=known
            return (after-before if attack else 0)+.25
        if i==2:
            before=self.expected(p,q);known=p.known_top
            p.known_top=None;p.temp['cp']+=1;shuffled=self.expected(p,q)
            p.known_top=known;p.temp['cp']-=1
            if known=='C':offense=max(0,shuffled-before)
            else:
                # On C branch retain top; on N branch shuffle and take Shield.
                pc=self.crit_prob(p)
                offense=max(0,(pc*self.attack_damage(p,q,'C')+(1-pc)*shuffled)-before)
            defense=self.shield_value(p,3,'normal')*w*(1-self.crit_prob(p) if known!='C' else .4)
            return (offense if attack else 0)+defense
        if not attack:return -1.
        if p.known_top=='C':return -1.  # preserve Ult rather than pay15 only for CP1
        before=self.expected(p,q);p.temp['cp']+=1
        after=self.attack_damage(p,q,'C');p.temp['cp']-=1
        return after-before+.15

    def reroll_option_value(self,p):
        if not any(c=='Draw the String' and self.can_art(p,c,'hand') for c in p.hand):return 0.
        pc=self.crit_prob(p)
        if pc>=1:return 0.
        q=self.other(p)
        p.temp['cp']+=1
        gain=pc*(self.attack_damage(p,q,'C')-self.attack_damage(p,q,'N'))
        p.temp['cp']-=1
        return (1-pc)*max(0,gain-3*self.energy_value(p))

    def art_score(self,p,c,attack):
        q=self.other(p);w=self.hp_value(p);attacks=2 if p.temp['onslaught'] else 1
        reserve=self.reroll_option_value(p) if attack and p.name=='Charo' else 0.
        if c in INSTANTS:return -1.
        if c=='First Aid Kit':score=min(2,p.max_hp-p.hp)*w
        elif c=='Time Warp':score=.7 if any(p.cooldown[:3]) else -1.
        elif c=='Adrenaline Rush':score=min(3,p.cap-p.energy)*self.energy_value(p)
        elif c=='Power Surge':score=attacks if attack else -1.
        elif c=='Stay Steed':
            score=(attacks if attack else 0)+(self.shield_value(p,1)*w if p.prev_attacked is False else 0)
        elif c=='Path of the Unrivaled':score=self.shield_value(p,min(p.grit,3))*w
        elif c=='Focus':score=3*self.crit_prob(p) if attack else -1.
        elif c=='Tactical Retreat':
            score=self.shield_value(p,2)*w+(.8 if len(p.hand)<5 else .1)-.35
            if attack:
                before=self.expected(p,q);known=p.known_top;p.known_top=None;p.temp['cp']+=1
                pc=(p.deck.count('C')-1)/(len(p.deck)-1) if len(p.deck)>1 else 0
                after=pc*self.attack_damage(p,q,'C')+(1-pc)*self.attack_damage(p,q,'N')
                p.known_top=known;p.temp['cp']-=1;score+=after-before
        elif c=='Reposition':
            if not attack or p.known_top=='C':return -1.
            before=self.expected(p,q);pc=self.crit_prob(p)
            known=p.known_top;p.known_top=None;p.temp['cp']+=1
            shuffled=self.expected(p,q);p.temp['cp']-=1;p.known_top=known
            score=(1-pc)*(shuffled-self.attack_damage(p,q,'N'))+pc*.4
        elif c=='Rusted Arrow':
            if not p.spent['C']:return -1.
            before=self.expected(p,q);known=p.known_top;p.known_top=None;p.temp['cp']+=1
            pc=(p.deck.count('C')+1)/(len(p.deck)+1)
            after=pc*self.attack_damage(p,q,'C')+(1-pc)*self.attack_damage(p,q,'N')
            p.known_top=known;p.temp['cp']-=1
            score=(after-before if attack else 0)+.2
        else:return -1.
        return score-reserve

    def main_actions(self,p,attack):
        # Up to all Main hand cards plus one skill; Reset can refund Art, not cards.
        for _ in range(12):
            choices=[]
            for i in (0,1,2,3):
                if self.skill_legal(p,i):choices.append((self.skill_score(p,i,attack),'skill',i))
            for c in dict.fromkeys(p.hand):
                if self.can_art(p,c):choices.append((self.art_score(p,c,attack),'art',c))
            if not choices:return
            score,typ,value=max(choices,key=lambda x:x[0])
            if score<=.1:return
            if typ=='skill':self.use_skill(p,value)
            else:self.use_art(p,value)
            if self.reason:return

    def prepare(self,p):
        priorities={'Bring It All':2.0,'Emergency Guard':1.0}
        for c in sorted(list(p.hand),key=lambda c:priorities.get(c,0),reverse=True):
            if len(p.prepared)>=3:return
            if c in priorities:
                p.hand.remove(c);p.prepared.append((c,self.turn));p.stats['prepared']+=1
                self.log('prepare',player=p.index,card=c)

    def defense(self,a,d,remaining=1):
        if d.art_used or d.counter_lock:return
        baseline=self.expected(a,d)
        reserve=0.
        if d.name=='Zane' and self.skill_legal(d,2):reserve=self.expected_reflect(d,a)*.85
        choices=[]
        for source,c in self.available_instants(d):
            if c not in ('Bring It All','Emergency Guard'):continue
            n=(3 if d.payback else 2) if c=='Bring It All' else 1
            d.temp['def']+=n;prevented=baseline-self.expected(a,d);d.temp['def']-=n
            value=prevented*self.hp_value(d)*remaining-(.35 if c=='Bring It All' else .12)
            choices.append((value,source,c))
        if choices:
            value,source,c=max(choices)
            if value>max(.1,reserve):self.use_art(d,c,source)

    def offensive_instants(self,a,d):
        if a.name!='Zane':return
        # Regular Art choice: Blink is stronger if enemy Art was activated here.
        candidates=[]
        for source,c in self.available_instants(a):
            if source!='hand':continue
            if c=='A Moment of Blink' and d.battle['art_activations']:
                candidates.append((2,c))
            elif c=='Consecutive Punches' and not self.is_swift(a,c):candidates.append((1,c))
        if candidates:
            n,c=max(candidates);before=self.expected(a,d);a.battle['pow']+=n
            gain=self.expected(a,d)-before;a.battle['pow']-=n
            if gain>.2:self.use_art(a,c)
        # Swift cards keep ordinary quota free and every copy is spent separately.
        while 'Consecutive Punches' in a.hand and a.payback and self.can_art(a,'Consecutive Punches'):
            before=self.expected(a,d);a.battle['pow']+=1
            gain=self.expected(a,d)-before;a.battle['pow']-=1
            if gain<=.2:break
            self.use_art(a,'Consecutive Punches')

    def deal_damage(self,source,target,amount,kind='attack',attack_type=None):
        raw=max(0,amount)
        generic=target.shields['generic']
        normal=target.shields['normal'] if kind=='attack' and attack_type=='N' else 0
        actual=max(0,raw-generic-normal)
        if raw>0:
            target.shields['generic']=0
            if kind=='attack' and attack_type=='N':target.shields['normal']=0
        target.hp-=actual;target.stats['damage_taken']+=actual
        source.stats['damage_dealt']+=actual;source.stats['damage_'+kind]+=actual
        source.stats['max_damage_event']=max(source.stats['max_damage_event'],actual)
        if kind=='attack':source.stats['max_attack_damage']=max(source.stats['max_attack_damage'],actual)
        target.stats['shield_prevented']+=raw-actual
        if actual>0 and kind!='mystic':self.gain(target,actual+target.stat('eg'))
        self.log('damage',source=source.index,target=target.index,kind=kind,attack_type=attack_type,
                 amount=actual,hp=target.hp,energy=target.energy)
        return actual

    def reflect(self,zane,attacker,received):
        if received<=0 or zane.hp<=0 or not self.skill_legal(zane,2):return 0
        self.use_skill(zane,2)
        amount=math.ceil(received/2)
        if self.config.reflect_mode=='normal':amount=max(0,amount-attacker.stat('def'))
        kind='mystic' if self.config.reflect_mode=='mystic' else 'reflection'
        dealt=self.deal_damage(zane,attacker,amount,kind)
        zane.stats['reflection_damage']+=dealt;zane.stats['reflect_uses']+=1
        return dealt

    def combat(self,a,d,remaining=1):
        self.in_battle=True;self.battle_number+=1
        for p in self.players:p.battle.clear()
        a.current_attacks+=1;a.stats['attacks']+=1
        self.log('call',player=a.index,battle=self.battle_number,remaining_attacks=remaining)
        self.defense(a,d,remaining)
        if not self.reason:self.offensive_instants(a,d)
        if not self.reason and not d.art_used:self.defense(a,d,remaining)
        if not self.reason:self.offensive_instants(a,d)
        if self.reason:
            self.in_battle=False;return
        count=min(len(a.deck),a.stat('hc'))
        cards=[a.deck.pop() for _ in range(count)]
        a.known_top=None;self.check_owner=a.index
        a.stats['attack_cards_checked']+=count
        self.log('check',player=a.index,cards=list(cards),reroll=False)
        if a.name=='Charo' and 'C' not in cards and cards and self.can_art(a,'Draw the String'):
            # Reroll decision uses the revealed miss, current public deck composition,
            # energy opportunity cost and current defenses, never future top order.
            n=len(a.deck)+len(cards);pc=a.deck.count('C')/n
            a.temp['cp']+=1
            gain=pc*(self.attack_damage(a,d,'C')-self.attack_damage(a,d,'N'))
            a.temp['cp']-=1
            value=gain-3*self.energy_value(a)
            if value>.1 or (self.attack_damage(a,d,'C')>=d.hp and pc>0):
                self.use_art(a,'Draw the String')
                a.deck.extend(cards);cards=[];self.shuffle(a)
                count=min(len(a.deck),a.stat('hc'));cards=[a.deck.pop() for _ in range(count)]
                a.stats['attack_cards_checked']+=count;a.stats['rerolls']+=1
                a.stats['reroll_success']+=int('C' in cards)
                self.log('check',player=a.index,cards=list(cards),reroll=True)
        if not cards:
            self.check_owner=None;self.in_battle=False;self.check_end(True);return
        kind=max(set(cards),key=lambda k:(self.attack_damage(a,d,k),k=='C'))
        amount=self.attack_damage(a,d,kind,False)
        actual=self.deal_damage(a,d,amount,'attack',kind)
        a.stats['critical_attacks' if kind=='C' else 'normal_attacks']+=1
        a.stats['zero_damage_attacks']+=int(actual==0)
        a.stats['attack_cards_spent']+=len(cards)
        a.spent.update(cards)
        # A dead Duelist cannot declare a post-battle Counter. Pending last-card
        # Fatigue is assessed after the battle together with HP outcomes.
        if d.name=='Zane' and d.hp>0 and actual>0 and self.skill_legal(d,2):
            if self.reflect_amount(d,a,actual)>.1:self.reflect(d,a,actual)
        self.check_owner=None;self.in_battle=False
        for p in self.players:p.battle.clear()
        self.check_end(True)
        self.log('battle_end',player=a.index,chosen=kind,damage=actual,hp=[p.hp for p in self.players],
                 energy=[p.energy for p in self.players],attack_remaining=[len(p.deck) for p in self.players])

    def check_end(self,finish_battle=False):
        if self.reason:return True
        dead=[p.hp<=0 for p in self.players]
        fatigue=[not p.deck and not(p.index==self.check_owner and not finish_battle) for p in self.players]
        losers=[dead[i] or fatigue[i] for i in (0,1)]
        if any(losers):
            self.winner=None if all(losers) else 1 if losers[0] else 0
            self.reason='simultaneous' if all(losers) else 'hp' if dead[1-self.winner] else 'fatigue'
            self.log('end',winner=self.winner,reason=self.reason)
            return True
        return False

    def end_turn(self,a,forced=False):
        if a.temp['fair_pending'] and a.current_attacks==0:
            a.shields['normal']+=2;a.stats['normal_shield_granted']+=2
            self.log('fair_shield',player=a.index,amount=2)
        a.prev_attacked=a.current_attacks>0;a.prev_forced_skip=forced
        a.stats['observed_end_turns']+=1
        a.stats['end_hand_sum']+=len(a.hand)
        a.stats['empty_hand_turns']+=int(not a.hand)
        a.stats['act_full_turns']+=int(len(a.prepared)==3)
        a.stats['end_prepared_sum']+=len(a.prepared)
        a.stats['energy_full_turns']+=int(a.energy==a.cap)
        self.log('turn_end',player=a.index,hp=[p.hp for p in self.players],energy=[p.energy for p in self.players],
                 attack_remaining=[len(p.deck) for p in self.players],hand=len(a.hand),grit=self.players[0].grit,
                 shields=[dict(p.shields) for p in self.players])

    def run(self):
        while not self.reason and self.turn<self.config.max_turns:
            self.begin_turn();a=self.players[self.active];d=self.other(a)
            attack=self.choose_attack(a);self.intend_attack=attack
            a.stats['own_turn_opportunities']+=1
            before=a.stats['damage_dealt']
            self.main_actions(a,attack)
            if self.reason:break
            self.prepare(a)
            if attack:
                remaining=2 if a.temp['onslaught'] else 1
                for i in range(remaining):
                    self.combat(a,d,remaining-i)
                    if self.reason:break
                    if i==0 and remaining==2:
                        a.stats['onslaught_extra_attacks']+=1
                        self.log('onslaught_ready',player=a.index)
            elif self.turn==1:a.stats['forced_skips']+=1
            else:a.stats['skipped_voluntary']+=1;a.stats['voluntary_skips']+=1
            a.stats['max_own_turn_damage']=max(a.stats['max_own_turn_damage'],a.stats['damage_dealt']-before)
            if not self.reason:self.end_turn(a,forced=self.turn==1)
        if not self.reason:self.reason='turn_limit';self.winner=None
        return self.result()

    def result(self):
        return {'seed':self.seed,'first':self.first,'chars':list(CHARS),
                'policies':[p.policy for p in self.players],'profiles':[p.policy for p in self.players],
                'winner':self.winner,'reason':self.reason,'turns':self.turn,
                'players':[{'name':p.name,'hp':p.hp,'energy':p.energy,'attack_remaining':len(p.deck),
                            'main_remaining':len(p.main),'hand':len(p.hand),'prepared':len(p.prepared),
                            'own_turns':p.own_turns,'grit':p.grit,'payback':p.payback,'stats':dict(p.stats)} for p in self.players]}
