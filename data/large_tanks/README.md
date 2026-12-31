# Fills of large tanks, and trailer vessels

**1544 L, 250 bar ferry tank.** B. Roy Chowdhury, B. Lu, S. Liedel, Z. Zhang, R. Gonin, F. Ammouri, N. Pal, N. Monroe, L. E. Klebanoff, "Developing
science-based fueling protocols for 250-bar hydrogen tanks onboard hydrogen ferries: Experiments and modeling", *Int. J. Hydrogen Energy*
(2026), doi:10.1016/j.ijhydene.2026.153768; accepted manuscript at https://www.osti.gov/servlets/purl/3365032

- `ferry_1544L_fills.csv`: Figs. 16-20, traced with `scripts/digitize_large_tanks.py`. In-tank pressure, inlet temperature a few inches before the tank, and the
  mean of 16 gas thermocouples. All of them sit in the half of the tank away from the injector, so this is not a true volume average. Reading error about
  0.5 C and 1 bar. Below about 20 bar the pressure line is partly hidden by others.
- Ambient temperatures are from Table I. The tank was in still air, with a 5 mm axial injector. Fills 3 and 4 were stopped early at 82 C.
- Outside diameter 653 mm, length 5689 mm, 342 kg, 1544 L: maker's datasheet (Hexagon Purus, Type 4 datasheet 2021, row D). The paper rounds these to
  66 cm and 5.5-5.7 m.

- `ferry_1544L_more_fills.csv`: tests 5-11 of the same campaign, from *Marine Hydrogen Demonstration*, final report to DOE, DE-EE0009251 (2025), Figs. 8.21-8.27, https://www.osti.gov/servlets/purl/3375699.
  Traced with `scripts/digitize_large_tanks_2.py`. Tests 5, 7, 8, 9 and 11 are fills 6-10 in this project. Tests 6 and 10 are fills 2 and 1 again, read from another copy of the figure: they agree within
  0.3 C at the end. Test 4 was aborted. Ambient temperatures are from Table 8.2, except test 11: the table says 3.9 C, but the figure shows a steady 7 C, which is used.
- `ferry_1544L_hold.csv`: Fig. 8.20, the tank left closed for three hours after test 3 (fill 5).

**531 L, 500 bar tank.** P. Carrere, G. Lodier, E. Vyazmina, F. Ammouri, A. Charolais, R. Gonin, "CFD simulations of the refueling of long horizontal H2 tanks",
International Conference on Hydrogen Safety 2021 (PRHYDE and HyTransfer projects).

- `carrere_531L_fill.csv`: inlet temperature (Fig. 3), gas (centre of the band of five sensors, Fig. 2) and the mean of 30 sensors between liner and composite
  (Fig. 4, to 4000 s). Reading error about 0.5 C.
- From the text: 29.24 to 463 bar(a) in about 6200 s at 0.07 bar/s, ambient about 28 C, 3 mm injector, 12 W/m2K outside from wind plus radiation
  at emissivity 0.8. Bore 500 mm.
- `hytransfer_531L_fast_fills.csv`: two fills of the same tank at about 8 g/s with a 3 mm injector (HyTransfer project), from R. Gonin et al., International Conference on Hydrogen Safety 2023, paper 231,
  Fig. 6, https://hysafe.info/uploads/papers/2023/231.pdf. Traced with `scripts/digitize_large_tanks_2.py`; about 1 C and 0.5 MPa. Ambient is not published; the tank is taken to start at it. `hytransfer_531L_interface.csv` is the mean of 30 sensors between liner and
  composite at the end of each fill, read by eye from the same figure, about 1 C. The figure's other two fills had a
  10 mm opening and strongly layered gas, so they are left out.
- The wall is not published. The composite is scaled from the maker's 347 L, 500 bar vessel (same datasheet, row K).

**322 L type 3, 244 L type 4 and 350 L type 4, ZBT test site (PRHYDE project).**

- `zbt_histories.csv`: inlet temperature, tank pressure and mean gas temperature over time, read by eye from enlarged figures (about 1.5 C). 322 L fills 1 and 12 and 244 L fills 2 and 14: F. Ammouri et al.,
  "Engineering models for refueling protocol development: validation and recommendations", International Conference on Hydrogen Safety 2023, paper 200. 350 L fill 26: PRHYDE Deliverable D6.7, Fig. 45.
- Walls: heat capacity of liner and composite from Table 2 of the same paper (322 L: 40 and 107 kJ/K; 244 L: 37 and 169 kJ/K), outside diameter from the makers (Luxfer W322H35, 415 mm; Hexagon Purus datasheet, row N, 530 mm).
  The weights (140 and 188 kg) are a check, not an input. The 244 L tank comes out 15 % shorter than published (1.82 against 2.15 m); a 0.4 m bore, the rounded value in the paper, fits the length and is run as a variant. For the 350 L tank, 341 L by its maker, the wall is not published; it is taken from the 347 L vessel below.
- Ambient temperatures are not published. They are taken as the inlet temperature before the fill.
- D6.7, section 9.2.2: only four of the 350 L tank's sensors worked, all in its hottest zone.
- `zbt_244L_constant_ramp.csv`: PRHYDE D6.7, Tables 20 and 21, the five 244 L fills with -40 C supply and a constant pressure rise. That table also gives a final state of charge, but for this tank it implies mean temperatures above
  the hottest sensor, so it is not used.
- `nrel_zbt_fills.csv`: Table 4 of NREL's CRADA report, https://www.osti.gov/servlets/purl/2588740. Only the highest sensor temperature is given.

**320 L type 3, 350 bar (HyCentA).** `klopcic_320L_type3.csv`: Table 5 of N. Klopčič et al., "Refuelling tests of a hydrogen tank for heavy-duty applications", *Int. J. Hydrogen Energy* 49D, 1237 (2024), doi:10.1016/j.ijhydene.2023.09.109.
Hydrogen added is good to 0.1 kg according to the authors. The wall is not published; the 322 L tank's is used.

**Wall layers of the vessels below and above without published values.** 5 mm liner: generic large tank of the PRHYDE project, Deliverable D4.1, Table 4. Composite thickness is worked out from weight, diameter and volume
(`h2fill.large.composite_from_weight`); the lengths this gives are 2-5 % shorter than published, which leaves room for the end fittings.

**Trailer vessels.**

| Vessel | Source |
|---|---|
| Steel tube, 2577 L, 2400 psi (166 bar), 559 mm x 12.19 m, 13.6 mm wall | FIBA Technologies tube table, 3AAX-2400, 40 ft |
| Steel tube, 2210 L, 250 bar, 559 mm x 10.985 m, 18.4 mm wall, -50 to 65 C | SinoCleansky, hydrogen jumbo tube table |
| Plastic-lined, 1745 L, 250 bar, 693 mm x 5.690 m, 347 kg | Hexagon Purus Type 4 infrastructure datasheet, H2-25-693X5690 |
| Plastic-lined, 8500 L, 250 bar (TITAN), 1087 mm x 11.67 m, 2175 kg | Hexagon Lincoln final report to DOE, https://www.osti.gov/servlets/purl/1373926 |

- Temperature limits: 65 C for steel tubes (ISO 11120 and the table above); 82 C for the plastic-lined ones. That is the maker's limit for the ferry tank
  and the allowable gas temperature on its TITAN datasheet (Hexagon Agility, April 2026), which also gives 310 bar as the highest filling pressure; the modelled fills end at 310 bar. For the 1745 L vessel it is assumed. So is 85 C for the 322 L type 3 tank in the app: it is the usual limit for vehicle tanks, not read from its datasheet.
  US special permit DOT-SP 14951 for these vessels sets 70 C during filling in natural gas service.
- TITAN's weight is given as 2485 kg in DOE's annual reports and 2175 kg in the final report. The later one is used.
- Steel: 34CrMo4 at 50 C (41.6 W/m K, 468 J/kg K, 7812 kg/m3), Richter, *Die physikalischen Eigenschaften der Staehle*, steel no. 41.
- "About 4 hours" to fill a trailer of about 300 kg at 2400 psi: Linde, DOE hydrogen transmission and distribution workshop, February 2014.
- Glass-fibre vessels (Umoe) are left out: I found no reliable thermal data for their wall.

No paper is redistributed here.
