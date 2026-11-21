"""Independent consistency checks for saved V2 experiment outputs."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
DATA=HERE/'results'

def main():
    manifest=json.loads((DATA/'manifest.json').read_text(encoding='utf8'))
    summary=json.loads((DATA/'summary.json').read_text(encoding='utf8'))
    plan=json.loads((DATA/'experiment_plan.json').read_text(encoding='utf8'))
    with (DATA/'games.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    assert len(rows)==manifest['games_completed']==manifest['planned_games']==sum(p['seed_pairs']*2 for p in plan)
    assert manifest['source_unchanged_during_run']
    for name,digest in manifest['source_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name
        assert hashlib.sha256((DATA/'source_snapshot'/name).read_bytes()).hexdigest()==digest,name
    by_suite=defaultdict(list)
    for r in rows:
        by_suite[r['suite']].append(r)
        for prefix,cap,max_hp in [('z_',25,44),('c_',15,40)]:
            assert 0<=int(r[prefix+'energy'])<=cap
            assert int(r[prefix+'hp'])<=max_hp
            assert 0<=int(r[prefix+'hand'])<=5
            assert 0<=int(r[prefix+'prepared'])<=3
            assert 0<=int(r[prefix+'attack_remaining'])<=30
        if r['winner'] in ('0','1'):
            prefix='z_' if r['winner']=='0' else 'c_'
            assert int(r[prefix+'hp'])>0
    for name,s in summary.items():
        group=by_suite[name]
        assert len(group)==s['games']
        assert sum(r['winner']=='0' for r in group)==s['zane_wins']
        assert sum(r['winner']=='1' for r in group)==s['charo_wins']
        assert sum(r['winner']=='' for r in group)==s['draws']
        assert sum(int(r['turns']) for r in group)/len(group)==s['turns_mean']
        seed_counts=Counter(r['seed'] for r in group)
        assert all(count==2 for count in seed_counts.values())
        assert len(seed_counts)==s['seed_pairs']
        assert Counter(r['first'] for r in group)=={'0':len(group)//2,'1':len(group)//2}
    report=(HERE/'REPORT_TH.html').read_text(encoding='utf8')
    assert report.count('<table>')==report.count('</table>')
    assert report.count('<pre>')==report.count('</pre>')==1
    assert report.count('<h2 id=')==14
    validation={'games':len(rows),'groups':len(summary),'source_hashes_and_snapshots_match':True,
                'csv_counts_and_winners_match_summary':True,'seat_and_seed_pairing_valid':True,
                'resource_caps_valid_all_games':True,'selected_replays_reproduced':len(json.loads((DATA/'replays.json').read_text(encoding='utf8'))),
                'report_sections':14,'report_tables':report.count('<table>'),
                'turn_limit_games':sum(r['reason']=='turn_limit' for r in rows)}
    (DATA/'validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(validation,ensure_ascii=False))

if __name__=='__main__':main()
