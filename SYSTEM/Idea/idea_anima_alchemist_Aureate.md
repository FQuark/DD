# Devoted to Chrysopoeia, Aureate

สถานะ: ร่างไอเดียสำหรับออกแบบระบบและตัวละคร

วันที่บันทึก: 17 พฤศจิกายน 2026

## แนวคิด

- **Attribute: Anima** — ใช้ Ars เป็นแกนของการเล่น
- **Mastery: Alchemist** — ใช้ Ars ผลิต Base Substance แล้ว Transmute วัตถุดิบเพื่อคอมโบต่อ
- Base Substance อยู่ในมือ มีทางเลือกใช้เพื่อจั่ว หรือทิ้งเป็นคอสต์ Transmute

## Duelist

**Devoted to Chrysopoeia, Aureate**

| POW | DEF | HP | CL | CP | HC | EG | SL |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4 | 2 | 40 | 12 | 4 | 1 | 2 | 4 |

### Ability

ครั้งแรกของแต่ละเทิร์น เมื่อคุณสั่งใช้งาน Substance Ars สร้างการ์ด **Base Substance** หนึ่งใบในมือของคุณ

## Base Substance และ Transmute

### Base Substance

- **Type:** Normal Ars
- **User:** All
- **Cost:** 0
- **Ability:** จั่วการ์ด 1 ใบ

### Transmute (X)

จ่ายด้วยการทิ้ง Base Substance จากมือ X ใบ

ผู้ใช้ยืนยันว่า **Transmute (1) จ่ายด้วยการทิ้ง Base Substance 1 ใบ** การ์ดที่ทิ้งเข้า Spent ตามกติกาการทิ้งเดิม

## Skill และ Ultimate

### Skill 1

**Cooldown:** 1

ในเทิร์นนี้ คุณสามารถใช้ Substance Ars เพิ่มได้อีก 1 ใบ

### Skill 2

**Cooldown:** 2

ค้นหา Substance Ars จากเด็คของคุณขึ้นมือ 1 ใบ แล้วสับกอง

หากคุณไม่มี Base Substance ในมือ สร้าง Base Substance 1 ใบในมือของคุณ

### Skill 3

**Passive**

เทิร์นละครั้ง เมื่อคุณ Transmute จั่วการ์ด 1 ใบ

### Ultimate

- **Cooldown:** 1
- **Cost:** Energy 10 และ Transmute (1)
- **Ability:** สร้างความเสียหายเวท 5 แก่ดูเอลลิสต์ของอีกฝ่าย

## Core Ars

### Moon Substance

- **Type:** Normal Ars
- **User:** Anima
- **Cost:** Transmute (1)
- **Ability:** เลือกการ์ดที่หมอบอยู่ใน Act Zone 1 ใบ ทำลายมัน จากนั้น [Reset]

### Living Substance

- **Type:** Normal Ars
- **User:** Anima
- **Cost:** 0
- **Ability:** สร้าง Base Substance ในมือ 1 ใบ จากนั้น [Reset]

### Fool's Substance

- **Type:** Normal Ars
- **User:** Anima
- **Cost:** Transmute (1)
- **Ability:** สร้างความเสียหายปกติ 4 แก่ดูเอลลิสต์ของอีกฝ่าย

### Morning Star Substance

- **Type:** Normal Ars
- **User:** Anima
- **Cost:** 0
- **Ability:** เลือกหนึ่งอย่าง จนกระทั่งเริ่มต้นเทิร์นถัดไปของคุณ ดูเอลลิสต์ของคุณได้รับ POW +2 หรือ DEF +1

## Reset

หลังจากผลของความสามารถทำงาน คืนโควตาการใช้งานของการ์ดประเภทนั้น

รายละเอียดการคืนโควตาปกติกับโควตา Substance เพิ่มเติมจาก Skill 1 ยังต้องกำหนดให้ชัด

## คอมโบที่ยกตัวอย่างในแชท

### Living → Moon → Ultimate

เงื่อนไข: มี Energy 10, ยังใช้โควตา Skill/Ultimate ได้, มีเป้าหมายการ์ดหมอบให้ Moon และมีพื้นที่มือพอรับการ์ดที่สร้าง/จั่ว

| ขั้นตอน | ผล | Base เหลือ |
| --- | --- | --- |
| Living Substance | Ability สร้าง Base 1 ใบ และผลของ Living สร้างอีก 1 ใบ จากนั้น Reset | 2 |
| Moon Substance | ทิ้ง Base 1 ใบเพื่อจ่าย Transmute จั่ว 1 ใบจาก Passive ทำลายการ์ดหมอบ 1 ใบ แล้ว Reset | 1 |
| Ultimate | จ่าย Energy 10 และทิ้ง Base 1 ใบ สร้างความเสียหายเวท 5 | 0 |

- Ability สร้าง Base ทำงานครั้งเดียวตอน Living
- Passive จั่วจาก Transmute ทำงานครั้งเดียวตอน Moon จึงไม่จั่วซ้ำตอน Ultimate
- หลัง Ultimate ยังเหลือโควตา Ars ที่ Moon คืนมา เพราะ Ultimate ใช้โควตา Skill/Ultimate
- ยังเข้าสู่การโจมตีตามปกติได้ หากเกมยังดำเนินอยู่

### Morning Star → Skill 1 → Substance ที่จ่าย Transmute

| ขั้นตอน | ผล |
| --- | --- |
| Morning Star Substance | ได้ POW +2 หรือ DEF +1 พร้อม Base 1 ใบจาก Ability |
| Skill 1 | ใช้ Substance Ars เพิ่มได้อีก 1 ใบในเทิร์นนี้ |
| Substance ที่มีคอสต์ Transmute | ทิ้ง Base เพื่อจ่ายคอสต์ จั่ว 1 ใบจาก Passive แล้วทำผลของ Ars |

- หากใบถัดไปเป็น Moon จะ Reset เพื่อเปิดทางเล่นต่อ
- บัฟจาก Morning Star ยังคงอยู่สำหรับการต่อสู้
- Skill 1 ใช้โควตาร่วมกับ Ultimate จึงเลือกใช้ Skill 1 เพื่อขยายคอมโบแทนการเปิด Ultimate ในเทิร์นนั้น

## ประเด็นที่ยังเปิดอยู่

- นิยาม Substance Ars ให้ชัดว่า Base Substance นับรวมสำหรับ Ability และโควตาเพิ่มเติมจาก Skill 1 หรือไม่
- วิธีคืนโควตาด้วย Reset เมื่อมีทั้งโควตา Ars ปกติและโควตา Substance เพิ่มเติม
- หากใช้กฎมือสูงสุด 5 ใบเดิม การสร้าง Base และการจั่ว/ค้นหาอาจล้นมือ ต้องคำนึงถึงลำดับการทำงาน

หมายเหตุ: ร่างนี้ใช้ Base Substance ในมือเป็นวัตถุดิบ แยกจากร่างก่อนหน้าที่ใช้ Failed Subject และ Counter บน Act Zone
