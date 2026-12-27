# Hot spots: which injectors keep the gas mixed?

[Back to the README](../README.md)

Script: `scripts/hot_spot_study.py`; module `h2fill.mixing`.

The model has a single gas temperature. Tests show that a tank filled horizontally stays close to that as long as gas enters fast
enough. Below about 5 m/s, warm gas starts to collect at the top (Terada et al. 2008, SAE 2008-01-0463; confirmed for 37-531 L by
Bourgeois et al. 2017).

*Result: by that published rule, a single 125 L tank with one axial injector of up to 4.5 mm stays mixed on the whole map.* On-tank
valves on the market typically have 3-4 mm, according to a review of heavy-duty refuelling hardware (PRHYDE Deliverable D2.4, 2020,
Table 4; it does not say which vehicles the figure covers). Largest injector that stays above 5 m/s until the flow stops, over
all ambient temperatures and initial pressures:

| Fill time | 2 min | 3 min | 5 min | 7.5 min | 10 min |
|---|---|---|---|---|---|
| Largest mixed injector (mm) | 9.9-11.9 | 8.1-9.8 | 6.4-7.6 | 5.2-6.3 | 4.5-5.5 |

- **Wide injectors fail in slow fills.** A 6 mm injector drops below 5 m/s at 61 of 200 points, all of them 7.5 or 10 min fills; a
  10 mm one at 162. In every fill the gas enters slowest at the very end, when it is also hottest. (This assumes a straight
  pressure ramp; a station that tapers its flow would be slower still.)
- **More tanks need smaller injectors.** Tanks filled in parallel share the flow. For 125 L in total, 20 C ambient, 2 MPa start and
  -40 C fuel, the largest mixed injector is:

  | Number of tanks | 1 | 2 | 4 | 6 | 8 |
  |---|---|---|---|---|---|
  | 3 min fill (mm) | 9.5 | 6.7 | 4.8 | 3.9 | 3.4 |
  | 10 min fill (mm) | 5.2 | 3.7 | 2.6 | 2.2 | 1.9 |

  From 6 tanks up a 4 mm injector is already too wide in 3 min, and from 4 tanks up so is a 3 mm one in 10 min. Tanks under 37 L are
  also outside the range in which the rule was tested.
- **3-4 mm is not universal.** A PRHYDE benchmark assumes 5.4 mm for 350 L tanks (ICHS 2021 paper 167). On this map 5.4 mm fails at 43
  points, again only in 7.5 and 10 min fills.
- **The threshold is not sharp.** Bourgeois et al. saw stratification start anywhere between 4 and 7 m/s in the small tanks. At
  7 m/s, 3 mm still passes everywhere and 4 mm fails at 10 points (10 min fills from 20 MPa). With -40 C fuel, which is
  denser and enters more slowly, the limit stays at 4.5 mm.
- **On the 36 L tank the rule separates good fills from bad, with some slack.** The six single-hole JRC fills:

  | Injector, flow | Speed near the end (m/s) | Share of the fill below 5 m/s | Hottest gas above the mean (K) |
  |---|---|---|---|
  | 3 mm, 8 g/s | 15.1 | 0 % | 1.2 |
  | 3 mm, 2 g/s | 4.7 | 9 % | 0.3 |
  | 6 mm, 8 g/s | 3.8 | 10 % | 2.7 |
  | 10 mm, 8 g/s | 1.4 | 67 % | 26.7 |
  | 6 mm, 2 g/s | 1.2 | 79 % | 18.7 |
  | 10 mm, 2 g/s | 0.4 | 92 % | 36.4 |

  Two fills dipped below 5 m/s near the end without a large hot spot, so staying above it until the flow stops is stricter
  than these tests required.
- **The speed calculation agrees with published values:** within 8 % of six readings from Bourgeois et al., Fig. 11(b), and 5.3 mm
  against 5.2 mm for the injector HyTransfer recommends for its 36 L tank.

*What a margin would cost.* No published data give the size of a hot spot in a 125 L tank, so none is added to the map. For any
margin a designer chooses, the fuel must be 1.0-2.2 K colder per kelvin of margin (1.4 K on average, near 1.0 K at the hottest
points):

| Gas limit lowered by | Fuel colder by, mean (range) | Points needing pre-cooling | Coldest fuel needed |
|---|---|---|---|
| 0 (the map) | - | 90 of 200 | -25.7 C |
| 3 K (covers the 2.7 K seen in mostly mixed fills) | 4.2 K (3.1-6.5) | 95 | -28.8 C |
| 5 K (illustrative) | 7.0 K (5.2-10.9) | 97 | -30.9 C |
| 10 K (illustrative) | 13.9 K (10.3-21.5) | 107 | -36.0 C |

- **Limits of this check.** The rule is for one axial injector, and its direction matters: a CFD study of a 36 L tank found that a
  downward 3 mm injector starting at 30 C needed about 10 m/s (Melideo et al. 2019, *Int. J. Hydrogen Energy*
  44, 13569, doi:10.1016/j.ijhydene.2019.03.187). At 10 m/s the limit here is 3.2 mm: 3 mm still passes everywhere, but 4 mm fails 50 slow fills. The 2.7 K comes from a few sensors in one
  tank and is not a safe bound. This tank is at the edge of the "short tank" class (inside length 3 times the diameter); longer
  tanks can develop end-to-end differences as well. The model's own over-prediction should not be counted as a hot-spot margin.

Figure: `figures/fig15_hot_spots.png`; `results/hot_spot_injector_map.csv`, `hot_spot_tank_count.csv`, `hot_spot_36L_fills.csv`,
`hot_spot_margin_cost.csv` and `hot_spot_checks.csv`.


![hot spots](../figures/fig15_hot_spots.png)
