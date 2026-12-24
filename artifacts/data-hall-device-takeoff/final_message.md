I've written `/tmp/ple/deliverables.txt`, and the submission is complete; nothing is left to do. There was no external verifier (blind variant). My own `verify.py` reads the files back out of the zip and runs 447 checks; none fail.

## The files
`/tmp/ple/deliverables.txt` lists three paths. All three exist and hold the final content:
1. `/filesystem/final_batch4__electrical_task17_ec_0205_d100__blind/output/submission.zip` — the deliverable. The archive tests clean and contains exactly the five required files, each identical to the last build:
   - `takeoff.csv` — 17 type marks.
   - `locations.csv` — 141 rows by sheet, type, bay and condition.
   - `bom.csv` — 77 attribution rows and 17 purchase rows.
   - `register.csv` — 23 rows, E-01 to E-22 plus E-04b.
   - `basis.md` — 10 sections.

   Earlier I gave the wrong row counts for two files (151 location rows and 84 attribution rows); the figures above are the actual ones.
2. `/tmp/ple/requirements.md` — the requirements and constraints list.
3. `/tmp/ple/verify.py` — the check script.

## Counts (242 devices)
R1 51, R2 8, R3 8, R4 6, R5 32, R6 4, R7 6, R8 0, J1 38, P1 7, F1 12, F2 4, F3 3, F4 6, F5 30, F6 0, D1 27.

- **Addendum ADD-02:** removes 4 R1 and adds 2 R2 on E-201, bay A1.
- **Devices required by keyed notes but not drawn:**
  - 28 R5, one per cooling unit.
  - 6 R7, one per PDU.
  - 12 F1.
- **Locations and bill:** the device total in `locations.csv` matches the takeoff at 242, and each type's count by condition matches the bill.
- **Damp and two-hour devices:** 13 devices are in damp areas and 29 are in the two-hour partition, each with one firestop pad.
- **Symbols not in the legend:** two, on E-232 bay A4 and E-233 bay C4. They carry no quantity.

## Pricing
- **Basket total: $17,919.61.** Each item is priced at the band rate for its own total required quantity.
- **Purchase value: $21,087.00**, which includes the owner's 5 % spare and rounding up to whole cartons.
- **Cheapest choice:** a code search of all permitted assembly combinations shows this is the lowest. The next cheapest is $17,936.77.

## Governing documents
- **Drawings and addendum:** the revision 2 sheets (2026-07-27) apply, except that ADD-02 (2026-08-07) is later and governs the clouded area.
- **Symbols and mounting:** the E-001 legend is the only symbol definition, and E-002 gives mounting and branch. Receptacles are mounted at 460 mm to centre.
- **Conditions:** A-102 sets the damp areas and wall construction.
- **Assemblies:** spec 26 05 33 §3.2.
- **Spare stock:** 5 % per the owner's requirements.
- **While-in-use hoods:** stated in the basis, with no line carried.

## Open issues (`basis.md` §10)
1. **Cooling-unit count:** the plans show 28 units, but the A-601 schedule and the M-101 table say 16. I used the plans; if the schedules govern, R5 drops by 12.
2. **ADD-02 scope:** I deleted only the R1s. A wider reading would also delete 4 R5 and 1 R6.
3. **P1 on E-201:** it sits on the edge of a damp apron. I read it as DAMP; otherwise it gets one extra firestop pad or a masonry box.
4. **Four R5 in the entry vestibule on E-201:** that area should be drawn empty, but they are not on the enlarged plans, so I counted them once from E-201.
5. **No catalogue item exists** for a damp-listed box, a wet-location plate, the hood, a quadraplex device, a two-device ring or a red R6 device. J1, P1 and F2 in the damp vestibule carry their normal boxes and are flagged for substitution.
6. **Damp-area devices that aren't receptacles:** I read the damp clause (E-13) as covering receptacles only, so J1, P1 and F2 in the vestibule carry no GFCI receptacle. A reviewer who applies it to every damp device would see those three pairs fail.
7. **Smaller readings I made:**
   - The F5 dash pattern differs from the legend symbol.
   - One cooling unit has no duct detector drawn.
   - The A-101 drawings show a different hall size and grid from A-102.
   - E-20's generic price bands differ from the printed per-line breaks.