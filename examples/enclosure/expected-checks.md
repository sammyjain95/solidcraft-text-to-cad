# Expected checks: enclosure

- Prompt: 100 by 80 mm enclosure base, 3 mm thick, with 4 holes of 4 mm diameter
- Dimensions: {'length': 100.0, 'width': 80.0, 'thickness': 3.0}
- Holes: 4 x 4.0 mm
- Expected volume: 23849.20 mm3
- Expected bbox: (100.0, 80.0, 3.0) mm
- DFM verification: PASS (exit 0)
- Checks: dfm_min_thickness=PASS, dfm_min_hole_dia_0=PASS, dfm_min_wall_0=PASS, dfm_min_hole_dia_1=PASS, dfm_min_wall_1=PASS, dfm_min_hole_dia_2=PASS, dfm_min_wall_2=PASS, dfm_min_hole_dia_3=PASS, dfm_min_wall_3=PASS
- Export formats: STEP plus a viewable GLTF (dual STEP plus viewable contract)
