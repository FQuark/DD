"""Predeclared version-2 matchup experiment; seed-paired, replayable, bounded bots."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import asdict
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import statistics
import subprocess
import time

from engine import Config, Game

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
BASE_SEED=202611120
ZANE_POLICIES=('rush','charge','adaptive','alternate')
CHARO_POLICIES=('aggressive','balanced','defensive')

def percentile(x,p):
    if not x:return None
    x=sorted(x);i=(len(x)-1)*p;lo=int(i);hi=min(lo+1,len(x)-1)
    return x[lo]+(i-lo)*(x[hi]-x[lo])

def ci(records,fn):
    clusters=defaultdict(list)
    for r in records:clusters[r['seed']].append(fn(r))
    values=[statistics.mean(v) for v in clusters.values()]
    rng=random.Random(8793)
    samples=[statistics.mean(rng.choices(values,k=len(values))) for _ in range(800)]
    return [percentile(samples,.025),percentile(samples,.975)]

def mean(x):return statistics.mean(x) if x else None

def summarize(records):
    n=len(records);out={
        'games':n,'seed_pairs':len({r['seed'] for r in records}),
        'zane_wins':sum(r['winner']==0 for r in records),
        'charo_wins':sum(r['winner']==1 for r in records),
        'draws':sum(r['winner'] is None for r in records),
        'zane_win_rate':statistics.mean(r['winner']==0 for r in records),
        'zane_win_ci':ci(records,lambda r:int(r['winner']==0)),
        'zane_win_first':mean([int(r['winner']==0) for r in records if r['first']==0]),
        'zane_win_second':mean([int(r['winner']==0) for r in records if r['first']==1]),
        'first_win_rate':statistics.mean(r['winner']==r['first'] for r in records),
        'first_win_ci':ci(records,lambda r:int(r['winner']==r['first'])),
        'turns_mean':statistics.mean(r['turns'] for r in records),
        'turns_sd':statistics.stdev(r['turns'] for r in records),
        'turns_p10':percentile([r['turns'] for r in records],.1),
        'turns_median':percentile([r['turns'] for r in records],.5),
        'turns_p90':percentile([r['turns'] for r in records],.9),
        'turns_min':min(r['turns'] for r in records),
        'turns_max':max(r['turns'] for r in records),
        'reasons':dict(Counter(r['reason'] for r in records)),
        'winner_hp_mean':mean([r['players'][r['winner']]['hp'] for r in records if r['winner'] is not None]),
        'players':{},
    }
    for i,name in enumerate(('Zane','Charo')):
        items=[r['players'][i] for r in records]
        keys=sorted(set().union(*(p['stats'].keys() for p in items)))
        means={k:statistics.mean(p['stats'].get(k,0) for p in items) for k in keys}
        ult=[p for p in items if p['stats'].get('ult_uses',0)>0]
        payback=[p for p in items if p['stats'].get('first_payback_own_turn',0)>0]
        attacks=sum(p['stats'].get('attacks',0) for p in items)
        end_turns=sum(p['stats'].get('observed_end_turns',0) for p in items)
        shuffles=sum(p['stats'].get('shuffles',0) for p in items)
        own_turns=sum(p['own_turns'] for p in items)
        rerolls=sum(p['stats'].get('rerolls',0) for p in items)
        out['players'][name]={
            'stats_mean':means,
            'ult_access_rate':len(ult)/n,
            'first_ult_own_turn_mean':mean([p['stats'].get('first_ult_own_turn',0) for p in ult]),
            'first_ult_hp_mean':mean([p['stats'].get('first_ult_hp',0) for p in ult]),
            'payback_access_rate':len(payback)/n,
            'first_payback_own_turn_mean':mean([p['stats'].get('first_payback_own_turn',0) for p in payback]),
            'attack_damage_per_attack':sum(p['stats'].get('damage_attack',0) for p in items)/max(1,attacks),
            'critical_rate':sum(p['stats'].get('critical_attacks',0) for p in items)/max(1,attacks),
            'zero_damage_rate':sum(p['stats'].get('zero_damage_attacks',0) for p in items)/max(1,attacks),
            'empty_hand_end_rate':sum(p['stats'].get('empty_hand_turns',0) for p in items)/max(1,end_turns),
            'act_full_end_rate':sum(p['stats'].get('act_full_turns',0) for p in items)/max(1,end_turns),
            'hand_end_mean':sum(p['stats'].get('end_hand_sum',0) for p in items)/max(1,end_turns),
            'shuffles_per_own_turn':shuffles/max(1,own_turns),
            'reroll_success_rate':sum(p['stats'].get('reroll_success',0) for p in items)/max(1,rerolls),
            'attack_remaining_mean':statistics.mean(p['attack_remaining'] for p in items),
            'main_remaining_mean':statistics.mean(p['main_remaining'] for p in items),
        }
    return out

def make_plan(quick=False):
    multiplier=.025 if quick else 1
    plan=[]
    def add(suite,pairs,zane='adaptive',charo='balanced',config=None,seed_base=BASE_SEED):
        plan.append({'suite':suite,'seed_pairs':max(5,int(pairs*multiplier)),
                     'seed_base':seed_base,'zane_policy':zane,'charo_policy':charo,
                     'config':asdict(config or Config())})
    add('baseline',2000)
    for z,c in itertools.product(ZANE_POLICIES,CHARO_POLICIES):
        add('policy_'+z+'_'+c,300,z,c)
    add('reflect_mystic',1000,config=Config(reflect_mode='mystic'))
    add('reflect_direct',1000,config=Config(reflect_mode='direct'))
    add('forced_skip_no_grit',500,config=Config(forced_skip_grit=False))
    add('timewarp_ready_immediately',500,config=Config(timewarp_ready=True))
    add('swift_requires_unused_quota',500,config=Config(swift_after_quota=False))
    for z in ZANE_POLICIES:
        add('holdout_'+z,500,z,seed_base=BASE_SEED+1000000)
    return plan

def matched_delta(records,base):
    lookup={(r['seed'],r['first']):r for r in base}
    if not all((r['seed'],r['first']) in lookup for r in records):return None
    differences=[];matched=[]
    for r in records:
        b=lookup[(r['seed'],r['first'])];matched.append(int(b['winner']==0))
        differences.append({'seed':r['seed'],'d':int(r['winner']==0)-int(b['winner']==0)})
    return {'baseline_zane_win_rate':statistics.mean(matched),
            'delta':statistics.mean(r['d'] for r in differences),
            'delta_ci':ci(differences,lambda r:r['d'])}

def flat(r):
    row={k:r[k] for k in ('suite','seed','first','winner','reason','turns')}
    row.update(zane_policy=r['policies'][0],charo_policy=r['policies'][1])
    for i,p in enumerate(r['players']):
        prefix=('z_' if i==0 else 'c_')
        for k,v in p.items():
            if k=='stats':row.update({prefix+'stat_'+k2:v2 for k2,v2 in v.items()})
            elif k!='name':row[prefix+k]=v
    return row

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--quick',action='store_true');args=parser.parse_args()
    dest=HERE/('quick_results' if args.quick else 'results');dest.mkdir(exist_ok=True)
    plan=make_plan(args.quick)
    (dest/'experiment_plan.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
    source_files=['CARD/CD01_The Unrivaled_2.md','CARD/CD02_The Unbound_2.md',
                  'SYSTEM/rulebook.md','SYSTEM/Keyword.md','SYSTEM/FAQ.md',
                  'SIMULATION/V2/engine.py','SIMULATION/V2/run_experiment.py','SIMULATION/V2/test_engine.py']
    frozen={name:(ROOT/name).read_bytes() for name in source_files}
    snapshot=dest/'source_snapshot';snapshot.mkdir(exist_ok=True)
    for name,content in frozen.items():
        target=snapshot/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(content)
    manifest={'source_sha256':{name:hashlib.sha256(content).hexdigest() for name,content in frozen.items()},
              'git_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
              'python':platform.python_version(),'seed_base':BASE_SEED,
              'planned_games':sum(p['seed_pairs']*2 for p in plan),
              'bootstrap_iterations':800,'warning':'HEURISTIC COMPUTER SIMULATION, NOT HUMAN PLAYTEST EVIDENCE'}
    all_records=[];summary={};by_suite={};started=time.perf_counter()
    for block in plan:
        records=[]
        for s in range(block['seed_pairs']):
            seed=block['seed_base']+s
            for first in (0,1):
                result=Game(seed,first,block['zane_policy'],block['charo_policy'],Config(**block['config'])).run()
                result['suite']=block['suite'];records.append(result);all_records.append(result)
        by_suite[block['suite']]=records;summary[block['suite']]=summarize(records)
        item=summary[block['suite']]
        print(f"{block['suite']}: games={len(records)} Zane={item['zane_win_rate']:.4f} turns={item['turns_mean']:.2f}",flush=True)
    for name,records in by_suite.items():
        if name!='baseline':summary[name]['matched_baseline']=matched_delta(records,by_suite['baseline'])
    rows=[flat(r) for r in all_records];fields=sorted(set().union(*(r.keys() for r in rows)))
    with (dest/'games.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    (dest/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
    replays=[]
    for suite in ('baseline','policy_rush_balanced','policy_charge_balanced','reflect_mystic'):
        candidates=by_suite[suite];median=statistics.median(r['turns'] for r in candidates)
        selected=[]
        for winner in (0,1):
            pool=[r for r in candidates if r['winner']==winner]
            if pool:selected.append(('median_length_'+('zane_win' if winner==0 else 'charo_win'),min(pool,key=lambda r:(abs(r['turns']-median),r['seed'],r['first']))))
        block=next(b for b in plan if b['suite']==suite)
        for choice,r in selected:
            g=Game(r['seed'],r['first'],block['zane_policy'],block['charo_policy'],Config(**block['config']),trace=True)
            replay_result=g.run()
            assert all(replay_result[k]==r[k] for k in replay_result),'Replay mismatch'
            replays.append({'suite':suite,'selection':choice,'config':block['config'],'result':replay_result,'events':g.trace})
    (dest/'replays.json').write_text(json.dumps(replays,ensure_ascii=False,indent=2),encoding='utf8')
    manifest['games_completed']=len(all_records);manifest['runtime_seconds']=time.perf_counter()-started
    manifest['source_unchanged_during_run']=all((ROOT/name).read_bytes()==content for name,content in frozen.items())
    if not manifest['source_unchanged_during_run']:raise RuntimeError('Source changed during experiment; rerun required')
    (dest/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
    print(f"Done {len(all_records):,} games in {manifest['runtime_seconds']:.1f}s",flush=True)

if __name__=='__main__':main()
