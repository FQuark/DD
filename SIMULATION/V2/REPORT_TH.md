# Destined Duel — Zane vs Charo เวอร์ชัน 2

วันที่ 12 พฤศจิกายน 2026 · ใช้ CD01_The Unrivaled_2 และ CD02_The Unbound_2 ตามไฟล์ที่ snapshot ไว้
**ผลจากโปรแกรมจำลองและนโยบายบอตที่กำหนด ไม่ใช่ผลผู้เล่นจริง ไม่ใช่ตัวแก้ optimal play และไม่วัดความสนุกหรือเวลาเล่นเป็นนาที**
## 1. ผลหลักที่ควรรู้

- Baseline: Zane แบบ adaptive พบ Charo แบบ balanced จำนวน **4,000 เกม**: Zaneชนะ **14.78%** / Charoชนะ **85.23%** / เสมอ 0 เกม
- ช่วงbootstrap95%ของZaneภายใต้โมเดลนี้: **13.50%–16.03%**; เกมยาวเฉลี่ย **18.05 เทิร์นสลับฝ่าย**
- Zaneเข้าถึงPaybackจริง **98.58%**; เปิดUltimateอย่างน้อยหนึ่งครั้ง **99.68%**; CharoเปิดUltimate **98.05%**
- จุดที่ควรตรวจต่อคือประโยชน์หลังเข้าPaybackและต้นทุนเทิร์นที่พัก: Zaneพักสมัครใจเฉลี่ย **2.50** เทิร์น/เกม และโจมตีเฉลี่ย **6.86** ครั้ง เทียบCharo **8.70** ครั้ง แม้รวมการโจมตีเพิ่มจากUltของZaneแล้ว
- Charoโจมตีคริ **68.43%** เทียบZane **37.36%**; ดาเมจโจมตีต่อครั้งหลังป้องกันรวมการโจมตีดาเมจ0 เท่ากับ **5.55 / 4.15** ตามลำดับ
- เมื่อลอง4แนวZane×3แนวCharo อัตราชนะZaneอยู่ในช่วง **10.33%–14.33%** จึงต้องอ่านผลคู่กับนโยบาย ไม่ใช้baselineค่าเดียวแทนตัวละครทั้งหมด
- รวมทุกเงื่อนไข **22,200 เกม** แยกเก็บในCSV; ไม่รวมทุกเงื่อนไขเป็นwin rateเดียวเพราะกติกา/นโยบายต่างกัน
## 2. เวอร์ชันและขอบเขต

| รายการ | ใช้ในการจำลอง |
| --- | --- |
| Zane | HP44 POW5 DEF3 CP4 HC1 EG0 หลังBasicPOW/DEF; Ultimateคอสต์25 CD3 |
| Charo | HP40 POW5 DEF3 CP6 HC1 EG0 หลังBasicPOW/DEF; Ultimateคอสต์15 CD1 |
| Attack | ฝ่ายละ30ใบ: Normal18 Critical12; ไม่มีSpecial |
| Main | ฝ่ายละ30ใบ: Art10ชื่อ อย่างละ3ตามไฟล์ver2 |
| กติกาเริ่ม | มือ3และMulliganตามheuristic; Energy0; Skill/Ultพร้อม; มือสูงสุด5; Act3 |
| การชดเชย | เริ่มก่อนข้ามDuelครั้งแรก; เริ่มหลังข้ามDrawครั้งแรก |
| โควตา | Skill/Ultimateร่วม1ครั้งต่อผู้เล่นต่อglobal turn; Art1ครั้ง ยกเว้นSwift/Reset |
| เป้าหมาย | ตรวจmatchup การใช้Grit ทรัพยากร การยิงซ้ำ/Checkซ้ำ และความไวต่อคำตัดสิน |

โค้ดถอดข้อความการ์ดด้วยมือ ไม่ใช่ตัวแปลภาษาไทยอัตโนมัติ เก็บต้นฉบับ5ไฟล์และโค้ดที่รันใน `results/source_snapshot/` พร้อมSHA256ในmanifest ไม่มีการแก้กติกาหรือการ์ดต้นฉบับ
ผลv1ก่อนหน้านี้ใช้40Attackและความสามารถคนละชุด ตัวเลขต่างกันจึงไม่ได้แยกผลของการเปลี่ยนตัวละครออกจากการเปลี่ยนกติกากอง ห้ามเรียกผลต่างว่าเป็นผลบาลานซ์ของการ์ดใบใดใบหนึ่ง
## 3. สมมติฐานที่ต้องรู้ก่อนอ่านผล

| หัวข้อ | Baseline | สิ่งที่ทดสอบ/ข้อจำกัด |
| --- | --- | --- |
| Gritแรก | ไม่มีGritที่Startครั้งแรก; เริ่มจาก0 | การไม่มีเทิร์นก่อนหน้าไม่เท่ากับเลือกไม่โจมตี |
| ข้ามDuelโดยกติกา | ฝ่ายเริ่มก่อนได้Gritที่Startตัวเองครั้งถัดไป | ทดสอบไม่นับmandatory skipด้วย |
| Payback | เมื่อGrit≥3 คงอยู่ ไม่ใช้หรือล้างGritหลังบุก | ไม่มีการปรับให้เป็นวงจรcharge-resetเอง |
| Onslaught1 | Readyเพิ่ม1ครั้ง จึงโจมตีได้ไม่เกิน2Battleในเทิร์นUlt | ทุกBattleเปิดหน้าต่างใหม่ แต่ไม่รีเซ็ตโควตาArt/Skill |
| Swift | PaybackPunchใช้ได้แม้Artquotaหมด; ยังเสียไพ่แต่ละใบ | ทดสอบต้องมีโควตาว่างก่อนใช้ แม้ไม่กินโควตา |
| Reflect | ceil(ดาเมจโจมตีที่รับ/2)เป็นfixedNormal แล้วหักDEFและgenericShield | สูตรfixedNormalยังไม่เขียนชัดในกติกา จึงรันdirectและMysticเทียบ |
| Reflect direct | ใช้เฉพาะvariant:ไม่หักDEF แต่ยังให้Energyแก่ผู้รับ | แยกจากMysticเพราะผลต่อEnergyต่างกัน |
| Reflect Mystic | ใช้เฉพาะvariant:ไม่หักDEF และผู้รับไม่ได้Energyจากดาเมจ | genericShieldยังลดได้ |
| Lethal | HP0แพ้ก่อนใช้Reflect; FatigueหลังจบBattle | HP/fatigueแพ้ทั้งคู่พร้อมกันให้เสมอ |
| EnergyTribute3 | จ่ายEnergy3ก่อนDraw the String; ต้องมีพอ | นิยามกลางยังไม่มี จึงเปิดเผยการตีความนี้ |
| ShufflePassive | คำสั่งสับจากเอฟเฟกต์/คอสต์แต่ละครั้งให้CP1สะสมถึงจบglobal turn | ไม่นับSetup/Mulliganหรือจำนวนครั้งที่คนriffleไพ่ |
| Reset | คืนโควตาปกติArt แต่ไม่คืนการ์ดและไม่จั่ว | ไม่สะสมโควตาเกิน1 |
| โล่ | generic/NormalShieldแยกประเภท อยู่จนถูกใช้และซ้อนกันได้ | NormalShieldไม่ลดReflectซึ่งไม่ใช่NormalAttack |
| Cooldown | ลดถึง0ยังDown ต้องRefreshครั้งถัดไป; TimeWarpเฉพาะSkill | รันTimeWarpReadyทันทีเป็นทางเลือก |

ข้อสำคัญ: “ดาเมจปกติ” กับ “การโจมตีปกติ” เป็นคนละอย่าง จึงไม่มีการใช้Normal_Attack_ShieldไปลดReflectโดยอัตโนมัติ
## 4. นโยบายบอตและข้อมูลที่ใช้

เป็นheuristicที่เปิดเผย ไม่มีการฝึกหรือหาท่าที่ดีที่สุดทุกเกม ประเมินสถานการณ์จากข้อมูลบนสนาม ความน่าจะเป็นจากจำนวนคริที่นับได้ และtopที่การ์ดเปิดเผยให้เห็น ไม่ใช้ลำดับไพ่คว่ำในการตัดสินใจ
| Zane policy | แนวทาง |
| --- | --- |
| rush | ให้ความสำคัญกับการโจมตี ไม่ตั้งใจรอGrit |
| charge | ยอมพักเพื่อGrit3ก่อนกลับมาบุก |
| adaptive | ตัดสินใจพักหรือโจมตีตามHP/ทรัพยากร/ความกดดันและโอกาสปิดเกม |
| alternate | อีกแนวทางพักสลับบุก เพื่อสำรวจว่าต้องรอรวดเดียวหรือไม่ |

Charoใช้aggressive/balanced/defensive เปลี่ยนน้ำหนักรุก-รับในนโยบายเดียวกัน ไม่ใช่ระดับฝีมือมนุษย์ รายละเอียดเงื่อนไขและค่าน้ำหนักจริงอ่านใน `engine.py` และ `rules_review.md`; ชื่อpolicyเป็นคำอธิบายย่อเท่านั้น
รองรับลำดับการ์ดตามนโยบายในMain, Call, หน้าต่างหลังCheck และหลังBattle แต่ไม่ได้สำรวจทุกChainที่เป็นไปได้ การจัดลำดับArtกับSkillมีผลต่อการเสียโอกาส การเตรียมการ์ดและการใช้ทรัพยากรของบอตยังอาจด้อยกว่ามนุษย์
## 5. แผนทดลองและความไม่แน่นอน

| ชุด | seed pairs | เกม | Zane / Charo |
| --- | --- | --- | --- |
| baseline | 2000 | 4000 | adaptive / balanced |
| policy_rush_aggressive | 300 | 600 | rush / aggressive |
| policy_rush_balanced | 300 | 600 | rush / balanced |
| policy_rush_defensive | 300 | 600 | rush / defensive |
| policy_charge_aggressive | 300 | 600 | charge / aggressive |
| policy_charge_balanced | 300 | 600 | charge / balanced |
| policy_charge_defensive | 300 | 600 | charge / defensive |
| policy_adaptive_aggressive | 300 | 600 | adaptive / aggressive |
| policy_adaptive_balanced | 300 | 600 | adaptive / balanced |
| policy_adaptive_defensive | 300 | 600 | adaptive / defensive |
| policy_alternate_aggressive | 300 | 600 | alternate / aggressive |
| policy_alternate_balanced | 300 | 600 | alternate / balanced |
| policy_alternate_defensive | 300 | 600 | alternate / defensive |
| reflect_mystic | 1000 | 2000 | adaptive / balanced |
| reflect_direct | 1000 | 2000 | adaptive / balanced |
| forced_skip_no_grit | 500 | 1000 | adaptive / balanced |
| timewarp_ready_immediately | 500 | 1000 | adaptive / balanced |
| swift_requires_unused_quota | 500 | 1000 | adaptive / balanced |
| holdout_rush | 500 | 1000 | rush / balanced |
| holdout_charge | 500 | 1000 | charge / balanced |
| holdout_adaptive | 500 | 1000 | adaptive / balanced |
| holdout_alternate | 500 | 1000 | alternate / balanced |

แต่ละseedรันสองครั้งสลับฝ่ายเริ่มก่อน; ใช้สตรีมสุ่มแยกผู้เล่น seedซ้ำระหว่างชุดเพื่อจับคู่เปรียบเทียบ แต่การสับที่เกิดต่างกันจะทำให้ลำดับสุ่มภายหลังแยกกันได้
CIใช้percentilebootstrap800ครั้ง โดยสุ่มเป็นกลุ่มseed-pair ไม่ถือว่าเกมสลับเริ่มเป็นข้อมูลอิสระกัน การเปรียบเทียบvariantใช้baselineบนseedชุดเดียวกันเท่านั้น ส่วนholdoutใช้seedอีกช่วงที่ไม่ได้ใช้กับชุดหลัก
CIวัดความสุ่มภายใต้บอตและกติกาที่ตรึงไว้ ไม่รวมความผิดพลาดของโมเดล การทดลองย่อยจำนวนมากเป็นexploratoryและไม่ได้ปรับmultiple comparisons อย่าเรียกตัวเลขในช่องที่สูงสุดว่าเป็นกลยุทธ์ที่ดีที่สุดโดยไม่มีการทดสอบเพิ่มเติม
## 6. ผลหลักแยกฝ่ายเริ่มก่อนและความยาวเกม

| ตัวชี้วัด | ผล |
| --- | --- |
| Zaneชนะ / Charoชนะ / เสมอ | 591 / 3409 / 0 |
| Zanewin rateและ95%CI | 14.78%; 13.50%–16.03% |
| Zaneเริ่มก่อน / เริ่มหลัง | 18.30% / 11.25% |
| ผู้เริ่มก่อนชนะ | 53.53%; CI 52.58%–54.60% |
| เทิร์นเฉลี่ย±SD | 18.05 ± 3.43 |
| P10 / Median / P90 | 14 / 18 / 23 |
| สั้นสุด / ยาวสุด | 10 / 31 |
| เหตุจบเกม | {"hp": 4000} |
| HPผู้ชนะเฉลี่ย | 11.74 |

เทิร์นนับผู้เล่นหนึ่งคน รวมเทิร์นสุดท้ายที่อาจจบระหว่างMain/Battle ไม่ใช่หนึ่งรอบสองคน และไม่มีการอนุมานเวลาเป็นนาที อัตราเริ่มก่อนใกล้50%เพียงอย่างเดียวยังไม่ยืนยันว่าการชดเชยเหมาะสมสำหรับมนุษย์
## 7. ผลเมื่อเปลี่ยนวิธีเล่น

| Zane \ Charo | aggressive | balanced | defensive |
| --- | --- | --- | --- |
| rush | 12.00% | 10.33% | 12.00% |
| charge | 14.33% | 13.17% | 12.00% |
| adaptive | 14.00% | 12.83% | 12.67% |
| alternate | 13.50% | 13.17% | 11.50% |

ตารางเป็นอัตราชนะZane แต่ละช่อง600เกม/300seed-pairsจากช่วงseedเดียวกัน
| Zane vs balanced Charo | Zaneชนะ | ถึงPayback | Paybackแรกown turn | HPตอนPaybackแรก | พักสมัครใจ/เกม | Ult/เกม | เทิร์นเฉลี่ย |
| --- | --- | --- | --- | --- | --- | --- | --- |
| rush | 10.33% | 0.00% | — | — | 0.00 | 1.02 | 15.73 |
| charge | 13.17% | 100.00% | 4.00 | 28.31 | 2.50 | 1.01 | 18.16 |
| adaptive | 12.83% | 99.00% | 4.38 | 26.42 | 2.50 | 1.02 | 18.11 |
| alternate | 13.17% | 93.17% | 6.25 | 16.81 | 2.50 | 1.03 | 18.09 |

การเข้าถึงPaybackและชนะเป็นข้อมูลร่วม ไม่ใช่หลักฐานว่าPaybackทำให้ชนะ ผู้ที่รอดนานกว่าย่อมมีโอกาสเข้าถึงมากกว่า และการเลือกพักก็เปลี่ยนทรัพยากรกับเวลาที่อีกฝ่ายมี
HPและown turnของPayback/Ultเฉลี่ยเฉพาะเกมที่ได้ใช้งานจริง ส่วนจำนวนใช้ต่อเกมเฉลี่ยทุกเกม จึงมีตัวหารต่างกัน นโยบายrushยังได้Gritจากmandatory skipเมื่อเริ่มก่อน แต่ไม่ตั้งใจรอสะสมจน3
## 8. ตรวจบนseedชุดแยก

| Zane policy vs balanced | เกมHoldout | Zaneชนะ | 95%CI | เทิร์นเฉลี่ย |
| --- | --- | --- | --- | --- |
| rush | 1000 | 12.70% | 10.40%–15.10% | 15.42 |
| charge | 1000 | 13.40% | 11.20%–15.70% | 17.88 |
| adaptive | 1000 | 13.20% | 10.90%–15.40% | 17.92 |
| alternate | 1000 | 11.70% | 9.70%–13.80% | 17.45 |

Holdoutรันแผนทั้ง4ที่ประกาศไว้ล่วงหน้า ไม่ได้เลือกเพียงpolicyที่ได้ผลสวยที่สุดจากชุดหลัก ข้อมูลชุดแยกช่วยตรวจความไวต่อseed แต่ยังใช้engineและheuristicเดียวกัน จึงไม่ยืนยันความสมดุลเมื่อมนุษย์เล่น
![Policies and assumptions](results/policy_and_assumptions.png)
## 9. คำตัดสินกติกาเปลี่ยนผลเท่าไร

| ทางเลือก | Baselineseedเดียวกัน | Zaneชนะทางเลือก | ผลต่างจุดเปอร์เซ็นต์ | 95%CIผลต่าง | เทิร์นเฉลี่ย |
| --- | --- | --- | --- | --- | --- |
| Reflectไม่หักDEFแต่ให้Energy | 13.70% | 35.20% | +21.50 | +19.65 ถึง +23.65 | 17.01 |
| ReflectMysticไม่ให้Energy | 13.70% | 39.25% | +25.55 | +23.50 ถึง +27.70 | 17.36 |
| mandatory skipไม่ให้Grit | 13.60% | 8.70% | -4.90 | -6.90 ถึง -3.20 | 18.30 |
| TimeWarpReadyทันทีเมื่อCD0 | 13.60% | 14.10% | +0.50 | +0.10 ถึง +1.00 | 18.19 |
| Swiftต้องยังมีArtquotaว่าง | 13.60% | 11.20% | -2.40 | -3.70 ถึง -1.10 | 18.17 |

NormalReflect baselineเป็นการอนุมานสูตรfixed damageจากข้อความปัจจุบัน ส่วนdirect/Mysticเป็นทางเลือกให้เห็นความเสี่ยงด้านการตีความ ไม่ใช่การแก้การ์ดที่นำไปใช้แทนต้นฉบับโดยไม่แจ้ง แต่ละแถวใช้จำนวนseedตามแผน จึงต้องเทียบbaselineจำนวนเท่ากัน ไม่หักลบกับ4,000เกมหลักโดยตรง
| Reflectแบบใด | ใช้Reflect/เกม | ดาเมจReflect/เกม | CharoเคยเปิดUlt | HPCharoตอนUltแรก |
| --- | --- | --- | --- | --- |
| baseline | 1.74 | 3.20 | 98.05% | 22.99 |
| reflect_direct | 2.44 | 9.71 | 99.80% | 21.65 |
| reflect_mystic | 2.47 | 9.78 | 96.40% | 16.24 |

## 10. ดาเมจ พลังงาน และสถานะในbaseline

| ตัวละคร | โจมตี/เกม | ดาเมจโจมตี/ครั้ง | คริ/ครั้ง | โจมตีดาเมจ0 | Attackเหลือเฉลี่ย |
| --- | --- | --- | --- | --- | --- |
| Zane | 6.86 | 4.15 | 37.36% | 14.45% | 21.71 |
| Charo | 8.70 | 5.55 | 68.43% | 24.98% | 21.94 |

| ตัวละคร | เคยเปิดUlt | Ult/เกม | Ultแรกown turn | HPตอนUltแรก | Energyล้น/เกม | ฮีล/เกม |
| --- | --- | --- | --- | --- | --- | --- |
| Zane | 99.68% | 1.01 | 6.18 | 17.72 | 5.40 | 2.48 |
| Charo | 98.05% | 1.41 | 6.70 | 22.99 | 5.06 | 2.23 |

| ตัวละคร | มือท้ายเทิร์นเฉลี่ย | ท้ายเทิร์นมือว่าง | Actเต็ม | ไพ่ล้นมือ/เกม | Art/เกม | SkillรวมUlt/เกม |
| --- | --- | --- | --- | --- | --- | --- |
| Zane | 2.37 | 3.80% | 1.02% | 0.15 | 11.80 | 9.41 |
| Charo | 2.71 | 1.81% | 0.15% | 0.19 | 9.65 | 9.13 |

| CharoจัดกองและCheck | ค่า |
| --- | --- |
| Shuffleคำสั่ง/เกม | 9.71 |
| Shuffle/own turn | 1.06 |
| DrawStringใช้/เกม | 0.55 |
| พบคริจากreroll | 37.78% |
| Resetเกิด/เกม | 0.45 |
| CriticalคืนจากSpent/เกม | 1.84 |
| Energyที่จ่ายDrawString/เกม | 1.65 |

ดาเมจเป็นค่าหลังลดทอนก่อนจำกัดด้วยHPที่เหลือ จึงรวมoverkillและอาจมีHPติดลบ มือว่าง/Actเต็มใช้เฉพาะown turnที่บันทึกท้ายเทิร์นสำเร็จ ไม่รวมเทิร์นจบเกม Shuffleเป็นคำสั่งในเกม ไม่นับSetup และไม่เท่ากับจำนวนครั้งที่คนสับจริง
![Tempo and Payback](results/tempo_payback.png)
## 11. ใช้การ์ดใบไหนบ่อย

Charoแบบbalancedในbaselineใช้Calmเฉลี่ย 3.09 ครั้ง/เกม, Breeze 3.03 และRetrieving 1.60 นโยบายนี้จึงยังเลือกสกิลรุกและรับหลายแบบ แต่ความถี่ดังกล่าวไม่ยืนยันว่าผู้เล่นมนุษย์เห็นทางเลือกที่มีความหมายเหมือนกัน
### Zane

| ประเภท | ชื่อ | ครั้ง/เกม |
| --- | --- | --- |
| skill | That was a warm-up | 3.94 |
| skill | Fair and Square | 2.72 |
| skill | Super Reflect | 1.74 |
| skill | The Built Different | 1.01 |
| art | Bring It All | 1.43 |
| art | Consecutive Punches | 1.45 |
| art | Path of the Unrivaled | 1.38 |
| art | Stay Steed | 1.41 |
| art | A Moment of Blink | 0.09 |
| art | Emergency Guard | 1.41 |
| art | Power Surge | 1.39 |
| art | First Aid Kit | 1.25 |
| art | Time Warp | 1.03 |
| art | Adrenaline Rush | 0.98 |

### Charo

| ประเภท | ชื่อ | ครั้ง/เกม |
| --- | --- | --- |
| skill | Calm the Breath | 3.09 |
| skill | Retrieving Arrows | 1.60 |
| skill | Breeze Steps | 3.03 |
| skill | From this range, I never miss! | 1.41 |
| art | Tactical Retreat | 1.20 |
| art | Draw the String | 0.55 |
| art | Reposition | 1.17 |
| art | Rusted Arrow | 0.34 |
| art | Focus | 1.28 |
| art | Emergency Guard | 1.22 |
| art | Power Surge | 1.26 |
| art | First Aid Kit | 1.14 |
| art | Time Warp | 0.61 |
| art | Adrenaline Rush | 0.88 |

ความถี่ใช้งานขึ้นกับการจั่วถึง นโยบาย โควตา และการรอดชีวิต ไม่ใช่มูลค่าเชิงเหตุของการ์ด ไม่ใช้win rateเฉพาะเกมที่เปิดUltเป็นหลักฐานว่าUltทำให้ชนะ
ข้อกังวลเรื่องมือแห้งยังไม่เด่นในนโยบายนี้: Charoท้ายown turnมือว่าง 1.81% และมีไพ่เฉลี่ย 2.71 ใบ อย่างไรก็ตามMulligan การเก็บArtและการจั่วของมนุษย์อาจทำให้ผลต่างออกไป
## 12. กลไกที่ตรวจด้วยคณิตศาสตร์อิสระ

| เงื่อนไขเริ่มต้น ไม่มีArt/โล่อื่น | ค่าที่ควรได้ |
| --- | --- |
| ZaneโจมตีเทียบDEF3 | Normal2/Critical6; mean3.6 |
| CharoโจมตีเทียบDEF3 | Normal2/Critical8; mean4.4 |
| CharoCalm | P(C)=.4+.6×.4=.64; mean=.4×9+.6×(.4×9+.6×2)=6.48 |
| CharoBreezeเก็บC สับN | mean6.08; ได้NormalShield3ในแขนงสับ60% |
| CharoUltimate | shuffleCP1 แล้วจัดคริ:5+(6+1)−3=9 |
| CharoUlt+Focus | 9+3=12 |
| ZanePaybackWarmup | Normal4/Critical8; mean5.6; DEFเพิ่ม2 |
| ZanePaybackUlt | Normal3/Critical7ต่อครั้ง; สองครั้งmeanรวม9.2 หากไม่จบก่อนและไม่มีการตอบโต้ |

นี่เป็นค่าก่อนการตอบโต้และก่อนองค์ประกอบกองเปลี่ยน ไม่ใช่ดาเมจเฉลี่ยจริงทั้งเกม และไม่ใช่win rateจากการคำนวณตรง ๆ
## 13. ประเด็นที่ควรเอาไปถามผู้เล่นจริง

| ประเด็น | สิ่งที่ควรสังเกต |
| --- | --- |
| ZaneรอGrit | ผู้เล่นรู้สึกว่าพักเพื่อเตรียมสวน หรือเสียเทิร์นโดยไม่มีทางเลือก? รอดถึงPaybackบ่อยไหม? |
| NormalShield vs คริCharo | การสะสมโล่ช่วยให้รอได้จริงหรือถูกคริผ่านจนผู้เล่นไม่เห็นคุณค่า? |
| UltZane25 | HPตอนเปิดเหลือเท่าไร? เลือกเปิดแทนWarmupเพราะหวังปิดเกม หรือรู้สึกต้องกดเมื่อเต็ม? |
| Reflect | ผู้เล่นเข้าใจว่าถูกDEFลดหรือไม่? การสวนเพิ่มEnergyให้อีกฝ่ายเปลี่ยนจังหวะUltไหม? |
| CharoเลือกArt | ใช้Focusล่วงหน้าหรือเก็บโควตาDrawString มีเหตุผลที่ต่างกันตามสถานการณ์ไหม? |
| Charoจัดกอง | รู้สึกควบคุมได้มากขึ้นหรือเสียเวลาสับ? จับเวลาจริงและนับคำสั่งสับควบคู่กัน |
| Reset/Swift | ผู้เล่นจำได้ไหมว่าคืนโควตาแต่ไม่คืนไพ่ และBattleใหม่ไม่คืนโควตา? |
| มือว่าง | หลังคอมโบหรือจัดกอง ผู้เล่นยังมีทางเลือกให้เล่นหรือไม่? |

ผลจำลองไม่สามารถตอบความสนุก ความยากในการสอน เวลาคิดจริง หรือความผูกพันกับตัวละครได้ ควรสลับคนเล่นตัวละครและฝ่ายเริ่มก่อนในการเทสจริง เพื่อแยกฝีมือคนออกจากmatchup
## 14. วิธีรันทวนและแฟ้มประกอบ

ผ่านunit/regressiontests65ข้อก่อนรันเต็ม รวมconservation sweep64เกม ตรวจNormal/CriticalและMainไม่สร้างหรือสูญหายผิดกติกา รวมถึงreroll, Onslaught, Swift/Blink, cooldown, Energy/มือ/ActและReflectทุกแบบ การผ่านเทสยืนยันกรณีที่ตรวจภายใต้สมมติฐาน ไม่ได้พิสูจน์ว่ากฎทุกกรณีหรือกลยุทธ์ทุกแบบถูกครอบคลุม
```powershell
python -m unittest discover -s SIMULATION/V2 -p "test_*.py" -v
python SIMULATION/V2/run_experiment.py
python SIMULATION/V2/build_report.py
```
| ไฟล์ | เนื้อหา |
| --- | --- |
| REPORT_TH.md / REPORT_TH.html | รายงานนี้ |
| REPLAYS_TH.md | เกมตัวอย่างที่เลือกด้วยกฎความยาวและผู้ชนะ |
| results/replays.json | event traceเต็มพร้อมseed/Config |
| results/games.csv | ผลดิบครบ22,200เกม |
| results/summary.json | สรุปทุกเงื่อนไขพร้อมCI |
| results/experiment_plan.json | แผนจำนวนseedและConfig |
| results/manifest.json / source_snapshot/ | hashesและต้นฉบับที่ตรึงไว้ |
| rules_review.md / ENGINE_NOTES.md | ตรวจข้อความและสมมติฐานโดยอิสระ พร้อมสูตรนโยบายจริง |
| engine.py / run_experiment.py / test_engine.py | ตัวจำลอง ชุดทดลอง และunit/regressiontests |

ไฟล์quick_resultsเป็นsmoke testระหว่างพัฒนา ไม่ใช่ชุดที่รายงานนี้ใช้อ้างอิง แพ็กเกจไม่รวมผลv1และไม่แก้ผลv1เดิม
