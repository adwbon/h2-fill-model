# How the wall properties change with temperature

Used only by the test in `scripts/wall_temperature_dependence.py`; the main results keep constant properties. The model uses
the *shape* of each curve (a multiplier equal to 1 at 25 C) on top of each tank's own published constants.

| Property | Used | Source | Status |
|---|---|---|---|
| Liner cp | `polyethylene_heat_capacity.csv`, SRM 1475 (density 0.954 g/cm3, 71 % crystalline): 1.83 kJ/kg K at 25 C, 2.42 at 84 C | Chang & Bestul 1973, *J. Res. NBS* 77A, 395 (Table 1) | Tabulated, adiabatic calorimetry |
| Liner cp, check | same file, high molecular weight sample: 1.78 kJ/kg K at 25 C | Chang 1976, *J. Res. NBS* 80A, 51 (Table 2) | Tabulated |
| Liner k | 0.17 + 5 (rho - 0.9) - 0.001 T (T in C, rho in g/cm3), at 0.945: -0.26 % per K | Woo et al. 1995, as quoted in Gerges, thesis, Lebanese American University (Eq. 6) | Secondary citation; original not seen |
| Composite cp | 0.9417 at 25 C to 1.4096 J/g K at 175 C, linear: +0.33 % per K | Doleman, thesis, North Carolina A&T, Table 5.4 (AS4/3501-6); also Doleman & Saad 2013, *Front. Heat Mass Transf.* 4(2) | Tabulated end points |
| Composite k, through thickness | 0.6127 to 0.7377 W/m K over the same range: +0.14 % per K | same | Tabulated end points |
| Composite cp, high | 0.87 to 1.13 J/g K, 20 to 80 C: +0.49 % per K | Kalogiannakis et al. 2004, *J. Compos. Mater.* 38, 163, as quoted in Farkas, thesis, Univ. of Twente 2023 | Secondary citation |
| Composite cp, low | 923 to 984 J/kg K, -20 to 100 C: +0.05 % per K | Popov et al. 2023, *High Temp.* 61, 644 (abstract) | The range covers several reinforcements, so the slope is only indicative |

Cautions:

- The 25 C anchor is an assumption. None of the tank papers says at what temperature its constants apply. If they are already
  averages for a warm wall, anchoring at 25 C counts part of the effect twice; the script therefore also tries 50 C.
- Sources disagree on the sign for polyethylene conductivity. Most report a fall with temperature; the FSRI materials
  database measures a rise (0.260 at 15 C, 0.296 W/m K at 45 C). The script tries a constant, and that
  rise extrapolated beyond 45 C, as well.
- The liner in these tanks is assumed to be polyethylene. The effect of 70 MPa pressure on the properties is ignored.
- Outside a table's range the end value is held.
