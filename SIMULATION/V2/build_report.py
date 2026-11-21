"""Thai report from saved V2 data. Does not run games or alter source cards."""
from __future__ import annotations
import csv
import html
import json
from pathlib import Path
import re
import statistics
from decimal import Decimal, ROUND_HALF_UP
from engine import SKILLS, SPECIAL, COMMON

HERE=Path(__file__).resolve().parent
DATA=HERE/'results'
S=json.loads((DATA/'summary.json').read_text(encoding='utf8'))
M=json.loads((DATA/'manifest.json').read_text(encoding='utf8'))
R=json.loads((DATA/'replays.json').read_text(encoding='utf8'))
PLAN=json.loads((DATA/'experiment_plan.json').read_text(encoding='utf8'))
ZPOL=('rush','charge','adaptive','alternate')
CPOL=('aggressive','balanced','defensive')
L=[]

def pct(v):
    return '—' if v is None else str((Decimal(str(v))*100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))+'%'
def n(v):return '—' if v is None else f'{v:.2f}'
def ci(v):return f'{pct(v[0])}–{pct(v[1])}'
def pp(v):return f'{v*100:+.2f}'
def add(s=''):
    L.append(s)
    if s.startswith('#'):L.append('')
def table(headers,rows):
    add('| '+' | '.join(headers)+' |');add('| '+' | '.join(['---']*len(headers))+' |')
    for row in rows:add('| '+' | '.join(str(x) for x in row)+' |')
    add()
def sm(p,key):return p['stats_mean'].get(key,0)

def charts():
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:return
    plt.rcParams.update({'figure.dpi':150,'font.size':10})
    fig,axs=plt.subplots(1,2,figsize=(12,4.8))
    values=[[S[f'policy_{z}_{c}']['zane_win_rate'] for c in CPOL] for z in ZPOL]
    ax=axs[0];im=ax.imshow(values,vmin=0,vmax=1,cmap='RdYlBu')
    ax.set_xticks(range(3),CPOL);ax.set_yticks(range(4),ZPOL)
    for i in range(4):
        for j in range(3):ax.text(j,i,pct(values[i][j]),ha='center',va='center',color='#111827')
    ax.set_title('Zane win fraction by heuristic policy');ax.set_xlabel('Charo policy');ax.set_ylabel('Zane policy')
    fig.colorbar(im,ax=ax,fraction=.046,pad=.04)
    names=['baseline','reflect_direct','reflect_mystic','forced_skip_no_grit','timewarp_ready_immediately','swift_requires_unused_quota']
    labels=['Baseline Normal Reflect','Reflect bypasses DEF, feeds energy','Mystic Reflect, no hit-energy','Forced skip gives no Grit','Time Warp readies at zero','Swift needs unused Art quota']
    for i,name in enumerate(names):
        p=S[name]['zane_win_rate'];low,high=S[name]['zane_win_ci']
        axs[1].errorbar(p,i,xerr=[[p-low],[high-p]],fmt='o',color='#2563eb',capsize=3)
    axs[1].set_yticks(range(len(names)),labels,fontsize=8);axs[1].set_xlim(0,1);axs[1].invert_yaxis();axs[1].axvline(.5,ls='--',color='#94a3b8')
    axs[1].set_xlabel('Zane simulated win fraction');axs[1].set_title('One assumption changed at a time')
    fig.suptitle('Version 2 — fixed heuristics, not human or optimal-play win rates',fontsize=13)
    fig.tight_layout();fig.savefig(DATA/'policy_and_assumptions.png',bbox_inches='tight');plt.close(fig)
    with (DATA/'games.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    base=[r for r in rows if r['suite']=='baseline']
    fig,axs=plt.subplots(1,2,figsize=(12,4.4))
    turns=[int(r['turns']) for r in base]
    axs[0].hist(turns,bins=range(min(turns),max(turns)+2),color='#2563eb',alpha=.8)
    axs[0].set_xlabel('Alternating player turns, including terminal partial turn');axs[0].set_ylabel('Simulated games');axs[0].set_title('Baseline game length')
    payback=[S[f'policy_{z}_balanced']['players']['Zane']['payback_access_rate'] for z in ZPOL]
    wins=[S[f'policy_{z}_balanced']['zane_win_rate'] for z in ZPOL]
    xs=list(range(4));axs[1].bar([x-.18 for x in xs],payback,width=.36,label='Reached Payback',color='#0d9488')
    axs[1].bar([x+.18 for x in xs],wins,width=.36,label='Won game',color='#2563eb')
    axs[1].set_xticks(xs,ZPOL);axs[1].set_ylim(0,1.05);axs[1].legend();axs[1].set_title('Payback access and win fraction are descriptive')
    fig.tight_layout();fig.savefig(DATA/'tempo_payback.png',bbox_inches='tight');plt.close(fig)

def report():
    b=S['baseline'];z=b['players']['Zane'];c=b['players']['Charo']
    add('# Destined Duel — Zane vs Charo เวอร์ชัน 2')
    add('วันที่ 12 พฤศจิกายน 2026 · ใช้ CD01_The Unrivaled_2 และ CD02_The Unbound_2 ตามไฟล์ที่ snapshot ไว้')
    add('**ผลจากโปรแกรมจำลองและนโยบายบอตที่กำหนด ไม่ใช่ผลผู้เล่นจริง ไม่ใช่ตัวแก้ optimal play และไม่วัดความสนุกหรือเวลาเล่นเป็นนาที**')
    add('## 1. ผลหลักที่ควรรู้')
    add(f"- Baseline: Zane แบบ adaptive พบ Charo แบบ balanced จำนวน **{b['games']:,} เกม**: Zaneชนะ **{pct(b['zane_win_rate'])}** / Charoชนะ **{pct(b['charo_wins']/b['games'])}** / เสมอ {b['draws']} เกม")
    add(f"- ช่วงbootstrap95%ของZaneภายใต้โมเดลนี้: **{ci(b['zane_win_ci'])}**; เกมยาวเฉลี่ย **{n(b['turns_mean'])} เทิร์นสลับฝ่าย**")
    add(f"- Zaneเข้าถึงPaybackจริง **{pct(z['payback_access_rate'])}**; เปิดUltimateอย่างน้อยหนึ่งครั้ง **{pct(z['ult_access_rate'])}**; CharoเปิดUltimate **{pct(c['ult_access_rate'])}**")
    add(f"- จุดที่ควรตรวจต่อคือประโยชน์หลังเข้าPaybackและต้นทุนเทิร์นที่พัก: Zaneพักสมัครใจเฉลี่ย **{n(sm(z,'voluntary_skips'))}** เทิร์น/เกม และโจมตีเฉลี่ย **{n(sm(z,'attacks'))}** ครั้ง เทียบCharo **{n(sm(c,'attacks'))}** ครั้ง แม้รวมการโจมตีเพิ่มจากUltของZaneแล้ว")
    add(f"- Charoโจมตีคริ **{pct(c['critical_rate'])}** เทียบZane **{pct(z['critical_rate'])}**; ดาเมจโจมตีต่อครั้งหลังป้องกันรวมการโจมตีดาเมจ0 เท่ากับ **{n(c['attack_damage_per_attack'])} / {n(z['attack_damage_per_attack'])}** ตามลำดับ")
    policy_rates=[S[f'policy_{zz}_{cc}']['zane_win_rate'] for zz in ZPOL for cc in CPOL]
    add(f"- เมื่อลอง4แนวZane×3แนวCharo อัตราชนะZaneอยู่ในช่วง **{pct(min(policy_rates))}–{pct(max(policy_rates))}** จึงต้องอ่านผลคู่กับนโยบาย ไม่ใช้baselineค่าเดียวแทนตัวละครทั้งหมด")
    add(f"- รวมทุกเงื่อนไข **{M['games_completed']:,} เกม** แยกเก็บในCSV; ไม่รวมทุกเงื่อนไขเป็นwin rateเดียวเพราะกติกา/นโยบายต่างกัน")
    add('## 2. เวอร์ชันและขอบเขต')
    table(['รายการ','ใช้ในการจำลอง'],[
        ['Zane','HP44 POW5 DEF3 CP4 HC1 EG0 หลังBasicPOW/DEF; Ultimateคอสต์25 CD3'],
        ['Charo','HP40 POW5 DEF3 CP6 HC1 EG0 หลังBasicPOW/DEF; Ultimateคอสต์15 CD1'],
        ['Attack','ฝ่ายละ30ใบ: Normal18 Critical12; ไม่มีSpecial'],
        ['Main','ฝ่ายละ30ใบ: Art10ชื่อ อย่างละ3ตามไฟล์ver2'],
        ['กติกาเริ่ม','มือ3และMulliganตามheuristic; Energy0; Skill/Ultพร้อม; มือสูงสุด5; Act3'],
        ['การชดเชย','เริ่มก่อนข้ามDuelครั้งแรก; เริ่มหลังข้ามDrawครั้งแรก'],
        ['โควตา','Skill/Ultimateร่วม1ครั้งต่อผู้เล่นต่อglobal turn; Art1ครั้ง ยกเว้นSwift/Reset'],
        ['เป้าหมาย','ตรวจmatchup การใช้Grit ทรัพยากร การยิงซ้ำ/Checkซ้ำ และความไวต่อคำตัดสิน'],
    ])
    add('โค้ดถอดข้อความการ์ดด้วยมือ ไม่ใช่ตัวแปลภาษาไทยอัตโนมัติ เก็บต้นฉบับ5ไฟล์และโค้ดที่รันใน `results/source_snapshot/` พร้อมSHA256ในmanifest ไม่มีการแก้กติกาหรือการ์ดต้นฉบับ')
    add('ผลv1ก่อนหน้านี้ใช้40Attackและความสามารถคนละชุด ตัวเลขต่างกันจึงไม่ได้แยกผลของการเปลี่ยนตัวละครออกจากการเปลี่ยนกติกากอง ห้ามเรียกผลต่างว่าเป็นผลบาลานซ์ของการ์ดใบใดใบหนึ่ง')
    add('## 3. สมมติฐานที่ต้องรู้ก่อนอ่านผล')
    table(['หัวข้อ','Baseline','สิ่งที่ทดสอบ/ข้อจำกัด'],[
        ['Gritแรก','ไม่มีGritที่Startครั้งแรก; เริ่มจาก0','การไม่มีเทิร์นก่อนหน้าไม่เท่ากับเลือกไม่โจมตี'],
        ['ข้ามDuelโดยกติกา','ฝ่ายเริ่มก่อนได้Gritที่Startตัวเองครั้งถัดไป','ทดสอบไม่นับmandatory skipด้วย'],
        ['Payback','เมื่อGrit≥3 คงอยู่ ไม่ใช้หรือล้างGritหลังบุก','ไม่มีการปรับให้เป็นวงจรcharge-resetเอง'],
        ['Onslaught1','Readyเพิ่ม1ครั้ง จึงโจมตีได้ไม่เกิน2Battleในเทิร์นUlt','ทุกBattleเปิดหน้าต่างใหม่ แต่ไม่รีเซ็ตโควตาArt/Skill'],
        ['Swift','PaybackPunchใช้ได้แม้Artquotaหมด; ยังเสียไพ่แต่ละใบ','ทดสอบต้องมีโควตาว่างก่อนใช้ แม้ไม่กินโควตา'],
        ['Reflect','ceil(ดาเมจโจมตีที่รับ/2)เป็นfixedNormal แล้วหักDEFและgenericShield','สูตรfixedNormalยังไม่เขียนชัดในกติกา จึงรันdirectและMysticเทียบ'],
        ['Reflect direct','ใช้เฉพาะvariant:ไม่หักDEF แต่ยังให้Energyแก่ผู้รับ','แยกจากMysticเพราะผลต่อEnergyต่างกัน'],
        ['Reflect Mystic','ใช้เฉพาะvariant:ไม่หักDEF และผู้รับไม่ได้Energyจากดาเมจ','genericShieldยังลดได้'],
        ['Lethal','HP0แพ้ก่อนใช้Reflect; FatigueหลังจบBattle','HP/fatigueแพ้ทั้งคู่พร้อมกันให้เสมอ'],
        ['EnergyTribute3','จ่ายEnergy3ก่อนDraw the String; ต้องมีพอ','นิยามกลางยังไม่มี จึงเปิดเผยการตีความนี้'],
        ['ShufflePassive','คำสั่งสับจากเอฟเฟกต์/คอสต์แต่ละครั้งให้CP1สะสมถึงจบglobal turn','ไม่นับSetup/Mulliganหรือจำนวนครั้งที่คนriffleไพ่'],
        ['Reset','คืนโควตาปกติArt แต่ไม่คืนการ์ดและไม่จั่ว','ไม่สะสมโควตาเกิน1'],
        ['โล่','generic/NormalShieldแยกประเภท อยู่จนถูกใช้และซ้อนกันได้','NormalShieldไม่ลดReflectซึ่งไม่ใช่NormalAttack'],
        ['Cooldown','ลดถึง0ยังDown ต้องRefreshครั้งถัดไป; TimeWarpเฉพาะSkill','รันTimeWarpReadyทันทีเป็นทางเลือก'],
    ])
    add('ข้อสำคัญ: “ดาเมจปกติ” กับ “การโจมตีปกติ” เป็นคนละอย่าง จึงไม่มีการใช้Normal_Attack_ShieldไปลดReflectโดยอัตโนมัติ')
    add('## 4. นโยบายบอตและข้อมูลที่ใช้')
    add('เป็นheuristicที่เปิดเผย ไม่มีการฝึกหรือหาท่าที่ดีที่สุดทุกเกม ประเมินสถานการณ์จากข้อมูลบนสนาม ความน่าจะเป็นจากจำนวนคริที่นับได้ และtopที่การ์ดเปิดเผยให้เห็น ไม่ใช้ลำดับไพ่คว่ำในการตัดสินใจ')
    table(['Zane policy','แนวทาง'],[
        ['rush','ให้ความสำคัญกับการโจมตี ไม่ตั้งใจรอGrit'],
        ['charge','ยอมพักเพื่อGrit3ก่อนกลับมาบุก'],
        ['adaptive','ตัดสินใจพักหรือโจมตีตามHP/ทรัพยากร/ความกดดันและโอกาสปิดเกม'],
        ['alternate','อีกแนวทางพักสลับบุก เพื่อสำรวจว่าต้องรอรวดเดียวหรือไม่'],
    ])
    add('Charoใช้aggressive/balanced/defensive เปลี่ยนน้ำหนักรุก-รับในนโยบายเดียวกัน ไม่ใช่ระดับฝีมือมนุษย์ รายละเอียดเงื่อนไขและค่าน้ำหนักจริงอ่านใน `engine.py` และ `rules_review.md`; ชื่อpolicyเป็นคำอธิบายย่อเท่านั้น')
    add('รองรับลำดับการ์ดตามนโยบายในMain, Call, หน้าต่างหลังCheck และหลังBattle แต่ไม่ได้สำรวจทุกChainที่เป็นไปได้ การจัดลำดับArtกับSkillมีผลต่อการเสียโอกาส การเตรียมการ์ดและการใช้ทรัพยากรของบอตยังอาจด้อยกว่ามนุษย์')
    add('## 5. แผนทดลองและความไม่แน่นอน')
    table(['ชุด','seed pairs','เกม','Zane / Charo'],[
        [p['suite'],p['seed_pairs'],p['seed_pairs']*2,p['zane_policy']+' / '+p['charo_policy']] for p in PLAN])
    add('แต่ละseedรันสองครั้งสลับฝ่ายเริ่มก่อน; ใช้สตรีมสุ่มแยกผู้เล่น seedซ้ำระหว่างชุดเพื่อจับคู่เปรียบเทียบ แต่การสับที่เกิดต่างกันจะทำให้ลำดับสุ่มภายหลังแยกกันได้')
    add('CIใช้percentilebootstrap800ครั้ง โดยสุ่มเป็นกลุ่มseed-pair ไม่ถือว่าเกมสลับเริ่มเป็นข้อมูลอิสระกัน การเปรียบเทียบvariantใช้baselineบนseedชุดเดียวกันเท่านั้น ส่วนholdoutใช้seedอีกช่วงที่ไม่ได้ใช้กับชุดหลัก')
    add('CIวัดความสุ่มภายใต้บอตและกติกาที่ตรึงไว้ ไม่รวมความผิดพลาดของโมเดล การทดลองย่อยจำนวนมากเป็นexploratoryและไม่ได้ปรับmultiple comparisons อย่าเรียกตัวเลขในช่องที่สูงสุดว่าเป็นกลยุทธ์ที่ดีที่สุดโดยไม่มีการทดสอบเพิ่มเติม')
    add('## 6. ผลหลักแยกฝ่ายเริ่มก่อนและความยาวเกม')
    table(['ตัวชี้วัด','ผล'],[
        ['Zaneชนะ / Charoชนะ / เสมอ',f"{b['zane_wins']} / {b['charo_wins']} / {b['draws']}"],
        ['Zanewin rateและ95%CI',pct(b['zane_win_rate'])+'; '+ci(b['zane_win_ci'])],
        ['Zaneเริ่มก่อน / เริ่มหลัง',pct(b['zane_win_first'])+' / '+pct(b['zane_win_second'])],
        ['ผู้เริ่มก่อนชนะ',pct(b['first_win_rate'])+'; CI '+ci(b['first_win_ci'])],
        ['เทิร์นเฉลี่ย±SD',n(b['turns_mean'])+' ± '+n(b['turns_sd'])],
        ['P10 / Median / P90',f"{b['turns_p10']:g} / {b['turns_median']:g} / {b['turns_p90']:g}"],
        ['สั้นสุด / ยาวสุด',str(b['turns_min'])+' / '+str(b['turns_max'])],
        ['เหตุจบเกม',json.dumps(b['reasons'],ensure_ascii=False)],
        ['HPผู้ชนะเฉลี่ย',n(b['winner_hp_mean'])],
    ])
    add('เทิร์นนับผู้เล่นหนึ่งคน รวมเทิร์นสุดท้ายที่อาจจบระหว่างMain/Battle ไม่ใช่หนึ่งรอบสองคน และไม่มีการอนุมานเวลาเป็นนาที อัตราเริ่มก่อนใกล้50%เพียงอย่างเดียวยังไม่ยืนยันว่าการชดเชยเหมาะสมสำหรับมนุษย์')
    add('## 7. ผลเมื่อเปลี่ยนวิธีเล่น')
    table(['Zane \\ Charo','aggressive','balanced','defensive'],[
        [zz,*[pct(S[f'policy_{zz}_{cc}']['zane_win_rate']) for cc in CPOL]] for zz in ZPOL])
    add('ตารางเป็นอัตราชนะZane แต่ละช่อง600เกม/300seed-pairsจากช่วงseedเดียวกัน')
    table(['Zane vs balanced Charo','Zaneชนะ','ถึงPayback','Paybackแรกown turn','HPตอนPaybackแรก','พักสมัครใจ/เกม','Ult/เกม','เทิร์นเฉลี่ย'],[
        [zz,pct(s['zane_win_rate']),pct(p['payback_access_rate']),n(p['first_payback_own_turn_mean']),n(sm(p,'payback_hp')/p['payback_access_rate'] if p['payback_access_rate'] else None),n(sm(p,'voluntary_skips')),n(sm(p,'ult_uses')),n(s['turns_mean'])]
        for zz in ZPOL for s in [S[f'policy_{zz}_balanced']] for p in [s['players']['Zane']]])
    add('การเข้าถึงPaybackและชนะเป็นข้อมูลร่วม ไม่ใช่หลักฐานว่าPaybackทำให้ชนะ ผู้ที่รอดนานกว่าย่อมมีโอกาสเข้าถึงมากกว่า และการเลือกพักก็เปลี่ยนทรัพยากรกับเวลาที่อีกฝ่ายมี')
    add('HPและown turnของPayback/Ultเฉลี่ยเฉพาะเกมที่ได้ใช้งานจริง ส่วนจำนวนใช้ต่อเกมเฉลี่ยทุกเกม จึงมีตัวหารต่างกัน นโยบายrushยังได้Gritจากmandatory skipเมื่อเริ่มก่อน แต่ไม่ตั้งใจรอสะสมจน3')
    add('## 8. ตรวจบนseedชุดแยก')
    table(['Zane policy vs balanced','เกมHoldout','Zaneชนะ','95%CI','เทิร์นเฉลี่ย'],[
        [zz,s['games'],pct(s['zane_win_rate']),ci(s['zane_win_ci']),n(s['turns_mean'])] for zz in ZPOL for s in [S['holdout_'+zz]]])
    add('Holdoutรันแผนทั้ง4ที่ประกาศไว้ล่วงหน้า ไม่ได้เลือกเพียงpolicyที่ได้ผลสวยที่สุดจากชุดหลัก ข้อมูลชุดแยกช่วยตรวจความไวต่อseed แต่ยังใช้engineและheuristicเดียวกัน จึงไม่ยืนยันความสมดุลเมื่อมนุษย์เล่น')
    add('![Policies and assumptions](results/policy_and_assumptions.png)')
    add('## 9. คำตัดสินกติกาเปลี่ยนผลเท่าไร')
    variants={'reflect_direct':'Reflectไม่หักDEFแต่ให้Energy','reflect_mystic':'ReflectMysticไม่ให้Energy','forced_skip_no_grit':'mandatory skipไม่ให้Grit','timewarp_ready_immediately':'TimeWarpReadyทันทีเมื่อCD0','swift_requires_unused_quota':'Swiftต้องยังมีArtquotaว่าง'}
    table(['ทางเลือก','Baselineseedเดียวกัน','Zaneชนะทางเลือก','ผลต่างจุดเปอร์เซ็นต์','95%CIผลต่าง','เทิร์นเฉลี่ย'],[
        [label,pct(s['matched_baseline']['baseline_zane_win_rate']),pct(s['zane_win_rate']),pp(s['matched_baseline']['delta']),pp(s['matched_baseline']['delta_ci'][0])+' ถึง '+pp(s['matched_baseline']['delta_ci'][1]),n(s['turns_mean'])]
        for key,label in variants.items() for s in [S[key]]])
    add('NormalReflect baselineเป็นการอนุมานสูตรfixed damageจากข้อความปัจจุบัน ส่วนdirect/Mysticเป็นทางเลือกให้เห็นความเสี่ยงด้านการตีความ ไม่ใช่การแก้การ์ดที่นำไปใช้แทนต้นฉบับโดยไม่แจ้ง แต่ละแถวใช้จำนวนseedตามแผน จึงต้องเทียบbaselineจำนวนเท่ากัน ไม่หักลบกับ4,000เกมหลักโดยตรง')
    table(['Reflectแบบใด','ใช้Reflect/เกม','ดาเมจReflect/เกม','CharoเคยเปิดUlt','HPCharoตอนUltแรก'],[
        [name,n(sm(s['players']['Zane'],'reflect_uses')),n(sm(s['players']['Zane'],'reflection_damage')),pct(s['players']['Charo']['ult_access_rate']),n(s['players']['Charo']['first_ult_hp_mean'])]
        for name,s in [(name,S[name]) for name in ('baseline','reflect_direct','reflect_mystic')]])
    add('## 10. ดาเมจ พลังงาน และสถานะในbaseline')
    table(['ตัวละคร','โจมตี/เกม','ดาเมจโจมตี/ครั้ง','คริ/ครั้ง','โจมตีดาเมจ0','Attackเหลือเฉลี่ย'],[
        [name,n(sm(p,'attacks')),n(p['attack_damage_per_attack']),pct(p['critical_rate']),pct(p['zero_damage_rate']),n(p['attack_remaining_mean'])] for name,p in b['players'].items()])
    table(['ตัวละคร','เคยเปิดUlt','Ult/เกม','Ultแรกown turn','HPตอนUltแรก','Energyล้น/เกม','ฮีล/เกม'],[
        [name,pct(p['ult_access_rate']),n(sm(p,'ult_uses')),n(p['first_ult_own_turn_mean']),n(p['first_ult_hp_mean']),n(sm(p,'energy_overflow')),n(sm(p,'healed'))] for name,p in b['players'].items()])
    table(['ตัวละคร','มือท้ายเทิร์นเฉลี่ย','ท้ายเทิร์นมือว่าง','Actเต็ม','ไพ่ล้นมือ/เกม','Art/เกม','SkillรวมUlt/เกม'],[
        [name,n(p['hand_end_mean']),pct(p['empty_hand_end_rate']),pct(p['act_full_end_rate']),n(sm(p,'hand_overflow')),n(sm(p,'art_uses')),n(sm(p,'skill_uses'))] for name,p in b['players'].items()])
    table(['CharoจัดกองและCheck','ค่า'],[
        ['Shuffleคำสั่ง/เกม',n(sm(c,'shuffles'))],['Shuffle/own turn',n(c['shuffles_per_own_turn'])],
        ['DrawStringใช้/เกม',n(sm(c,'rerolls'))],['พบคริจากreroll',pct(c['reroll_success_rate'])],
        ['Resetเกิด/เกม',n(sm(c,'resets'))],['CriticalคืนจากSpent/เกม',n(sm(c,'recycled'))],
        ['Energyที่จ่ายDrawString/เกม',n(sm(c,'energy_tribute_paid'))],
    ])
    add('ดาเมจเป็นค่าหลังลดทอนก่อนจำกัดด้วยHPที่เหลือ จึงรวมoverkillและอาจมีHPติดลบ มือว่าง/Actเต็มใช้เฉพาะown turnที่บันทึกท้ายเทิร์นสำเร็จ ไม่รวมเทิร์นจบเกม Shuffleเป็นคำสั่งในเกม ไม่นับSetup และไม่เท่ากับจำนวนครั้งที่คนสับจริง')
    add('![Tempo and Payback](results/tempo_payback.png)')
    add('## 11. ใช้การ์ดใบไหนบ่อย')
    add(f"Charoแบบbalancedในbaselineใช้Calmเฉลี่ย {n(sm(c,'skill:Calm the Breath'))} ครั้ง/เกม, Breeze {n(sm(c,'skill:Breeze Steps'))} และRetrieving {n(sm(c,'skill:Retrieving Arrows'))} นโยบายนี้จึงยังเลือกสกิลรุกและรับหลายแบบ แต่ความถี่ดังกล่าวไม่ยืนยันว่าผู้เล่นมนุษย์เห็นทางเลือกที่มีความหมายเหมือนกัน")
    for name,p in b['players'].items():
        add('### '+name)
        keys=['skill:'+name2 for name2,cd in SKILLS[name]]+['art:'+name2 for name2 in SPECIAL[name]+COMMON]
        table(['ประเภท','ชื่อ','ครั้ง/เกม'],[[key.split(':',1)[0],key.split(':',1)[1],n(sm(p,key))] for key in keys])
    add('ความถี่ใช้งานขึ้นกับการจั่วถึง นโยบาย โควตา และการรอดชีวิต ไม่ใช่มูลค่าเชิงเหตุของการ์ด ไม่ใช้win rateเฉพาะเกมที่เปิดUltเป็นหลักฐานว่าUltทำให้ชนะ')
    add(f"ข้อกังวลเรื่องมือแห้งยังไม่เด่นในนโยบายนี้: Charoท้ายown turnมือว่าง {pct(c['empty_hand_end_rate'])} และมีไพ่เฉลี่ย {n(c['hand_end_mean'])} ใบ อย่างไรก็ตามMulligan การเก็บArtและการจั่วของมนุษย์อาจทำให้ผลต่างออกไป")
    add('## 12. กลไกที่ตรวจด้วยคณิตศาสตร์อิสระ')
    table(['เงื่อนไขเริ่มต้น ไม่มีArt/โล่อื่น','ค่าที่ควรได้'],[
        ['ZaneโจมตีเทียบDEF3','Normal2/Critical6; mean3.6'],['CharoโจมตีเทียบDEF3','Normal2/Critical8; mean4.4'],
        ['CharoCalm','P(C)=.4+.6×.4=.64; mean=.4×9+.6×(.4×9+.6×2)=6.48'],
        ['CharoBreezeเก็บC สับN','mean6.08; ได้NormalShield3ในแขนงสับ60%'],
        ['CharoUltimate','shuffleCP1 แล้วจัดคริ:5+(6+1)−3=9'],['CharoUlt+Focus','9+3=12'],
        ['ZanePaybackWarmup','Normal4/Critical8; mean5.6; DEFเพิ่ม2'],
        ['ZanePaybackUlt','Normal3/Critical7ต่อครั้ง; สองครั้งmeanรวม9.2 หากไม่จบก่อนและไม่มีการตอบโต้'],
    ])
    add('นี่เป็นค่าก่อนการตอบโต้และก่อนองค์ประกอบกองเปลี่ยน ไม่ใช่ดาเมจเฉลี่ยจริงทั้งเกม และไม่ใช่win rateจากการคำนวณตรง ๆ')
    add('## 13. ประเด็นที่ควรเอาไปถามผู้เล่นจริง')
    table(['ประเด็น','สิ่งที่ควรสังเกต'],[
        ['ZaneรอGrit','ผู้เล่นรู้สึกว่าพักเพื่อเตรียมสวน หรือเสียเทิร์นโดยไม่มีทางเลือก? รอดถึงPaybackบ่อยไหม?'],
        ['NormalShield vs คริCharo','การสะสมโล่ช่วยให้รอได้จริงหรือถูกคริผ่านจนผู้เล่นไม่เห็นคุณค่า?'],
        ['UltZane25','HPตอนเปิดเหลือเท่าไร? เลือกเปิดแทนWarmupเพราะหวังปิดเกม หรือรู้สึกต้องกดเมื่อเต็ม?'],
        ['Reflect','ผู้เล่นเข้าใจว่าถูกDEFลดหรือไม่? การสวนเพิ่มEnergyให้อีกฝ่ายเปลี่ยนจังหวะUltไหม?'],
        ['CharoเลือกArt','ใช้Focusล่วงหน้าหรือเก็บโควตาDrawString มีเหตุผลที่ต่างกันตามสถานการณ์ไหม?'],
        ['Charoจัดกอง','รู้สึกควบคุมได้มากขึ้นหรือเสียเวลาสับ? จับเวลาจริงและนับคำสั่งสับควบคู่กัน'],
        ['Reset/Swift','ผู้เล่นจำได้ไหมว่าคืนโควตาแต่ไม่คืนไพ่ และBattleใหม่ไม่คืนโควตา?'],
        ['มือว่าง','หลังคอมโบหรือจัดกอง ผู้เล่นยังมีทางเลือกให้เล่นหรือไม่?'],
    ])
    add('ผลจำลองไม่สามารถตอบความสนุก ความยากในการสอน เวลาคิดจริง หรือความผูกพันกับตัวละครได้ ควรสลับคนเล่นตัวละครและฝ่ายเริ่มก่อนในการเทสจริง เพื่อแยกฝีมือคนออกจากmatchup')
    add('## 14. วิธีรันทวนและแฟ้มประกอบ')
    add('ผ่านunit/regressiontests65ข้อก่อนรันเต็ม รวมconservation sweep64เกม ตรวจNormal/CriticalและMainไม่สร้างหรือสูญหายผิดกติกา รวมถึงreroll, Onslaught, Swift/Blink, cooldown, Energy/มือ/ActและReflectทุกแบบ การผ่านเทสยืนยันกรณีที่ตรวจภายใต้สมมติฐาน ไม่ได้พิสูจน์ว่ากฎทุกกรณีหรือกลยุทธ์ทุกแบบถูกครอบคลุม')
    add('```powershell\npython -m unittest discover -s SIMULATION/V2 -p "test_*.py" -v\npython SIMULATION/V2/run_experiment.py\npython SIMULATION/V2/build_report.py\n```')
    table(['ไฟล์','เนื้อหา'],[
        ['REPORT_TH.md / REPORT_TH.html','รายงานนี้'],['REPLAYS_TH.md','เกมตัวอย่างที่เลือกด้วยกฎความยาวและผู้ชนะ'],
        ['results/replays.json','event traceเต็มพร้อมseed/Config'],['results/games.csv',f"ผลดิบครบ{M['games_completed']:,}เกม"],
        ['results/summary.json','สรุปทุกเงื่อนไขพร้อมCI'],['results/experiment_plan.json','แผนจำนวนseedและConfig'],
        ['results/manifest.json / source_snapshot/','hashesและต้นฉบับที่ตรึงไว้'],['rules_review.md / ENGINE_NOTES.md','ตรวจข้อความและสมมติฐานโดยอิสระ พร้อมสูตรนโยบายจริง'],
        ['engine.py / run_experiment.py / test_engine.py','ตัวจำลอง ชุดทดลอง และunit/regressiontests'],
    ])
    add('ไฟล์quick_resultsเป็นsmoke testระหว่างพัฒนา ไม่ใช่ชุดที่รายงานนี้ใช้อ้างอิง แพ็กเกจไม่รวมผลv1และไม่แก้ผลv1เดิม')
    (HERE/'REPORT_TH.md').write_text('\n'.join(L)+'\n',encoding='utf8')

def inline(s):
    s=html.escape(s);s=re.sub(r'`([^`]+)`',r'<code>\1</code>',s)
    return re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',s)

def to_html():
    out=[];sections=[];intable=False;inlist=False;incode=False
    for line in '\n'.join(L).splitlines():
        if line.startswith('```'):
            out.append('</code></pre>' if incode else '<pre><code>');incode=not incode;continue
        if incode:out.append(html.escape(line)+'\n');continue
        if intable and not line.startswith('|'):out.append('</tbody></table></div>');intable=False
        if inlist and not line.startswith('- '):out.append('</ul>');inlist=False
        if line.startswith('|'):
            cells=[x.strip() for x in line.strip('|').split('|')]
            if all(re.fullmatch(r'[-: ]+',x) for x in cells):continue
            if not intable:out.append('<div class="table"><table><thead><tr>'+''.join('<th>'+inline(x)+'</th>' for x in cells)+'</tr></thead><tbody>');intable=True
            else:out.append('<tr>'+''.join('<td>'+inline(x)+'</td>' for x in cells)+'</tr>')
        elif line.startswith('#'):
            m=re.match(r'(#+) (.*)',line);level=len(m[1]);anchor=''
            if level==2:
                ident='section'+str(len(sections)+1);sections.append((ident,m[2]));anchor=' id="'+ident+'"'
            out.append(f'<h{level}{anchor}>'+inline(m[2])+f'</h{level}>')
        elif line.startswith('!['):
            m=re.match(r'!\[(.*?)\]\((.*?)\)',line)
            if m:out.append('<figure><img src="'+html.escape(m[2])+'" alt="'+html.escape(m[1])+'"></figure>')
        elif line.startswith('- '):
            if not inlist:out.append('<ul>');inlist=True
            out.append('<li>'+inline(line[2:])+'</li>')
        elif line:out.append('<p>'+inline(line)+'</p>')
    nav='<nav><strong>สารบัญ</strong><ol>'+''.join('<li><a href="#'+ident+'">'+inline(title)+'</a></li>' for ident,title in sections)+'</ol></nav>'
    css='body{margin:0;background:#eef2f6;color:#172033;font:16px/1.85 "Leelawadee UI",Tahoma,sans-serif}main{max-width:1150px;margin:auto;background:white;padding:40px}h1{color:#172554;font-size:29px}h2{margin-top:45px;border-top:2px solid #dbeafe;padding-top:24px;color:#1e40af}h3{color:#0f766e}.table{overflow:auto;margin:20px 0}table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.65}td,th{padding:10px;border-bottom:1px solid #cbd5e1;text-align:left;vertical-align:top}th{background:#eff6ff}tr:nth-child(even){background:#f8fafc}pre{overflow:auto;background:#172554;color:white;padding:18px}code{overflow-wrap:anywhere;font-size:13px}figure{margin:24px 0}img{max-width:100%;height:auto}li{margin-bottom:9px}@media print{main{padding:0}h2{break-after:avoid}tr,figure{break-inside:avoid}}'
    page='<!doctype html><html lang="th"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Zane vs Charo v2</title><style>'+css+'</style><main>'+nav+''.join(out)+'</main></html>'
    (HERE/'REPORT_TH.html').write_text(page,encoding='utf8')

def replays():
    out=['# Zane vs Charo v2 — Selected replays','',
         'เลือกเกมชนะของแต่ละฝ่ายที่ความยาวใกล้มัธยฐานของชุดนั้นที่สุด จากbaseline/rush/charge/MysticReflect ตามแผน ไม่ใช่ตัวอย่างสุ่มสำหรับอนุมานความถี่','']
    for i,rep in enumerate(R,1):
        r=rep['result'];winner='เสมอ' if r['winner'] is None else ('Zane','Charo')[r['winner']]
        out += [f"## Replay{i}: {rep['suite']} — {rep['selection']}",'',
                f"Seed {r['seed']}; เริ่มก่อน {('Zane','Charo')[r['first']]}; ชนะ {winner}; จบเทิร์น{r['turns']}",'',
                'สรุปตามglobal turn; event traceเต็มและสถานะมือ/CD/โล่ดูresults/replays.json ดาเมจรวมoverkillและHPอาจติดลบ ไม่ใช่บันทึกคนเล่น','',
                '| เทิร์น | ฝ่ายเล่น | การกระทำตามลำดับ | ดาเมจ | HPท้ายเทิร์น Zane/Charo | Energy | Grit |',
                '| --- | --- | --- | --- | --- | --- | --- |']
        grouped={}
        for e in rep['events']:grouped.setdefault(e.get('turn',0),[]).append(e)
        hp=[44,40];energy=[0,0];grit=0
        for turn,events in grouped.items():
            start=next((e for e in events if e['event']=='turn_start'),None)
            if start is None:continue
            hp=list(start['hp']);energy=list(start['energy']);grit=start['grit'];actions=[];damage=[]
            for e in events:
                typ=e['event'];actor=('Zane','Charo')[e['player']] if 'player' in e else ''
                if typ=='skill':actions.append(actor+': '+e['card'])
                elif typ=='art':actions.append(actor+': '+e['card']+(' [Swift]' if e['swift'] else '')+(' [หมอบ]' if e['source']=='prepared' else ''))
                elif typ=='reveal_top':actions.append(actor+' ดูบนสุด '+str(e['card']))
                elif typ=='shuffle':actions.append(actor+' สับ → CP'+str(e['cp']))
                elif typ=='check':actions.append(actor+' '+('Checkใหม่' if e['reroll'] else 'Check')+' '+','.join(e['cards']))
                elif typ=='reset':actions.append(actor+' คืนโควตาArt')
                elif typ=='prepare':actions.append(actor+' หมอบ '+e['card'])
                elif typ=='fair_shield':actions.append(actor+' ได้NormalShield2')
                elif typ=='onslaught_ready':actions.append(actor+' Readyเพื่อโจมตีเพิ่ม')
                elif typ=='damage':
                    damage.append(('Zane','Charo')[e['source']]+'→'+('Zane','Charo')[e['target']]+' '+str(e['amount'])+' '+e['kind'])
                    hp[e['target']]=e['hp'];energy[e['target']]=e['energy']
                elif typ in ('turn_end','battle_end'):hp=e['hp'];energy=e['energy']
            if turn==r['turns']:hp=[p['hp'] for p in r['players']];energy=[p['energy'] for p in r['players']]
            out.append(f"| {turn} | {('Zane','Charo')[start['player']]} | {'; '.join(actions) or 'พัก/ผ่าน'} | {'; '.join(damage) or '—'} | {hp[0]} / {hp[1]} | {energy[0]} / {energy[1]} | {grit} |")
        out.append('')
    (HERE/'REPLAYS_TH.md').write_text('\n'.join(out)+'\n',encoding='utf8')

if __name__=='__main__':
    charts();report();to_html();replays()
    print('Created V2 report, HTML, figures and selected replays')
