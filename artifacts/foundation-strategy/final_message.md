The foundation package is finished, and nothing is pending. All six files are in `submission.zip`. I re-ran my checker (`/tmp/ple/verify.py`) on the final zip; it reads the files back and ran 1,070 checks across all 36 foundations, the campus programme and the paperwork, with none failing. Its independent cost recomputation agrees with the reported total to the cent. One foundation (CR-P3-F3) was also checked by hand and matches the reported values.

**Recommended programme:** four pads on rammed aggregate piers (CR-P1, P2, P4, P6) and two on spread footings alone (P3, P5). Two rigs are mobilised (P1 + P2, then P4 + P6), costing $80,000. The campus total is **$496,774** at the project unit prices.

| Pad | Decision | Bearing depth | Pad cost | Cost of the other alternative |
|---|---|---|---|---|
| P1 | Piers | 45 in | $94,832 | spread-only $220,813 |
| P2 | Piers | 45 in | $103,150 | spread-only $270,779 |
| P3 | Spread | 45 in | $38,869 | piers $50,116 |
| P4 | Piers | 42 in | $56,145 | spread-only $56,820 |
| P5 | Spread | 45 in | $24,908 | piers $35,107 |
| P6 | Piers | 45 in | $98,871 | spread-only $205,487 |

Pad costs exclude rig mobilisation.

- **Frost:** the current 1981–2010 NOAA product gives 556 °F-days at the county station, above the county letter's 500 threshold, so footings must bear at least 42 in down. The older 1951–1980 edition (416) is superseded.
- **Bearing:** the governing check at every pad, with applied pressure at 0.98–0.999 of the allowable. Factors of safety come from the UFC table by occupancy: 3.5 for P1, P2, P3 and P6, 3.0 for P4, 2.5 for P5.
- **Settlement:** at most 0.99 in against a 1 in limit. The worst differential is 0.935 of the 1/500 limit, at P5 between the last column and the shear wall, which are 5 ft apart.
- **Shear-wall footings:** sliding safety factor is 2.00–2.003 against the 2.0 minimum. Uplift is about 3.4 and overturning above 8, both against 1.5.
- **Aggregate piers:** 30 in piers with a stress ratio of 10. Replacement ratio is 0.333–0.382 against a 0.33 minimum, treatment depth 8–9 ft, and top-of-pier stress at most about 15,300 psf against the 18,000 psf cap. There is one verification test per improved pad.
- **Concrete:** 4,000 psi (w/cm 0.50) at P1, P3 and P4; 4,500 psi (0.45) at P2 and P6 for their sulfate exposure; 5,000 psi (0.40) at P5 for the de-icing apron.

**Open issues, stated in the design basis:**
- **Shear code edition:** footing thickness follows the Army Corps manual's worked example. The newer ACI 318-19 rules could require thicker footings later. That cannot reverse any decision except P4, which rests on a $675 margin and should be re-confirmed.
- **Top steel:** the six footings over 36 in thick also need a top steel mat, about 5,100 lb or $7,200. The basis of design's steel pay formula doesn't include it, so it is not in the totals. The owner or quantity surveyor should confirm.
- **48 in option:** the grading record requires side slopes "below 4.0 ft". If the owner confirms in writing that a cut to exactly 4.0 ft needs none, bearing at 48 in would save about $6,400. Under the other reading it would cost far more, so I kept 42–45 in.
- **Sliding assumption:** the 2.0 sliding factor counts the soil above each footing in the resisting force, as the memo implies. If a reviewer leaves it out, the design needs about $10,900 more to comply. Half the passive resistance on the footing's end face would add about 0.3 to the factor and is not counted.
- **Combined footings:** closely spaced foundations (such as the last column and the shear wall, 5 ft apart) are priced as individual units per RFI-017 and still need detailing as combined footings at the construction-document stage.
- **Groundwater:** the seasonal ±1 ft variation is not used for design, as the grading record directs.

`/tmp/ple/deliverables.txt` lists the zip, the requirements file and the checker script, one path per line.

Files are in `/filesystem/dc_structural__foundation_strategy__blind/output/`:
- submission.zip