I wrote `/tmp/ple/deliverables.txt`. It lists one path, because the instruction asks for a single file: `/filesystem/final_batch4__electrical_task8_electrical_specs__blind/output/submission.zip`. Nothing is pending. I rebuilt everything from the saved scripts and repackaged it, and every file in the zip matches the latest build. The zip (169,745 bytes) passes an integrity test, every docx part is well-formed, and the workbook opens. My own checker, `verify.py`, reports 595 checks and 0 failures; no official verifier was available.

**Contents of `submission.zip`**
- **`specs/`** – one docx per section listed in SOW 3.9, edited from the UFGS masters under their UFGS numbers and titles: `Section_26_05_73.docx`, `Section_26_20_00.docx`, `Section_26_24_13.docx`, `Section_26_32_15.docx`, `Section_26_36_23.docx`, `Section_26_51_00.docx`.
- **`design_basis.xlsx`** – the seven required sheets plus three supporting ones (cumulative voltage drop, building lighting power density, step-load basis). The Register has 110 rows, each with document, clause and value; there are 32 Findings, each with a correction.

**Key results**
- **Feeders** (FDB-01 method, all copper):
  - Service: 3 sets of 600 kcmil in 4 in PVC Schedule 40, 1,260 A, voltage drop 1.57 %, fill 33.3 %.
  - HM1: 350 kcmil, 310 A.
  - ATS-L: #4 and T-2A: #2, both sized up because UFC 3-520-01 requires 60 °C ampacity for circuits of 100 A or less.
  - LE1: #1 in 1.5 in EMT; the model's 1.25 in raceway cannot meet ampacity, voltage drop and fill together (finding).
  - Generator feeders: GEN-ATSL #4 (1.45 % drop), GEN-ATSE 4/0 (1.32 %).
  - Every feeder meets 3 % drop (2 % on emergency feeders) and 40 % fill.
- **Minimum short-circuit ratings** (UP-4410 Rev 2 utility data), calculated → specified:

| Bus | Calculated | Specified |
|---|---|---|
| MSB | 16.04 kA | 18 kA |
| H1A | 14.29 kA | 18 kA |
| ATS-E | 14.31 kA | 18 kA |
| HM1, H2A, HE1, ATS-L | 9.95–13.51 kA | 14 kA |
| 208 V panelboards | 2.78–5.75 kA | 10 kA |

  All are fully rated; series ratings are not permitted.
- **Breaker settings** (long-time pickup no higher than the ampacity of the conductors protected): MSB main 1,250 A; LP1A 312–335 A; LC1 and LE1 125–130 A.
- **Generator step load** (150 kW / 187.5 kVA set):

| Step | Trigger | Starting kVA | Running kVA before | Dip | Recovery |
|---|---|---|---|---|---|
| 1 | ATS-L transfer | 40 | 0 | 2.50 % | 0.80 s |
| 2 | ATS-E transfer, 30 s later | 159.8 | 40 | 9.07 % | 1.33 s |
| 3 | ATS-E timing relay, 10 s after step 2 | 167.0 | 97 | 9.14 % | 1.33 s |

  - Total running load is 115.2 kW of 150 kW.
  - Three steps is the minimum: ATS-E must transfer 30 s after ATS-L (IES-26 10.6), and putting all ATS-E loads in one step gives a 16.9 % dip, over the 15 % limit.
- **Lighting:** all 36 spaces meet their targets; whole-building lighting power density is 0.2605 W/sf against a 0.285 W/sf limit.

**Governing basis:** SOW > UFC/CFR > IES-26 Rev 4 > OPR Rev B, with the stricter lower-tier rule applying where it is not prohibited. Calculation methods are FDB-01, SCB-01 (with UP-4410 Rev 2), PCB-01 and GSB-01. Superseded revisions (OPR Rev A, E-601 Rev B, UP-4410 Rev 1, SCB-01 Table 2) were not used.

**Open issues (each recorded in Findings with its effect)**
- **Site elevation is not stated in any document.** The generator spec requires rated output at the site elevation with derating, and no value was invented. The Government or designer of record must confirm it before advertisement.
- **AHU starters conflict.** SOW Table 1 lists VFDs on AHU-1 and AHU-2, but M-601 schedules them across-the-line. The step load uses M-601, as GSB-01 directs, which is the conservative case. If VFDs are confirmed, two steps would also comply and the generator's nonlinear load rises by about 52 kVA.
- **Engine BMEP limit not specified.** The guide's limit needs engine displacement data that was not furnished, so it was deleted rather than filled with an invented value.
- **Drawing corrections:**
  - E-701 has no circuits for the generator auxiliaries.
  - LP2A has only 7.6 % spare capacity, below the 15 % UFC minimum; this is for the designer of record to decide.
  - E-701 phase imbalance exceeds 5 %.
  - The feeder schedule in 26 20 00 supersedes the E-601 conductor sizes.
- **Model and data corrections:**
  - LE1 raceway size, luminaire quantities and a leftover DEMOLISH run in the coordination model.
  - Suspected PVC area values in RDS-1.
  - Luminaire L4 colour rendering conflict (80 vs 90).
  - E-501 refers to a note 4 that doesn't exist.
- **Document conflicts and corrections:**
  - SOW section titles differ from the UFGS titles.
  - UFC's 60 °C rule versus FDB-01's 75 °C rule.
  - 96 h fuel (OPR) governs over 72 h (IES-26).
  - GSB-01 points to the wrong IES-26 clause for the 10-second restoration.