"""Produce Thai Markdown/HTML report and standard matplotlib figures from saved results."""
from __future__ import annotations
import csv
import html
import json
from pathlib import Path
import re
import statistics
from engine import COMMON, SPECIAL, SKILLS

HERE=Path(__file__).resolve().parent
DATA=HERE/'results'
SUMMARY=json.loads((DATA/'summary.json').read_text(encoding='utf8'))
MANIFEST=json.loads((DATA/'manifest.json').read_text(encoding='utf8'))
REPLAYS=json.loads((DATA/'replays.json').read_text(encoding='utf8'))
PAIRS=['Zane-Charo','Zane-Sui','Charo-Sui']

def pct(v):return f'{v*100:.2f}%'
def num(v):return '—' if v is None else f'{v:.2f}'
def ci(v):return f'{pct(v[0])}–{pct(v[1])}'
def pp(v):return f'{v*100:+.1f}'
lines=[]
def add(s=''):
    lines.append(s)
    if s.startswith('#'):lines.append('')
def table(headers,rows):
    add('| '+' | '.join(headers)+' |');add('| '+' | '.join(['---']*len(headers))+' |')
    for row in rows:add('| '+' | '.join(str(x) for x in row)+' |')
    add()

def figures():
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:return
    plt.rcParams.update({'font.size':10,'figure.dpi':150})
    fig,axs=plt.subplots(1,3,figsize=(12,4.2))
    for ax,pair in zip(axs,PAIRS):
        s=SUMMARY['baseline/'+pair];a,b=pair.split('-');p=s['wins_a']/s['games']
        ax.bar([a,b],[p,1-p],color=['#2563eb','#0d9488'],width=.55)
        ax.errorbar([0],[p],yerr=[[p-s['a_win_ci'][0]],[s['a_win_ci'][1]-p]],fmt='none',ecolor='#172554',capsize=5)
        ax.axhline(.5,color='#64748b',ls='--',lw=1);ax.set_ylim(0,1)
        ax.set_title(pair+f"\nn={s['games']:,}; paired seeds")
        for i,v in enumerate([p,1-p]):ax.text(i,v+.025,pct(v),ha='center')
    axs[0].set_ylabel('Simulated win fraction')
    fig.suptitle('CD01–CD03: fixed heuristic policies, not human win rates',fontsize=13)
    fig.tight_layout();fig.savefig(DATA/'matchups.png',bbox_inches='tight');plt.close(fig)
    with (DATA/'games.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    fig,axs=plt.subplots(1,2,figsize=(12,4.5))
    for pair in PAIRS:
        a,b=pair.split('-');vals=[int(r['turns']) for r in rows if r['suite']=='baseline' and r['a']==a and r['b']==b]
        axs[0].hist(vals,bins=range(min(vals),max(vals)+2),histtype='step',density=True,label=pair,lw=1.7)
    axs[0].set_xlabel('Alternating player turns (not rounds or minutes)');axs[0].set_ylabel('Fraction per turn');axs[0].legend()
    labels=['Attack only','Skills + hand economy','Full starter']
    for j,pair in enumerate(PAIRS):
        vals=[SUMMARY[s+'/'+pair]['wins_a']/SUMMARY[s+'/'+pair]['games'] for s in ['attack_only','skills_only','baseline']]
        axs[1].plot(labels,vals,'o-',label=pair)
    axs[1].axhline(.5,color='#64748b',ls='--',lw=1);axs[1].set_ylim(0,1);axs[1].set_ylabel('First-named character win fraction');axs[1].legend()
    fig.suptitle('Tempo and diagnostic controls: different rulesets, not causal decomposition')
    fig.tight_layout();fig.savefig(DATA/'tempo_controls.png',bbox_inches='tight');plt.close(fig)

def replay_markdown():
    out=['# Selected simulated replays','',
         'เลือกตามกฎที่ประกาศใน runner: เกมที่ความยาวใกล้มัธยฐานที่สุดและแต่ละฝ่ายชนะ กับเกมยาวที่สุดของแต่ละคู่ ไม่ใช่สุ่มตัวอย่างที่แทนทุกเกมได้','',
         'ตารางนี้สรุปต่อ global turn; JSON เก็บเหตุการณ์ละเอียด ต้นมือ คูลดาวน์ การ Prepare และการตอบโต้ครบตามขอบเขตของบอต','']
    for k,rep in enumerate(REPLAYS,1):
        r=rep['result'];a,b=r['chars'];out += [f"## Replay {k}: {a} vs {b} — {rep['selection']}",'',
            f"Seed {r['seed']}; เริ่มก่อน {r['chars'][r['first']]}; ผู้ชนะ {r['chars'][r['winner']] if r['winner'] is not None else 'เสมอ'}; จบเทิร์น {r['turns']}",'',
            '| เทิร์น | ฝ่ายเล่น | การกระทำและการตอบโต้ | ดาเมจตามลำดับ | HP ท้ายเทิร์น '+a+' / '+b+' | Energy |',
            '| --- | --- | --- | --- | --- | --- |']
        groups={}
        for e in rep['events']:groups.setdefault(e['turn'],[]).append(e)
        hp=[40,40];energy=[0,0]
        for turn,events in groups.items():
            if turn==0:continue
            start=next((e for e in events if e['event']=='turn_start'),None)
            if not start:continue
            actions=[];damage=[]
            for e in events:
                typ=e['event']
                if typ in ('skill','art'):actions.append(r['chars'][e['player']]+': '+e['card']+(' [หมอบ]' if e.get('source')=='prepared' else ''))
                elif typ=='negate':actions.append('ยกเลิก '+e['target'])
                elif typ=='check':actions.append('เปิด '+','.join(e['cards'])+' → '+e['chosen'])
                elif typ=='damage':damage.append(r['chars'][e['source']]+'→'+r['chars'][e['target']]+f" {e['amount']} ({e['kind']})");hp[e['target']]=e['hp']
                elif typ=='turn_end':hp=e['hp'];energy=e['energy']
            if turn==r['turns']:hp=[p['hp'] for p in r['players']];energy=[p['energy'] for p in r['players']]
            out.append(f"| {turn} | {r['chars'][start['player']]} | {'; '.join(actions) or 'เตรียมตัว/ผ่าน'} | {'; '.join(damage) or '—'} | {hp[0]} / {hp[1]} | {energy[0]} / {energy[1]} |")
        out += ['','หมายเหตุ: HP อาจติดลบจาก overkill; ดาเมจและ Energy ใช้ค่าหลังลดทอนก่อนจำกัดด้วย HP ที่เหลือ','']
    (HERE/'REPLAYS_TH.md').write_text('\n'.join(out),encoding='utf8')

def report():
    add('# Destined Duel — รายงานจำลอง CD01–CD03 ก่อน Playtest สัปดาห์ที่ 1')
    add();add('วันที่จัดทำ: 12 พฤศจิกายน 2026 · ข้อมูลต้นทาง: ไฟล์ใน workspace ปัจจุบัน · Python '+MANIFEST['python'])
    add();add('**สถานะหลักฐาน: ผลจากโปรแกรมจำลองที่ใช้บอตตัดสินใจตามกฎที่กำหนด ไม่ใช่ผล Playtest ของมนุษย์ ไม่ใช่การเล่นที่พิสูจน์ว่าเหมาะที่สุด และไม่ใช่ข้อสรุปว่าเกมสนุกหรือสมดุลแล้ว**')
    add();add('## 1. ข้อค้นพบสำคัญ')
    for pair in PAIRS:
        s=SUMMARY['baseline/'+pair];a,b=s['chars']
        add(f"- {a} ชนะ {b} **{pct(s['wins_a']/s['games'])}** ใน {s['games']:,} เกมหลัก; ช่วง bootstrap 95% จากคู่ seed {ci(s['a_win_ci'])}; ความยาวเฉลี่ย {num(s['turns_mean'])} เทิร์นสลับฝ่าย")
    add('- ตัวเลขข้างต้นเป็นค่าของ **เด็ค + กติกาที่ตีความ + นโยบายบอต** ร่วมกัน ความคลาดเคลื่อนจากโมเดลอาจใหญ่กว่าช่วงความเชื่อมั่นทางสถิติหลายเท่า')
    add('- ระบบสุ่ม Attack มีค่าคาดหมายต่างกันตั้งแต่ต้น: Zane 4.9, Charo 3.8, Sui 3.2 ดาเมจต่อการโจมตีก่อนสกิลและอาร์ต จึงไม่ควรตีความความได้เปรียบทั้งหมดว่าเกิดจากการตัดสินใจระหว่างเล่น')
    zs=SUMMARY['baseline/Zane-Sui']['players']
    add(f"- ในคู่ Zane–Sui: Zane เคยเปิดUltเพียง {pct(zs['Zane']['ult_access_rate'])} ของเกม แต่ยังมีอัตราชนะ84.00%; Sui เปิดUlt {pct(zs['Sui']['ult_access_rate'])} เริ่มเฉลี่ย own turn {num(zs['Sui']['first_ult_own_turn_mean'])} จึงควรตรวจพื้นดาเมจและคุณค่าทรัพยากรควบคู่กับUltimate ข้อมูลนี้เป็นคำบรรยายร่วม ไม่ใช่การทดลองพิสูจน์เหตุ")
    add('- ใช้ผลนี้เลือกคำถามไปทดสอบจริง โดยเฉพาะความรู้สึกเมื่อเจอ Zane, การใช้ Counter ก่อนรู้ผล Attack, การเข้าถึง Ultimate และความเข้าใจเรื่องคูลดาวน์')
    add();add('## 2. ขอบเขตและสิ่งที่ตรึงไว้')
    table(['หัวข้อ','ค่าที่ใช้'],[
        ['เด็ค','CD01 Zane, CD02 Charo, CD03 Sui ตามรายการการ์ดปัจจุบัน'],
        ['Main Deck','ชื่ออาร์ตประจำตัว 3 + สามัญ 7; อย่างละ 3 รวม 30'],
        ['Attack Deck','Normal 28 + Critical 12; ไม่มี Special'],
        ['สนามเริ่มเกม','Duelist 1, Skill 3, Ultimate 1, Basic POW 1, Basic DEF 1'],
        ['HP / Energy','HP40; Energy0; เพดานเท่าคอสต์ Ultimate 20 / 15 / 20'],
        ['ค่าเริ่มต้นหลัง Perk','Zane POW6 DEF3 CP4 HC1 EG0; Charo POW5 DEF3 CP6 HC1 EG0; Sui POW5 DEF3 CP4 HC1 EG2'],
        ['มือ / Act','มือไม่เกิน5; Actไม่เกิน3; ไม่มีการคืนหรือทิ้งการ์ดที่หมอบเพื่อเปิดช่องฟรี'],
        ['ฝ่ายเริ่มก่อน','ข้ามการโจมตีเทิร์นแรก แต่ยัง Draw ตามกติกา'],
        ['ฝ่ายเริ่มหลัง','ข้าม Draw เทิร์นแรกของตัวเอง แต่โจมตีได้'],
        ['ไม่รวม','ร่าง Zane/Grit, Raise/Fold, ตัวละคร CD04+, การ์ด EP01 และการปรับบาลานซ์ใหม่'],
    ])
    add('ไม่มีการเปลี่ยนข้อความต้นฉบับของกติกาหรือการ์ด ตัวจำลองเป็นการถอดความแบบระบุสมมติฐาน ดู SHA-256 ใน `results/manifest.json` และรายละเอียดอ้างอิงใน `rules_audit.md`')
    add('โค้ดถอดความการ์ดด้วยมือ ไม่ได้อ่านและแปลข้อความภาษาไทยเป็นกลไกโดยอัตโนมัติ หากแก้กติกาหรือการ์ดในอนาคตต้องปรับengineและเทสให้ตรงก่อนรันใหม่ การมีhashตรงเพียงอย่างเดียวไม่ได้ยืนยันว่าถอดความถูกต้อง')
    add();add('## 3. แผนทดลองและจำนวนเกม')
    totals={}
    for key,s in SUMMARY.items():
        suite=key.split('/')[0];group='policy_matrix' if suite.startswith('policy_') else suite
        totals[group]=totals.get(group,0)+s['games']
    table(['ชุดทดลอง','เกมรวม','หน้าที่'],[[k,f'{v:,}',{
        'baseline':'ครบเด็ค balanced ทั้งสองฝ่าย 1,000 seed pairs ต่อคู่',
        'attack_only':'เฉพาะโจมตีและ Passive; ไม่มี Skill/Ultimate/Art/Main economy',
        'skills_only':'มี Skill/Ultimate และ Main hand economy ตามจริง; ปิดการเล่นและหมอบ Art',
        'mirror':'ตัวเดียวกันพบตัวเอง ตรวจความไวต่อฝ่ายเริ่มก่อนและสำเนาเด็ค',
        'policy_matrix':'3×3 นโยบาย รวมรูปแบบไม่เหมือนกันสองฝ่าย',
    }.get(k,'เปลี่ยนสมมติฐานทีละข้อ เทียบ baseline บน seed ชุดเดียวกัน')] for k,v in totals.items()])
    add(f"**รวม {MANIFEST['games_completed']:,} เกม**; baseline 6,000 เกมเป็นชุดหลัก ห้ามนำทุกชุดมารวมแล้วเรียกเป็นอัตราชนะเดียว เพราะเงื่อนไขต่างกัน")
    add();add('แต่ละ seed รันสองครั้งโดยสลับฝ่ายเริ่มก่อน ใช้สตรีมสุ่มแยกต่อ Duelist; mirror ใช้สตรีมคนละชุดต่อสำเนา เปลี่ยนกติกาหรือนโยบายแล้วใช้ seed ซ้ำเพื่อเทียบผลแบบจับคู่ แต่การสับที่เกิดต่างกันอาจทำให้ลำดับจั่วภายหลังแยกจากกันได้')
    add('ช่วงความเชื่อมั่นใช้ percentile bootstrap 600 ครั้ง โดยสุ่มเป็นกลุ่ม seed-pair ไม่สุ่มเกมที่สลับฝ่ายเริ่มก่อนเป็นข้อมูลอิสระสองชุด ช่วงนี้อธิบายความไม่แน่นอนจากการสุ่มภายใต้โมเดลเท่านั้น การทดลองย่อยจำนวนมากไม่ได้ปรับ multiple comparisons จึงใช้เป็นการสำรวจ ไม่ใช่ข้อยืนยันเชิงสถิติทุกข้อ')
    add();add('## 4. สมมติฐานกติกาที่มีผลต่อผลลัพธ์')
    table(['ประเด็น','Baseline','ทดสอบทางเลือกหรือข้อจำกัด'],[
        ['Counter ไม่มี Event บนข้อความ','ใช้ที่ Call ก่อน Check เท่านั้น','ทดสอบเพิ่ม Super Reflect ตอบ Sui Skill/Ultimate ที่สร้าง Mystic ใน Main'],
        ['Cooldown','CD1 ต้องรอ 2 own Refresh; CD2 รอ3 จึง Ready','ทดสอบ CDถึง0แล้ว Readyทันทีเป็นกติกาทางเลือก'],
        ['Time Warp','ลดเลข CD ของ Skill เท่านั้น; ไม่ Readyทันที; ไม่ลด Ult','ทดสอบ Readyทันทีหากลดถึง0'],
        ['Consecutive Punches','เทิร์นที่แล้ว = เทิร์นตัวเองครั้งก่อน','ทดสอบเทิร์นสลับฝ่ายก่อนหน้า ซึ่งจะแทบไม่ได้โบนัสเพิ่ม'],
        ['Zane Ultimate','เปิดซ้ำแล้ว POW/DEF ถาวรสะสมได้','ทดสอบไม่สะสมซ้ำ'],
        ['Mulligan','เปลี่ยนการ์ดตาม heuristic เดียวกันทุกฝ่าย','ทดสอบไม่ Mulligan'],
        ['Bloom timing','ประกาศโจมตี → ป้องกันใน Call → MysticจากBloom → Check','เป็นการกำหนดลำดับที่ต้นฉบับยังไม่ล็อกละเอียด; ไม่ใช่ general trigger queue'],
        ['Shield','ลดเหตุการณ์ดาเมจที่ตรงประเภทครั้งถัดไป; genericอาจถูกBloomใช้ก่อน','หากยังไม่มีดาเมจก่อน Shield เลย จะไม่กิน Shield จากการโจมตีนั้น'],
        ['Fatigue/HP พร้อมกัน','จบ Battle ก่อนเช็ก Attack exhaustion; ทั้งสองแพ้พร้อมกันให้เสมอ','รายงานจำนวนที่เกิดจริง; มี unit test กรณีนี้'],
        ['เลือดติดลบ/ดาเมจเกินเลือด','คิดดาเมจหลังลดทอนเต็มจำนวน รวม overkill','จึงอาจเห็น HPติดลบและดาเมจรวมเกิน40; ไม่ใช่ HPที่เสียจริงแบบ clamp'],
        ['โจมตี/จำนวนครั้ง','บอตโจมตีทุกเทิร์นที่ทำได้ ไม่เกิน1ครั้ง','ไม่ทดสอบกลยุทธ์งดโจมตี/ยื้อเพื่อ Fatigue'],
    ])
    add('FAQ กำหนดว่า Mystic ไม่ให้ Energy แก่ผู้รับ แต่ Passive ของ Sui เมื่อ Duelist สร้างความเสียหายยังได้ +1 จาก Roots/Ultimate/Bloom; Whispering Briars เป็น Art จึงได้เฉพาะ Energy1 ที่ระบุบนการ์ด')
    add();add('## 5. บอตตัดสินใจอย่างไร')
    add('นโยบายทั้งสามแบบเป็น heuristic ระยะสั้น ใช้คะแนนประมาณหน่วย HP เลือก Skill หรือ Art ที่มีคะแนนสูงสุด แล้วคำนวณใหม่หลังทำแต่ละอย่าง ไม่มี minimax, MCTS, การฝึก reinforcement learning หรือการค้นหาเกมอนาคตหลายเทิร์น')
    table(['ส่วน','การทำงานจริง'],[
        ['ข้อมูล','ทราบตัวละคร/สนาม/HP/Energy/การ์ดที่ใช้แล้ว/จำนวนคริที่เหลือ และ top ที่ถูกเปิดเผย; ไม่อ่านลำดับไพ่คว่ำเพื่อเลือกคำสั่ง'],
        ['Main','เลือกทั้ง Skill และ Art ได้ตามโควตา; การกระทำที่คะแนนสูงกว่าจะเกิดก่อน จึงมีผลต่อ synergy'],
        ['โจมตี','โจมตีเสมอ; เมื่อ HCหลายใบเลือกชนิดที่ดาเมจหลังป้องกันสูงกว่า หากเท่ากันเลือก Critical'],
        ['ป้องกัน','ก่อนเปิด Attack เลือก Counter หรือ Art ที่ลดดาเมจคาดหมายได้คุ้มสุด; ไม่รู้ว่าจะเปิดเจอคริหรือไม่'],
        ['Negation','ตอบ Art ฝ่ายตรงข้ามเมื่อคะแนนประโยชน์เกิน threshold และจ่ายทิ้งไพ่ได้'],
        ['Prepare','หมอบ Instant ตามมูลค่า heuristic จนเต็ม3; ไม่สำรองการ์ดในมือเพราะคาดการณ์หลายเทิร์น'],
        ['Chain','รองรับ Art และตอบด้วย Negation ตามนโยบาย; ไม่สำรวจทุก response sequence ที่กติกาอนุญาต'],
        ['Aggressive / Balanced / Defensive','น้ำหนักรักษา HP .70 / 1.00 / 1.40; หาก HP≤10 คูณ1.55; เกณฑ์ Negation ต่างกันบางส่วน'],
        ['คะแนน Energy','Zane .24, Charo .20, Sui .28 ต่อ Energyที่รับได้จริงก่อนเต็ม'],
    ])
    add('ชื่อ Aggressive/Defensive แสดงการเปลี่ยนน้ำหนักในบอตเท่านั้น ไม่ใช่ผู้เล่นมนุษย์สามสไตล์หรือสามระดับฝีมือ รายละเอียดสูตรอยู่ใน `methodology.md` และ `engine.py`')
    add();add('## 6. ผลคู่หลักและฝ่ายเริ่มก่อน')
    table(['คู่','ชนะฝ่ายแรก','ชนะฝ่ายสอง','เสมอ','95% CI ฝ่ายแรก','เริ่มก่อนชนะ'],[
        [p,s['wins_a'],s['wins_b'],s['draws'],ci(s['a_win_ci']),pct(s['first_win_rate'])]
        for p in PAIRS for s in [SUMMARY['baseline/'+p]]])
    table(['คู่','ฝ่ายชื่อแรก เมื่อเริ่มก่อน','ฝ่ายชื่อแรก เมื่อเริ่มหลัง','CI อัตราชนะของผู้เริ่มก่อน','HP ผู้ชนะเฉลี่ย'],[
        [p,pct(s['a_win_first']),pct(s['a_win_second']),ci(s['first_win_ci']),num(s['winner_hp_mean'])]
        for p in PAIRS for s in [SUMMARY['baseline/'+p]]])
    add('อัตราเริ่มก่อนชนะใกล้50% ไม่ได้พิสูจน์ว่ากติกาชดเชยสมดุลแล้ว ต้องดูทั้งคู่ตัวละคร mirror และประสบการณ์มนุษย์ ไม่ควรรวม matchups ที่ฝ่ายหนึ่งเหนือกว่าแล้วสรุปเรื่องลำดับเริ่มจากตัวเลขรวมอย่างเดียว')
    add();add('![Simulated matchup win rates](results/matchups.png)')
    add();add('## 7. ความยาวเกมและวิธีจบ')
    table(['คู่','เฉลี่ย±SD เทิร์น','P10 / มัธยฐาน / P90','ต่ำสุด–สูงสุด','HP death','Fatigue','เสมอ/Limit'],[
        [p,f"{num(s['turns_mean'])} ± {num(s['turns_sd'])}",f"{s['turns_p10']:g} / {s['turns_median']:g} / {s['turns_p90']:g}",f"{s['turns_min']}–{s['turns_max']}",s['reasons'].get('hp',0),s['reasons'].get('fatigue',0),s['draws']]
        for p in PAIRS for s in [SUMMARY['baseline/'+p]]])
    add('1 เทิร์น = เทิร์นของผู้เล่นหนึ่งคน รวมเทิร์นสุดท้ายที่เกมอาจจบตั้งแต่Main ไม่ใช่หนึ่งรอบที่ทั้งสองคนได้เล่น ความยาวนี้แปลงเป็นนาทีไม่ได้ เพราะโปรแกรมไม่มีเวลาคิด เวลาอธิบาย หรือการหยุดถามกติกา')
    add('Fatigue ที่ไม่เกิดหรือเกิดน้อยภายใต้บอตโจมตีทุกเทิร์น ไม่ได้แปลว่าไม่มีความเสี่ยงในเด็คป้องกันหรือกลยุทธ์ยื้อที่ยังไม่ได้จำลอง')
    add();add('![Tempo and controls](results/tempo_controls.png)')
    add();add('## 8. ทรัพยากร ดาเมจ และ Ultimate แยกแต่ละคู่')
    for pair in PAIRS:
        s=SUMMARY['baseline/'+pair];add('### '+pair);add()
        table(['ตัวละคร','โจมตี/เกม','ดาเมจต่อโจมตี','คริ/โจมตี','โจมตีดาเมจ0','สัดส่วนMystic','Attackเหลือเฉลี่ย'],[
            [c,num(p['stats_mean'].get('attacks',0)),num(p['damage_per_attack']),pct(p['crit_rate']),pct(p['zero_damage_rate']),pct(p['mystic_damage_share']),num(p['attack_remaining_mean'])]
            for c,p in s['players'].items()])
        table(['ตัวละคร','มีโอกาสใช้Ult','Ult/เกม','Ultแรก own turnเฉลี่ย','Energyล้น/เกม','ทริกเกอร์จั่วPassive/เกม','ทริกเกอร์ให้EnergyPassive/เกม'],[
            [c,pct(p['ult_access_rate']),num(p['stats_mean'].get('ult_uses',0)),num(p['first_ult_own_turn_mean']),num(p['stats_mean'].get('energy_overflow',0)),num(p['stats_mean'].get('passive_draws',0)),num(p['stats_mean'].get('passive_energy',0))]
            for c,p in s['players'].items()])
        table(['ตัวละคร','มือท้ายเทิร์นเฉลี่ย','ท้ายเทิร์นมือว่าง','Actเต็ม','การ์ดเข้าแล้วล้นมือ/เกม','Prepare/เกม','ArtถูกNegate/เกม'],[
            [c,num(p['hand_mean']),pct(p['empty_hand_rate']),pct(p['act_full_rate']),num(p['stats_mean'].get('hand_overflow',0)),num(p['stats_mean'].get('prepared',0)),num(p['stats_mean'].get('arts_negated',0))]
            for c,p in s['players'].items()])
        table(['ตัวละคร','เฉลี่ยค่าสูงสุดดาเมจ/own turn/เกม','ฮีล/เกม','Shieldลดดาเมจโจมตี/เกม','ทิ้งเป็นคอสต์/เกม','Tribute/เกม','Attackที่Check/เกม'],[
            [c,*[num(p['stats_mean'].get(k,0)) for k in ('max_own_turn_damage','healed','shield_prevented','discard_cost','tributes','attack_cards_checked')]]
            for c,p in s['players'].items()])
    add('อัตรามือว่าง/Actเต็มวัดเฉพาะ own turn ที่มีการบันทึกท้ายเทิร์นสำเร็จ ไม่รวมเทิร์นที่เกมจบ ส่วน “มีโอกาสใช้Ult” หมายถึงเคยเปิดใช้จริงอย่างน้อยหนึ่งครั้ง อาจมี Energyเต็มแต่บอตเลือก Skillอื่นได้')
    add('Energyล้น = จำนวนที่การฟื้นฟูพยายามเพิ่มแต่เกินเพดาน ไม่ได้แปลว่าผู้เล่นทำผิดหรือควรเพิ่มเพดานทันที ดาเมจต่อโจมตีรวมการโจมตีดาเมจ0 แต่ไม่รวม Mystic แยกต่างหากจากสกิลและอาร์ต')
    add('ทริกเกอร์Passiveเป็นจำนวนครั้งที่ทำงาน ไม่ใช่การ์ดที่เข้ามือสำเร็จหรือEnergyสุทธิหลังหักเพดาน: จั่วอาจล้นมือ/กองหมด และEnergyอาจเต็มอยู่แล้ว ส่วนShieldลดดาเมจนับเฉพาะการโจมตี ไม่รวมMysticที่generic Shieldป้องกัน')
    add();add('## 9. การใช้การ์ดและสกิล')
    add('ตัวเลขเป็นจำนวนครั้งต่อเกมภายใต้บอตนี้ ใช้น้อยอาจเกิดจากนโยบายเลือกการ์ด การ์ดจั่วไม่ถึง ข้อจำกัดโควตา หรือความยาวเกม ไม่ใช่ข้อพิสูจน์ว่าการ์ดอ่อน และห้ามเทียบ win rate เฉพาะเกมที่เปิดใช้ Ult แล้วสรุปผลเชิงเหตุ เพราะผู้รอดนานย่อมมีโอกาสเปิด Ult มากกว่า')
    for char in ('Zane','Charo','Sui'):
        entries=[s['players'][char] for key,s in SUMMARY.items() if key.startswith('baseline/') and char in s['players']]
        keys=['skill:'+name for name,cd in SKILLS[char]]+['art:'+name for name in SPECIAL[char]+COMMON]
        rows=[]
        for key in keys:
            if key.startswith(('skill:','art:')):
                value=statistics.mean(p['stats_mean'].get(key,0) for p in entries)
                rows.append([key.split(':',1)[0],key.split(':',1)[1],num(value)])
        add('### '+char);add();table(['ประเภท','ชื่อ','ใช้เฉลี่ย/เกม รวมคู่หลักเท่ากัน'],rows)
    add();add('## 10. ผลควบคุม: แกนโจมตี → เพิ่มสกิล → ครบเด็ค')
    table(['คู่','Attack only ชื่อแรกชนะ','Skills+hand ชื่อแรกชนะ','Full starter ชื่อแรกชนะ','ความยาวเฉลี่ยทั้ง3แบบ'],[
        [p,*[pct(SUMMARY[k+'/'+p]['wins_a']/SUMMARY[k+'/'+p]['games']) for k in ('attack_only','skills_only','baseline')],
         ' / '.join(num(SUMMARY[k+'/'+p]['turns_mean']) for k in ('attack_only','skills_only','baseline'))] for p in PAIRS])
    add('ชุดควบคุมไม่ได้เป็นการประเมิน “ความสนุก” และผลต่างไม่ใช่มูลค่าของ Skill/Art แบบบวกแยกชิ้นได้ เพราะการตัดสินใจ Energy การ์ดในมือ และความยาวเกมเปลี่ยนตามกัน Skills-only ยังคงจั่ว Main และทิ้งเพื่อ Calm the Breath ได้ แต่เล่น Art ไม่ได้; Attack-only ไม่มี Main economy')
    add();add('## 11. ตรวจคู่ตัวละครเดียวกัน')
    table(['Mirror','เกม','สำเนาฝ่ายAชนะ','เริ่มก่อนชนะ','CI เริ่มก่อน','เทิร์นเฉลี่ย'],[
        [p,s['games'],pct(s['wins_a']/s['games']),pct(s['first_win_rate']),ci(s['first_win_ci']),num(s['turns_mean'])]
        for p in ('Zane-Zane','Charo-Charo','Sui-Sui') for s in [SUMMARY['mirror/'+p]]])
    add('Mirror เป็น sanity check ของสตรีมสุ่มและการชดเชยลำดับเริ่มในนโยบายเดียวกัน ไม่ใช่การพิสูจน์ความสมมาตรของทุกนโยบายหรือทุกเด็ค สำเนาฝ่ายAและBมีสตรีมสุ่มคนละชุด')
    add();add('## 12. ความไวต่อนโยบายบอต')
    for pair in PAIRS:
        add('### '+pair+' — อัตราชนะของตัวละครชื่อแรก');add()
        table(['นโยบายชื่อแรก \\ ชื่อหลัง','Aggressive','Balanced','Defensive'],[
            [a,*[pct(SUMMARY['policy_'+a+'_'+b+'/'+pair]['wins_a']/SUMMARY['policy_'+a+'_'+b+'/'+pair]['games']) for b in ('aggressive','balanced','defensive')]] for a in ('aggressive','balanced','defensive')])
    add('แต่ละช่อง400เกมจาก200seed-pairs ใช้seedช่วงเดียวกัน ไม่ใช่400ผู้เล่นอิสระ ตารางนี้สำรวจเพียงพื้นที่นโยบายแคบ ๆ การไม่เปลี่ยนอันดับในตารางไม่ได้พิสูจน์ว่ากลยุทธ์อื่นพลิกผลไม่ได้')
    add();add('## 13. ความไวต่อคำตัดสินกติกา')
    label={'no_mulligan':'ไม่ Mulligan','punches_global_turn':'Punchesอิงglobal turn','zane_ult_nonstack':'Zane Ultไม่สะสม','timewarp_immediate_ready':'Time Warp Readyทันที','counter_vs_main_mystic':'CounterกันMain Mysticได้','cooldown_zero_ready':'CDถึง0แล้วReadyทันที'}
    for pair in PAIRS:
        add('### '+pair);add()
        rows=[]
        for variant,name in label.items():
            s=SUMMARY['variant_'+variant+'/'+pair];m=s['matched_comparison']
            rows.append([name,pct(m['matched_baseline_a_win_rate']),pct(s['wins_a']/s['games']),pp(m['delta']),f"{pp(m['delta_ci'][0])} ถึง {pp(m['delta_ci'][1])}",num(s['turns_mean'])])
        table(['ทางเลือก','Baseline seedเดียวกัน','ทางเลือก ชื่อแรกชนะ','ผลต่างจุดเปอร์เซ็นต์','95% CI ผลต่าง','เทิร์นเฉลี่ย'],rows)
    add('ทุกแถวใช้600เกมและเทียบกับbaseline600เกมแรกบนseed/ฝ่ายเริ่มเดียวกัน จึงห้ามหักลบกับbaseline2,000เกมในตารางหลักโดยตรง เปลี่ยนทีละตัวแปร ผลรวมของหลายตัวแปรอาจมี interaction ที่รายงานนี้ยังไม่ได้รัน')
    add('CDถึง0แล้วReadyทันทีเป็นการเปลี่ยนกติกาที่ข้อความปัจจุบันระบุไว้ชัด ใช้เป็น stress test ว่าความเข้าใจผิดนี้มีผลมากแค่ไหน ไม่ใช่ทางตีความที่เท่าเทียมกับ baseline')
    add();add('## 14. อ่านผลเป็นรายคู่สำหรับการเทสจริง')
    add('### Zane vs Charo');add()
    add('Zane มีพื้นดาเมจ Normalสูงกว่า ขณะที่ Charo แปรปรวนและพึ่งคริมากกว่า Breeze Steps ลดเฉพาะ Normal ส่วน Tactical Retreat ลดเฉพาะCritical การตัดสินใจก่อน Check จึงควรสร้างความเสี่ยงที่ผู้เล่นรับรู้ได้ ต้องสังเกตว่าผู้เล่นรู้สึกว่า “อ่านและเลือกได้” หรือ “เดาสุ่มแล้วเสียการ์ด”')
    add('เมื่อ Charo ใช้ Calm the Breath โอกาสคริสูงขึ้น แต่ต้องทิ้งการ์ดและใช้Attackสองใบ การได้จั่วเมื่อคริเป็นการชดเชยบางส่วน ไม่ใช่การ์ดฟรีเสมอไป ตรวจว่ามีโอกาสเลือกใช้จริงหรือบอต/ผู้เล่นมักไปใช้ Retrieving Arrows จนตัวเลือกอื่นถูกกลบ')
    add('### Zane vs Sui');add()
    add('Sui ต้องชดเชยดาเมจโจมตีฐานที่ต่ำกว่าด้วย Mystic และรอบ Ultimate ถ้า Zane ใช้Ultเพิ่มDEF การเพิ่มเกราะไม่หยุดMystic แต่ลดส่วนดาเมจโจมตีของSuiได้ Counter timing มีผลต่อการรับMystic จึงควรล็อกคำตัดสินก่อนเริ่มโต๊ะทดสอบ')
    add('โจทย์สำคัญคือSuiได้แสดงวงจรสร้างEnergy→เปิดUlt→กลับไปสะสมใหม่ก่อนเกมจบไหม และผู้เล่นรู้สึกว่าEGมีความหมายหรือEnergyล้นบ่อยจนเป็นเพียงตัวเลขที่ต้องติดตาม')
    add('### Charo vs Sui');add()
    add('การชดเชยด้วยคริ/จั่วของCharoพบกับMystic/พลังงานของSui เป็นคู่ที่ควรสังเกตความรู้สึกหลังรับคริหนัก: Suiมีทรัพยากรกลับมาตอบโต้ที่มีความหมายหรือเพียงแพ้ช้าลง ขณะเดียวกันMysticไม่ส่งEnergyให้ผู้รับ จึงอาจลดความเร็วเข้าถึงUltของCharo')
    add('ตัวเลขแพ้ชนะใกล้กันไม่ได้รับรองว่าเกมสูสีทุกเกม ต้องดูHPผู้ชนะ ความกระจายความยาว และการตัดสินใจที่ทำให้สถานการณ์พลิก ไม่ควรเรียกเป็นcomebackจากwin rateอย่างเดียว')
    add();add('## 15. สิ่งที่ผลนี้ยังตอบไม่ได้')
    for s in [
        'ความสนุก ความอยากเล่นซ้ำ ความเครียดในการคำนวณ ความรู้สึกว่าเป็นเจ้าของตัวละคร และความยากในการเรียนรู้: ต้องเก็บจากมนุษย์',
        'เวลาต่อเกมเป็นนาที: ต้องจับเวลาจริง แยกเวลาสอน/เวลาเล่น/เวลาถามกติกา',
        'จำนวนทางเลือกที่ผู้เล่นรู้สึกว่ามีความหมาย: จำนวนcandidateของบอตไม่เท่ากับคุณภาพการตัดสินใจ',
        'ความสมดุลเมื่อผู้เล่นเก่งขึ้นหรือสร้างเด็คเอง: บอตไม่มีการวางแผนหลายเทิร์น งดโจมตี หรือเลือกเตรียมไพ่ด้วยเหตุผลเชิงอ่านใจ',
        'ทุกลำดับChain/triggerที่กติกาอนุญาต: engineจำกัดหน้าต่างตอบโต้ตามนโยบาย การ์ดและคอสต์รองรับแต่ไม่ใช่general stack solver',
        'สถานการณ์Fatigue/เด็คหมดในเกมยื้อ: บอตโจมตีทุกเทิร์นและเกมมักจบก่อน ต้องสร้างscenarioเฉพาะและทดสอบคนเพิ่มเติม',
        'ผลเชิงเหตุของการ์ดรายใบจากจำนวนใช้: การจั่วถึงและการรอดชีวิตเป็นตัวแปรกวน',
        'ความคุ้มค่าทางธุรกิจ จำนวนผลิต หรือความต้องการตลาด: รายงานนี้ไม่มีข้อมูลผู้ซื้อ',
    ]:add('- '+s)
    add();add('## 16. แผนเอาผลไปใช้กับ Week 1')
    table(['ลำดับ','งาน/คำถาม','ข้อมูลที่ควรเก็บ','เมื่อพบปัญหาควรทำอะไร'],[
        ['ก่อนเล่น','ล็อกCounter, TimeWarp, Punches, Ultสะสม','คำตัดสินหนึ่งหน้า + เลขเวอร์ชัน','ใช้กติกาเดียวกันทั้งกลุ่มก่อนเปลี่ยน'],
        ['รอบแรก','ผู้เล่นเรียนรู้Loopได้ไหม','เวลาสอน จุดถามซ้ำ และเล่นเองได้ตอนไหน','ปรับตัวช่วยเล่น/ข้อความก่อนสรุปว่าระบบต้องเปลี่ยน'],
        ['สลับที่นั่ง','เริ่มก่อน/หลังรู้สึกต่างกันไหม','สลับผู้เล่นและฝ่ายเริ่มในคู่เดิม','อย่ารวมฝีมือผู้เล่นกับความได้เปรียบตัวละคร'],
        ['ช่วงต่อสู้','ป้องกันก่อนCheckมีความหมายไหม','เหตุผลที่เลือกCounter/Art และความรู้สึกหลังเปิด','ตรวจว่าข้อมูลเพียงพอให้ตัดสินใจหรือไม่'],
        ['ทรัพยากร','HP/Energy/CD/Actตามทันไหม','ลืมตัวนับ ล้นEnergy ติดAct มือว่าง','แยกUI/เครื่องมือออกจากความซับซ้อนของกติกา'],
        ['Ult','การรอและจังหวะเปิดUltคุ้มไหม','เทิร์นแรกที่เปิด HPตอนเปิด มีทางเลือกอื่นไหม','อย่าเนิร์ฟเพราะเห็นอัตราชนะสูงเฉพาะเกมที่เปิดUlt'],
        ['หลังจบ','อยากเล่นซ้ำและเปลี่ยนแผนไหม','ให้ผู้เล่นเล่าการตัดสินใจหนึ่งครั้งที่สำคัญ','ดูว่าผู้เล่นระบุเหตุผลเชิงกลยุทธ์ได้หรือแค่รอไพ่'],
        ['ก่อนรอบใหม่','แกนLoopผ่านพอเพิ่มเอกลักษณ์หรือยัง','ปัญหาซ้ำที่ยังค้าง + สมมติฐานแก้ทีละเรื่อง','หากแกนยังติดขัดให้แก้ก่อนเพิ่มกลไกตัวละคร'],
    ])
    add('ข้อเสนอสำหรับการจัดโต๊ะ: ให้แต่ละคู่ได้เล่นซ้ำโดยสลับฝ่ายเริ่มก่อนและสลับคนจับตัวละคร หากมีเวลาจำกัดให้เน้นครบทั้งสามคู่และเก็บเหตุการณ์ละเอียด มากกว่าปั๊มจำนวนเกมโดยผู้เล่นคนเดิมกับเด็คเดิมอย่างเดียว จำนวนเกมที่เหมาะสมขึ้นกับผู้เล่น เวลา และความถี่ของปัญหา จึงไม่กำหนดเกณฑ์ผ่านจากตัวเลขแพ้ชนะตายตัวใน Week1')
    add();add('## 17. หลักคณิตศาสตร์ตรวจทาน')
    table(['กรณี','ค่าที่ต้องได้'],[
        ['Zane N/C/Mean','4 / 7 / 4.9'],['Charo N/C/Mean','2 / 8 / 3.8'],['Sui N/C/Mean','2 / 6 / 3.2'],
        ['Charo HC2 โอกาสคริ','1−(28×27)/(40×39)=51.53846%'],
        ['Charo HC2 mean','2+6×0.5153846=5.0923077'],
        ['Zane Fair and Square','Normal6 / Critical8 / Mean6.6'],
        ['หลังTribute1 ที่กองเต็ม','คริ11จาก39ใบ =28.20513%'],
        ['Reposition HC1 ที่กองเต็ม','เห็นCให้เก็บ; เห็นNสับ: P(C)=.3+.7×.3=.51; ดาเมจคาดหมาย3+6×.51=6.06'],
    ])
    add('ค่าข้างต้นเป็นone-step expectationภายใต้กองเริ่มต้นและไม่มีการตอบโต้ ไม่ใช่ค่าดาเมจจริงทุกเทิร์น ดูการคำนวณและข้อควรระวังเพิ่มเติมใน `analysis_notes.md`')
    add();add('## 18. การตรวจสอบและการรันทวน')
    add('ผ่าน unit/regression tests 41 ข้อ รวมseed sweep36เกม ตรวจการอนุรักษ์Normal/Critical, พลังงานและมือไม่เกินเพดาน, Act/โควตา, สูตรดาเมจและHC, passive ownership, cooldown, Tribute, Negation, Shield/Bloom และFatigueที่ต้องรอจบBattle การผ่านเทสยืนยันเฉพาะกรณีที่ตรวจและสมมติฐานที่ระบุ ไม่ได้พิสูจน์ว่าครบทุกสถานการณ์ของกติกา')
    add();add('```powershell\npython -m unittest discover -s SIMULATION -p "test_*.py" -v\npython SIMULATION/run_experiment.py\npython SIMULATION/build_report.py\n```')
    add();add('ตัวจำลองและการทดลองใช้เฉพาะPython standard library; การสร้างภาพกราฟใช้matplotlibถ้ามี และรายงานยังอ่านตารางได้หากไม่มีกราฟ เก็บบันทึกseed/ฝ่ายเริ่ม/นโยบายในทุกแถวCSV เลขseedเริ่ม202611120 ไม่ใช่วันที่เครื่องใช้สุ่มโดยอัตโนมัติ')
    add();add('## 19. แฟ้มประกอบ')
    table(['ไฟล์','เนื้อหา'],[
        ['REPORT_TH.md / REPORT_TH.html','รายงานนี้ในสองรูปแบบ'],['REPLAYS_TH.md','9 replayที่คัดด้วยกฎความยาวและผู้ชนะ สรุปทุกเทิร์น'],
        ['results/replays.json','event traceเต็มของreplayที่เลือก รวมมือ/CD/Prepare'],['results/games.csv',f"ข้อมูลดิบครบ {MANIFEST['games_completed']:,} เกม รวมmetricsรายฝ่าย"],
        ['results/summary.json','สถิติทุกชุดทดลองและช่วงความเชื่อมั่น'],['results/experiment_plan.json','จำนวนseedและConfigของแต่ละชุด'],
        ['results/manifest.json','Source hashes, Git HEAD, Python และจำนวนเกม'],['rules_audit.md','ตรวจข้อความกติกาและประเด็นกำกวม19ข้อ พร้อมsource lines'],
        ['analysis_notes.md','บทคำนวณอิสระและสมมติฐานไปเทสจริง'],['methodology.md','รายละเอียดนโยบายและวิธีทดลอง'],
        ['engine.py / run_experiment.py / build_report.py / test_engine.py','โค้ดรันทวน สรุปผล และชุดตรวจ'],
    ])
    add('ไฟล์ `quick_results/` หากมี เป็นsmoke runระหว่างพัฒนา ไม่ใช่ชุดที่ใช้สรุปในรายงานนี้; อ้างอิงเฉพาะ `results/` และhashในmanifestเท่านั้น')
    add();add('## 20. การตัดสินใจที่แนะนำตอนนี้')
    add('ใช้ชุดนี้เป็นpreflightสำหรับWeek1: ล็อกคำตัดสินที่กำกวม เตรียมตัวช่วยHP/Energy/CD และให้ผู้เล่นจริงอธิบายเหตุผลของการตัดสินใจ ผลจำลองชี้ว่าควรจับตาความกดดันจากZaneและวงจรทรัพยากรของCharo/Sui แต่ยังไม่เพียงพอให้แก้ตัวเลขบาลานซ์ทันที หากผลคนจริงต่างจากบอต ให้ตรวจทั้งนโยบายของบอตและคำตัดสินที่ใช้ก่อนเลือกว่าตัวเกมผิด')
    (HERE/'REPORT_TH.md').write_text('\n'.join(lines)+'\n',encoding='utf8')

def inline(s):
    s=html.escape(s)
    s=re.sub(r'`([^`]+)`',r'<code>\1</code>',s)
    s=re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',s)
    return s

def render_html():
    out=[];in_table=False;in_list=False;in_code=False
    sections=[]
    for line in '\n'.join(lines).splitlines():
        if line.startswith('```'):
            if in_code:out.append('</code></pre>');in_code=False
            else:out.append('<pre><code>');in_code=True
            continue
        if in_code:out.append(html.escape(line)+'\n');continue
        table_line=line.startswith('|')
        if in_table and not table_line:out.append('</tbody></table></div>');in_table=False
        if in_list and not line.startswith('- '):out.append('</ul>');in_list=False
        if table_line:
            cells=[c.strip() for c in line.strip('|').split('|')]
            if all(re.fullmatch(r'[-: ]+',c) for c in cells):continue
            if not in_table:
                out.append('<div class="table"><table><thead><tr>'+''.join('<th>'+inline(c)+'</th>' for c in cells)+'</tr></thead><tbody>');in_table=True
            else:out.append('<tr>'+''.join('<td>'+inline(c)+'</td>' for c in cells)+'</tr>')
        elif line.startswith('#'):
            m=re.match(r'(#+) (.*)',line);level=len(m[1])
            anchor=''
            if level==2:
                ident='section-'+str(len(sections)+1);sections.append((ident,m[2]));anchor=' id="'+ident+'"'
            out.append(f'<h{level}{anchor}>'+inline(m[2])+f'</h{level}>')
        elif line.startswith('!['):
            m=re.match(r'!\[(.*?)\]\((.*?)\)',line)
            if m:out.append(f'<figure><img src="{html.escape(m[2])}" alt="{html.escape(m[1])}"></figure>')
        elif line.startswith('- '):
            if not in_list:out.append('<ul>');in_list=True
            out.append('<li>'+inline(line[2:])+'</li>')
        elif line.strip():out.append('<p>'+inline(line)+'</p>')
    navigation='<nav><strong>สารบัญ</strong><ol>'+''.join('<li><a href="#'+ident+'">'+inline(title)+'</a></li>' for ident,title in sections)+'</ol></nav>'
    page='''<!doctype html><html lang="th"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Destined Duel — Week 1 Simulation</title><style>
body{margin:0;background:#f1f5f9;color:#172033;font:16px/1.8 "Leelawadee UI","Tahoma",sans-serif}main{max-width:1180px;margin:auto;padding:40px;background:white}h1{font-size:30px;color:#172554}h2{border-top:2px solid #dbeafe;padding-top:24px;margin-top:48px;color:#1e40af}h3{color:#0f766e}strong{color:#172554}.table{overflow-x:auto;margin:20px 0}table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.65}th,td{padding:10px 12px;text-align:left;border-bottom:1px solid #cbd5e1;vertical-align:top}th{background:#eff6ff;color:#1e3a8a}tr:nth-child(even){background:#f8fafc}code{font-size:13px;overflow-wrap:anywhere}pre{background:#172554;color:white;padding:20px;overflow:auto}figure{margin:24px 0}img{max-width:100%;height:auto}li{margin-bottom:10px}@media print{body{background:white}main{padding:0}h2{break-after:avoid}tr{break-inside:avoid}figure{break-inside:avoid}}
</style><main>'''+navigation+''.join(out)+'</main></html>'
    (HERE/'REPORT_TH.html').write_text(page,encoding='utf8')

if __name__=='__main__':
    figures();replay_markdown();report();render_html()
    print('Created REPORT_TH.md, REPORT_TH.html, REPLAYS_TH.md and figures')
