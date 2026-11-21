"""Run the predeclared suite and save raw records, summaries and source manifest."""
from __future__ import annotations
import argparse
import csv
from dataclasses import asdict
from collections import Counter, defaultdict
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import statistics
import subprocess
import time

from engine import CHARS, Config, Game

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
PAIRS=list(itertools.combinations(CHARS,2))

def percentile(values,p):
    if not values:return None
    x=sorted(values);i=(len(x)-1)*p;lo=int(i);hi=min(lo+1,len(x)-1)
    return x[lo]+(i-lo)*(x[hi]-x[lo])

def paired_ci(records,fn):
    clusters=defaultdict(list)
    for r in records:clusters[r['seed']].append(fn(r))
    means=[statistics.mean(v) for v in clusters.values()]
    rng=random.Random(7719)
    samples=[statistics.mean(rng.choices(means,k=len(means))) for _ in range(600)]
    return [percentile(samples,.025),percentile(samples,.975)]

def paired_difference(records,base):
    reference={(r['seed'],r['first']):r for r in base}
    selected=[reference[(r['seed'],r['first'])] for r in records]
    diffs=[{'seed':r['seed'],'difference':int(r['winner']==0)-int(b['winner']==0)} for r,b in zip(records,selected)]
    return {'matched_baseline_games':len(selected),
            'matched_baseline_a_win_rate':statistics.mean(int(r['winner']==0) for r in selected),
            'delta':statistics.mean(r['difference'] for r in diffs),
            'delta_ci':paired_ci(diffs,lambda r:r['difference'])}

def summarize(records):
    n=len(records);a,b=records[0]['chars']
    out={'games':n,'seed_pairs':len(set(r['seed'] for r in records)),
         'chars':[a,b], 'wins_a':sum(r['winner']==0 for r in records),
         'wins_b':sum(r['winner']==1 for r in records),
         'draws':sum(r['winner'] is None for r in records),
         'a_win_ci':paired_ci(records,lambda r:int(r['winner']==0)),
         'first_win_rate':sum(r['winner']==r['first'] for r in records)/n,
         'first_win_ci':paired_ci(records,lambda r:int(r['winner']==r['first'])),
         'a_win_first':statistics.mean(int(r['winner']==0) for r in records if r['first']==0),
         'a_win_second':statistics.mean(int(r['winner']==0) for r in records if r['first']==1),
         'turns_mean':statistics.mean(r['turns'] for r in records),
         'turns_sd':statistics.stdev(r['turns'] for r in records),
         'turns_p10':percentile([r['turns'] for r in records],.1),
         'turns_median':percentile([r['turns'] for r in records],.5),
         'turns_p90':percentile([r['turns'] for r in records],.9),
         'turns_min':min(r['turns'] for r in records),'turns_max':max(r['turns'] for r in records),
         'reasons':dict(Counter(r['reason'] for r in records)),
         'winner_hp_mean':statistics.mean(r['players'][r['winner']]['hp'] for r in records if r['winner'] is not None),
         'max_art_chain':max(r['max_art_chain'] for r in records)}
    bychar=defaultdict(list)
    for r in records:
        for i,p in enumerate(r['players']):bychar[p['name']].append((r,i,p))
    out['players']={}
    for char,items in bychar.items():
        stats_keys=set().union(*(p['stats'].keys() for r,i,p in items))
        stats_mean={k:statistics.mean(p['stats'].get(k,0) for r,i,p in items) for k in sorted(stats_keys)}
        ult=[(r,i,p) for r,i,p in items if p['stats'].get('ult_uses',0)]
        obs=sum(p['stats'].get('observed_end_turns',0) for r,i,p in items)
        attacks=sum(p['stats'].get('attacks',0) for r,i,p in items)
        damage=sum(p['stats'].get('damage_dealt',0) for r,i,p in items)
        out['players'][char]={
            'records':len(items),'stats_mean':stats_mean,
            'ult_access_rate':len(ult)/len(items),
            'first_ult_own_turn_mean':statistics.mean(p['stats']['first_ult_own_turn'] for r,i,p in ult) if ult else None,
            'first_ult_own_turn_median':percentile([p['stats']['first_ult_own_turn'] for r,i,p in ult],.5),
            'ult_users_win_rate':statistics.mean(int(r['winner']==i) for r,i,p in ult) if ult else None,
            'crit_rate':sum(p['stats'].get('critical_attacks',0) for r,i,p in items)/max(1,attacks),
            'zero_damage_rate':sum(p['stats'].get('zero_damage_attacks',0) for r,i,p in items)/max(1,attacks),
            'damage_per_attack':sum(p['stats'].get('damage_attack',0) for r,i,p in items)/max(1,attacks),
            'mystic_damage_share':sum(p['stats'].get('damage_mystic',0) for r,i,p in items)/max(1,damage),
            'act_full_rate':sum(p['stats'].get('act_full_turns',0) for r,i,p in items)/max(1,obs),
            'empty_hand_rate':sum(p['stats'].get('empty_hand_turns',0) for r,i,p in items)/max(1,obs),
            'hand_mean':sum(p['stats'].get('end_hand_sum',0) for r,i,p in items)/max(1,obs),
            'attack_remaining_mean':statistics.mean(p['attack_remaining'] for r,i,p in items),
            'main_remaining_mean':statistics.mean(p['main_remaining'] for r,i,p in items),
            'winner_hp_mean':statistics.mean(p['hp'] for r,i,p in items if r['winner']==i) if any(r['winner']==i for r,i,p in items) else None,
        }
    return out

def make_plan(quick=False):
    factor=.04 if quick else 1
    def count(n):return max(4,int(n*factor))
    plan=[]
    def add(suite,n,config=None,profiles=('balanced','balanced'),pairs=PAIRS):
        for pair in pairs:plan.append({'suite':suite,'pair':pair,'pairs':count(n),'config':asdict(config or Config()),'profiles':profiles})
    add('baseline',1000)
    add('attack_only',400,Config(mode='attack'))
    add('skills_only',400,Config(mode='skills'))
    add('mirror',300,pairs=[(c,c) for c in CHARS])
    for x,y in itertools.product(('aggressive','balanced','defensive'),repeat=2):
        add('policy_'+x+'_'+y,200,profiles=(x,y))
    variants={
        'no_mulligan':Config(mulligan=False),
        'punches_global_turn':Config(punches_own_turn=False),
        'zane_ult_nonstack':Config(zane_stacks=False),
        'timewarp_immediate_ready':Config(timewarp_ready=True),
        'counter_vs_main_mystic':Config(counter_vs_mystic=True),
        'cooldown_zero_ready':Config(cooldown_extra=False),
    }
    for name,config in variants.items():add('variant_'+name,300,config)
    return plan

def flatten(r):
    row={k:r[k] for k in ('suite','seed','first','winner','reason','turns','max_art_chain')}
    row['a'],row['b']=r['chars'];row['profile_a'],row['profile_b']=r['profiles']
    row['winner_name']='draw' if r['winner'] is None else r['chars'][r['winner']]
    for i,p in enumerate(r['players']):
        prefix='a_' if i==0 else 'b_'
        for k,v in p.items():
            if k=='stats':row.update({prefix+'stat_'+s:t for s,t in v.items()})
            elif k!='name':row[prefix+k]=v
    return row

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--quick',action='store_true');args=parser.parse_args()
    target=HERE/('quick_results' if args.quick else 'results');target.mkdir(exist_ok=True)
    plan=make_plan(args.quick)
    (target/'experiment_plan.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
    files=['SYSTEM/rulebook.md','SYSTEM/FAQ.md','SYSTEM/Keyword.md',
           'CARD/CD01_The Unrivaled.md','CARD/CD02_The Unbound.md','CARD/CD03_The Anima.md',
           'SIMULATION/engine.py','SIMULATION/run_experiment.py']
    manifest={'python':platform.python_version(),'platform':platform.platform(),'seed_base':202611120,
              'git_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
              'source_sha256':{f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in files},
              'total_games_planned':sum(p['pairs']*2 for p in plan),
              'warning':'SIMULATED HEURISTIC PLAY; NOT HUMAN PLAYTEST DATA OR EQUILIBRIUM ESTIMATES'}
    started=time.perf_counter();records=[];summary={};all_rows=[]
    for block in plan:
        rows=[]
        for s in range(block['pairs']):
            seed=202611120+s
            for first in (0,1):
                r=Game(*block['pair'],seed,first,tuple(block['profiles']),Config(**block['config'])).run()
                r['suite']=block['suite'];rows.append(r);all_rows.append(flatten(r));records.append(r)
        key=block['suite']+'/'+'-'.join(block['pair'])
        summary[key]=summarize(rows)
        print(f"{key}: n={len(rows)} A={summary[key]['wins_a']/len(rows):.3f} first={summary[key]['first_win_rate']:.3f} turns={summary[key]['turns_mean']:.2f}",flush=True)
    fields=sorted(set().union(*(r.keys() for r in all_rows)))
    for key,item in summary.items():
        suite,pair=key.split('/')
        if suite not in ('baseline','mirror'):
            subset=[r for r in records if r['suite']==suite and '-'.join(r['chars'])==pair]
            reference=[r for r in records if r['suite']=='baseline' and '-'.join(r['chars'])==pair]
            item['matched_comparison']=paired_difference(subset,reference)
    with (target/'games.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(all_rows)
    (target/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
    # Predeclared exemplar selection: median-length wins by each side, plus longest.
    replays=[]
    for pair in PAIRS:
        subset=[r for r in records if r['suite']=='baseline' and tuple(r['chars'])==pair]
        median=statistics.median(r['turns'] for r in subset)
        selected=[]
        for winner in (0,1):
            candidates=[r for r in subset if r['winner']==winner]
            if candidates:selected.append(('median_length_win_'+pair[winner],min(candidates,key=lambda r:(abs(r['turns']-median),r['seed'],r['first']))))
        selected.append(('longest',max(subset,key=lambda r:r['turns'])))
        for selection,r in selected:
            g=Game(*pair,r['seed'],r['first'],trace=True);repeat=g.run()
            assert all(repeat[k]==r[k] for k in repeat), 'Replay did not reproduce'
            replays.append({'selection':selection,'result':repeat,'events':g.trace})
    (target/'replays.json').write_text(json.dumps(replays,ensure_ascii=False,indent=2),encoding='utf8')
    manifest['runtime_seconds']=time.perf_counter()-started
    manifest['games_completed']=len(records)
    (target/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
    print(f"Completed {len(records)} games in {manifest['runtime_seconds']:.1f}s -> {target}",flush=True)

if __name__=='__main__':main()
