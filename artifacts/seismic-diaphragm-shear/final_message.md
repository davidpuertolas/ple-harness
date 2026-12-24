Everything is complete and final; nothing is pending. `/tmp/ple/deliverables.txt` lists eight paths:
- the graded zip;
- the five files it contains (byte-for-byte identical to the copies in `/tmp/ple/deliv/`);
- `/tmp/ple/requirements.md` and `/tmp/ple/verify.py`.

All of them exist and are non-empty. The final run of my own verifier reads the zip back and passes all 177 checks with no failures. There is no official verifier for this task, so these are my own checks only.

**Delivered:** `/filesystem/final_batch4__structural_task6_seismic_diaphragm_shear__blind/output/submission.zip`, with five files at its root: `design_record.json`, `diaphragm_plan.dxf`, `seismic_calculations.xlsx`, `constraint_register.xlsx` (85 rows) and `design_basis.md`. They follow the template keys, sheets and layers, and the package is LRFD throughout.

**Basis:**
- **Governing documents:** SDC-02 Rev 2, the DAP-2 Rev 1 analysis protocol (envelope of flexible, rigid and semi-rigid behaviour, as the peer review PR-07 requires), and ASCE 7-22, with UFC Table 3-1 as the coefficient table.
- **Not used:** everything in `90_archive` and GEO-2019-118, which is superseded and covers another parcel.
- **Seismic parameters:** Risk Category III (Ie = 1.25) and Site Class D give SDS 0.44 and SD1 0.24, so seismic design category D.
- **Geometry:** taken from the as-built scan, the erection log and RFI-041.

**Key results:**
- **Base shear:** T = 0.243 s, Cs = 0.1375, W = 2,270.5 k, V = 312.2 k.
- **Diaphragm force:** 198.9 k (1,105 plf) for E-W loading and 227.2 k (947 plf) for N-S loading.
- **Wall anchorage:** Fp = 858 plf with ka = 2.0; the parapet transfers 316 plf to the roof.
- **Wall system:** intermediate precast shear walls, R = 4, Ω0 = 2.0, Cd = 4. This is the cheapest system permitted in category D.
- **Worst wall line forces:** S 162.8 k, N 176.2 k, W 168.8 k, E 169.2 k.

**Design:**

| Element | Choice |
|---|---|
| Deck attachment | P5 in Z1, Z3, Z5, Z6, Z9, Z10; P4 in Z4, Z8, Z12; P3 in Z2, Z11; P2 in Z7 |
| Chords and collectors | All 20 lines provided: C1, except C2 on CH-S, CH-N and DR-S2 |
| Panel joints | No joint connectors (each panel acts on its own) |
| Base tie-downs | BA2 on every panel |
| Wall anchors | WA2 at 10 ft on S/N; at 6 ft on W/E, at the joist seats |
| Erection bracing | 16 kip braces at 10 ft |

**Governing checks:**

| Check | D/C | Where |
|---|---|---|
| Diaphragm deflection (3.87 in vs 4.0 in) | 0.97 (0.98 with Ax at its 3.0 cap) | Erection stage, N-S loading |
| Deck shear | 0.945 | Zone Z8 |
| Wall anchors | 0.86 | S and N walls |
| Base tie-downs | 0.83 | Pier S2 |
| Chords | 0.80 | CH-S |

**Cost:** $352,308 against the $395,000 cap, which is 89.2% and leaves a $42,692 margin. A full search of the cheaper deck combinations found nothing more than $330 cheaper.

**Open issues** (also recorded in the narrative):
1. **Ax in the erection case:** DAP-2 doesn't define it for the detached E wall. I used the conservative reading, and the design also holds at the 3.0 cap. If the Engineer of Record accepts excluding the detached wall, the deck could drop by about $6,400.
2. **Chord capacities:** no project document gives them. I used AISC 360-22, taking the lower of two buckling rules for single angles. That puts C2 on three lines at $4,500 extra; on the less conservative rule alone, C1 would pass at D/C 0.98.
3. **Panel count:** the shop-ticket panel widths don't fit the erected piers. Cost is based on the 81 erected panels; the alternative split gives 79, about $5,500 less.
4. **RFI-041 wording:** the question names panel S-12, but the scan shows the shift at D-3/D-4. I followed the scan.
5. **W/E anchor spacing:** 10 ft would save about $4,100, but S-201 note 4 makes the joist seats the anchor points, so the anchors stay at 6 ft.