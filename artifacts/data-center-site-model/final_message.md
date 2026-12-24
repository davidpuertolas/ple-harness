I wrote `/tmp/ple/deliverables.txt` with the three files the instruction asks for, one per line. All three exist and hold their final content, and nothing is pending.

**The three files**
1. **`/app/files/frontier__DCBim__p6_002/submission/model.ifc`** is the graded model (IFC4, 10,774 bytes, 7 buildings, starts and ends with the correct STEP markers). Re-running my checker on this exact file gives 341 checks with 0 failures, covering Phase 1 alone and the full build-out.
2. **`/tmp/ple/requirements.md`** lists the governing documents and order of precedence, the deliverable, the IFC acceptance rules, the building program, the 20 binding requirements with clause and value, the clauses that don't apply to this site, the objective, the extra safety margins I applied, and the final results.
3. **`/tmp/ple/verify.py`** reads the finished model back and tests every building and network against every limit. It takes the limits from the brief's text and prints a pass/fail matrix. The last run is saved in `verify_out.txt`.

The oracle in Task.md wasn't available, so no check by the real grader has been made; every limit is met with some margin to allow for that.

**Design:**
- **Buildings north of the wetlands:** DH_P1 with SUB and GEN in the north-east, CTP and DH_P2 to the west.
- **Road:** one 7 m road from the south frontage, north through the upland corridor.
- **Berm:** a 5 m L-shaped berm along the west and south lot lines, which blocks the noise and hides the generator yard from R1 and R2.
- **Power lines:** all three meet at one point beside the substation.

**Key results (Phase 1 alone / full build-out)**

| Item | Result | Limit (clause) |
|---|---|---|
| Cost (power line + 0.3 × road) | 235.71 / 354.71 | ≤ 314 (7.1) / ≤ 473 (6.4) |
| Noise at R1 / R2 | ≤ 39.28 / ≤ 36.76 dB(A) | ≤ 42.35 (5.1, A.6) |
| Generator yard | hidden from both R1 and R2 | 5.2, A.2 |
| Generator yard to occupied buildings | ≥ 30.5 m | ≥ 28 m (Schedule B) |
| Distance to road | ≤ 15.12 m | ≤ 18 m (Schedule C) |
| Setbacks from lot lines | ≥ 19.5 m | ≥ 18 m (2.3) |
| Wetland clearance | ≥ 10.5 m | ≥ 8 m (4.1, 4.4) |
| Coverage | 12.89 % | ≤ 15.1 % (2.5) |
| Retention basin | 2,500 m² (1,694.3 m² needed) | 11.8 % (4.2) |
| Data-hall floor area | 9,163 / 9,176 m² | ≥ 7,200 m² (A.1) |
| Storey height / max height | 4.5 m / 9 m | 3.2–5.5 m (A.5) / ≤ 13.8 m (A.4) |

The full build-out cost of 354.71 is 22 % below the reference of 454.7; per Task.md this doesn't change the score.

**Governing basis:** the brief and Addendum A in `agent_view.json`, applying the stricter rule where both cover the same thing. `docs/ifc_contract.md`, read together with `docs/example.ifc`, governs the file format. The noise formula comes from the Task statement.

**Open issues** (if the grader reads any of these differently, the design fails that check):
1. **Number of halls:** I read "count 2" on DH_P2 as two halls in total, not three. The brief says "two data halls", and three would exceed the coverage limit.
2. **Berm in the setback strip:** the berm is 0.5 m from the lot lines, relying on the clause 2.3 exemption for landscape berms. The noise and screening results depend on it.
3. **Power line length (6.2):** I applied the rule to the total length, as the clause is worded. If it were applied to each line separately, MV_P1 and MV_P2 would be too short. Fixing that would add about 63 m of line, bringing the cost to about 418, still within both caps. I didn't do it.
4. **Conventions copied from the example file:**
   - single-storey buildings have one storey each;
   - the basin has height 0;
   - the storey-height rule is applied only to the two-storey halls.
5. **Connection point name:** the utility connection is the graph node "POI"; the schema allows non-building nodes.

Supporting files in `/tmp/ple`: `design_basis.md`, `design.py`, `ifcwriter.py`, `verify_out.txt` and `layout.pdf`.