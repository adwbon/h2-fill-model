# Blind check: JRC 29 L Type IV tank

[Back to the README](../README.md)

Scripts: `validate_jrc_type4.py`, `validate_jrc_transient.py`, `boss_bounding_study.py`, `validate_jrc_equilibrium.py`. The last
section is the best-documented comparison. Possible causes of the error are tested in
[over-prediction-causes.md](over-prediction-causes.md).

**Data.** End-of-fill results for a 29 L, 70 MPa Type IV tank (HDPE liner, glass and carbon fibre composite) tested at
the EU Joint Research Centre's GasTeF facility. Source: Acosta et al. 2014, *Int. J. Hydrogen Energy* 39, 20531,
doi:10.1016/j.ijhydene.2014.03.227 (open access, CC BY 3.0). Two tables were transcribed by hand, not digitized:
- the mean and standard deviation of 12 repeat fills without pre-cooling (Table 3);
- six fills with fuel pre-cooled to about -30 C (Table 5).

The pre-cooled final temperatures are not tabulated. I recovered them from the reported SoC and end pressure, using
the 40.22 kg/m3 reference density stated in the same paper. Liner (2.7 mm) and composite (21.8 mm) thicknesses come
from Xie et al. 2023, *Hydrogen* 4, 1001, doi:10.3390/hydrogen4040058. Provenance is in `data/jrc_type4_29L/README.md`.

**Protocol.** A pure prediction: h_scale from the Woodfield calibration (best fit, plus both ends of its band). The
wall properties are the two published sets for this tank (Molkov et al. 2019 as primary, Melideo & Desideri 2024) and
the generic SAE J2601 set. Nothing is fitted. The source does not give these, so they are assumed:
- the inlet temperature of the repeat fills: 22-25 C, from non-pre-cooled cycles of the same tank in the same
  facility (de Miguel et al., ICHS 2013);
- the wall starts at the reported gas temperature;
- room temperature 20 C;
- a constant inlet temperature and a linear pressure ramp.

| Case | Inlet (C) | Initial (C) | Fill (s) | End P (MPa) | Measured final (C) | Predicted (C) | Error (K) | Error, 3 property sets (K) | Error, h_scale band (K) |
|---|---|---|---|---|---|---|---|---|---|
| 12 repeat fills (mean, SD 2.9 K) | 23.5 | 11.2 | 253 | 76.9 | 86.9 | 97.6 | +10.7 | +6.0 to +10.7 | +9.9 to +11.7 |
| Pre-cooled 1 | -28.8 | -5.2 | 262 | 70.2 | 39.0 | 50.3 | +11.4 | +8.3 to +11.4 | +10.8 to +12.0 |
| Pre-cooled 2 | -29.6 | -6.3 | 260 | 70.4 | 43.6 | 49.5 | +5.9 | +2.9 to +5.9 | +5.3 to +6.6 |
| Pre-cooled 3 | -30.0 | -13.5 | 264 | 70.3 | 36.6 | 45.8 | +9.2 | +5.9 to +9.2 | +8.6 to +9.8 |
| Pre-cooled 4 | -29.0 | -8.4 | 265 | 70.5 | 37.0 | 48.8 | +11.7 | +8.6 to +11.7 | +11.1 to +12.4 |
| Pre-cooled 5 | -31.0 | 0.4 | 206 | 78.1 | 47.9 | 56.8 | +8.9 | +6.0 to +8.9 | +8.3 to +9.5 |
| Pre-cooled 6 | -30.2 | 15.0 | 204 | 77.9 | 56.6 | 63.2 | +6.6 | +4.2 to +6.6 | +6.1 to +7.2 |

"Predicted" uses the primary property set and best-fit h_scale. For the repeat fills, the assumed inlet range
(22-25 C) moves the prediction by +/-1 K. Predicted SoC for the pre-cooled fills is 1.2-2.5 percentage points below
the reported values. Figure: `figures/fig7_validation_jrc_type4.png`; full results in
`results/validation_jrc_type4.csv`.

![validation jrc type4](../figures/fig7_validation_jrc_type4.png)

**How to read this**

- **The model over-predicts in every case: +6 to +12 K with the primary set.** The mean error is +9.2 K for the
  primary set, +6.0 K for the Melideo & Desideri set and +8.3 K for the J2601 set. This is the same direction as on the
  Woodfield vessels, and similar in size to the Woodfield 205 L and 39 L results (+4 to +8 K).
- **Better convection cannot close the gap.** h_scale over its full band changes the error by only about 1-2 K. Even
  h_scale = 1000 (essentially infinite gas-side h) leaves +9 K on the repeat fills and +10 K on pre-cooled fill 1. The
  heat flow is limited by conduction into the HDPE liner, so the model under-predicts the heat the tank absorbs, not
  the convection.
- **Some inputs are assumptions, and they matter.** Starting pre-cooled fill 1 entirely at 20 C, or making its inlet
  10 K warmer, raises its error from +11 K to +23 K or +18 K. An earlier version of this write-up argued that such
  corrections could only widen the gap and called 6-12 K a lower bound. **That was wrong:** the time-resolved fills
  below, whose start and inlet temperatures are stated, give smaller errors (+3.6 and +5.8 K).
- **Other candidate causes, not tested:**
  - wall properties outside the cited range;
  - a thicker liner in the domes (since tested: it does not help, see the [dome study](over-prediction-causes.md));
  - the measured average (five central thermocouples) running below the true mass-weighted mean.

  The tank's stainless-steel end bosses were tested as a bounding study (further down this page): they can explain only part of
  the gap.

- **What it means for the rest of the project:** the model is conservative (too hot) on small Type III and Type IV
  tanks. (Later tests above 205 L found it about right, then too cold: [large tanks](large-tanks.md).) The Phase 2 map therefore probably asks for colder fuel than a real tank of that geometry needs. The size of
  that margin for the 125 L generic tank is not quantified.
- **The wall properties are not pinned down.** On these seven fills all three property sets over-predict. On the
  time-resolved fills below the Melideo & Desideri set ends within about 1 K, but choosing it for that reason would be
  tuning, so the primary set stays as it was.

## Time-resolved fills (`scripts/validate_jrc_transient.py`)

**Data.** Two fills of the same tank measured by de Miguel et al. 2016 (*Int. J. Hydrogen Energy* 41, 8606-8615,
doi:10.1016/j.ijhydene.2016.03.158, open access). The curves were digitized from two later papers that replot them
(`scripts/digitize_demiguel2016.py`):

- **Fill A**, from Xie et al. 2023, Figs. 4 and 10: 30 C start, 0 C inlet, 2-77 MPa in about 188 s.
- **Fill B**, from Molkov et al. 2019, Fig. 4: 25 C inlet, straight 2-77 MPa ramp in 250 s, 14 plotted points. Their
  table gives a 20 C start, but the first plotted point (0.6 s) already reads 30 C, so both starts were run. The original
  paper supports 20 C (see the next section).

The figures are raster images. The axes fit the gridlines to 0.2 C and 0.2 s, and two other figures that replot Fill A
agree with the trace to 0.35 C after 65 s. The first 30 s are left out of the statistics: temperature changes fast there,
and the plotted tank pressure is Xie et al.'s simulation, because the measured inlet pressure jumps by about 5 MPa.

Blind model error (model minus measured, K), best-fit h_scale:

| Property set | Fill A at 40 s | Fill A at end | Fill B at 41 s | Fill B at end | Fill B at end, 30 C start |
|---|---|---|---|---|---|
| Molkov et al. 2019 (primary) | +2.7 | +3.6 | -0.6 | +5.8 | +10.2 |
| Melideo & Desideri 2024 | -0.3 | +0.4 | -4.7 | +1.2 | +5.9 |
| SAE J2601 values | -0.5 | +2.2 | -5.0 | +4.7 | +9.1 |

Figure: `figures/fig8_validation_jrc_transient.png`; all variants in `results/validation_jrc_transient.csv`.

![validation jrc transient](../figures/fig8_validation_jrc_transient.png)

- **The model does better here than on the tabulated fills:** +3.6 K (A) and +5.8 K (B) at the end with the primary set,
  against +6 to +12 K. These errors are similar to the Woodfield 205 L and 39 L vessels.
- **The published data do not agree with each other.** Fill B and the 12 repeat fills are nominally almost the same
  fill, yet Fill B ends 10.1 K hotter. The model expects 5.2 K from the different start and inlet temperatures. So about
  5 K of the +10.7 K repeat-fill error is a mismatch between data sets, or in the inputs I assumed, not a pure model error.
- **The shape of the error does not identify the cause.** The hope was that a missing heat sink (error growing with time)
  could be told from a measurement offset (constant error). On Fill A the primary-set error is nearly flat after 40 s
  (+2.7 to +3.6 K), but the J2601 set grows by 2.6 K on the same data, so wall properties change the shape as much as a heat
  sink would. On Fill B the error grows by 6 K, mostly between 41 and 100 s, where the measured curve bends sharply
  between a few plotted points.
- **Convection matters a little more here:** the h_scale band spans +2.9 to +4.4 K on Fill A, and h_scale = 1000 leaves
  +2.3 K (A) and +4.2 K (B).
- **A published lumped model does better on Fill B.** Molkov et al. report a maximum deviation below 5 K over the whole
  fill with the same wall properties and a 20 C start; mine reaches 6.3 K. The cause of the difference is not identified.

## Can the end bosses explain it? A bounding study (`scripts/boss_bounding_study.py`)

The 1-D wall ignores the tank's two stainless-steel end bosses. No published source gives their size, mass or
gas-wetted area, so they cannot be added with cited values; choosing a size to match the data would be tuning. Instead
the model has an optional boss heat sink (`TankSpec.boss_area`, `boss_heat_capacity`; off by default and in every
result above), and the study asks how large it would have to be. The sink is deliberately generous: one node at uniform
temperature, no internal conduction resistance, and the liner's gas-side h.

The heat capacity is bounded by the vessel's published mass. The modelled liner and composite account for 22.5 kg of
the 32.9 kg, leaving 10.4 kg for the bosses and everything else (for example thicker composite in the domes). If all of
that were stainless steel the ceiling would be 5.2 kJ/K. Wetted area was swept from 0 to 0.166 m2, the area of both end
domes together. Full results in `results/boss_bounding_study.csv`.

| Boss heat capacity | Largest reduction in error | Errors left over the 7 cases | Wetted area needed to close the gap |
|---|---|---|---|
| 1.0 kJ/K (about 2 kg of steel) | 2.1-3.6 K | +3.6 to +9.4 K | not possible at any area |
| 2.5 kJ/K (about 5 kg, half the spare mass) | 4.9-8.4 K | +0.5 to +6.3 K | not possible at any area |
| 5.2 kJ/K (all spare mass as steel) | 9.2-15.7 K | -5.0 to +1.4 K (overshoots in five cases) | 0.016-0.042 m2 in five cases (3-8 % of the inner area); two cases never close |

- **How much the bosses help depends on their mass, which is unknown.** A boss soon reaches the gas temperature, so
  beyond about 0.01-0.02 m2 its heat capacity, not its wetted area, limits how much heat it takes. About 2 kg of steel
  removes 2-4 K; about 5 kg removes 5-8 K. Neither closes the gap in any case.
- **Only the extreme ceiling closes most cases, and not consistently.** It treats all the vessel's unaccounted mass as
  perfectly conducting steel in full contact with the gas, which leaves nothing for the thicker dome composite. Even then
  it needs a different wetted area for each fill (0.016-0.042 m2), and two pre-cooled fills keep +1.3 to +1.4 K at any
  area. A single boss geometry cannot fit the pattern.
- **Conclusion: the bosses can explain part of the Type IV over-prediction (roughly 2-8 K, depending on their unknown
  mass) but not all of it.** No boss within the vessel's mass budget closes every case with one geometry. The rest needs
  another explanation from the list above. Boss geometry, or measured boss temperatures together with boss masses, would
  settle it.
- **This conclusion rests on the seven tabulated fills.** On the time-resolved fills a 2.5 kJ/K, 0.01 m2 boss would
  bring the end error to about 0 K on both (Fill B from 20 C). So bosses alone could explain those two, but so could
  the Melideo & Desideri wall properties. That size has no source and is not adopted.

## Ten fills from thermal equilibrium (`scripts/validate_jrc_equilibrium.py`)

This is the cleanest Type IV check. Table 3 of de Miguel et al. 2016 gives final temperatures for ten fills of the same
tank, 2-77 MPa. Each started only once gas, wall and surroundings were in equilibrium, and the delivery temperature was
measured 10 cm from the tank. That removes the start-temperature and inlet assumptions behind the 6-12 K results above.
Blind error in final gas temperature (K):

| Fill time (s) | Delivery (C) | Start (C) | Measured final (C) | Molkov (primary) | Melideo & Desideri | SAE J2601 |
|---|---|---|---|---|---|---|
| 270 | 25 | 20 | 96.0 | +5.3 | +0.8 | +4.4 |
| 270 | 25 | 50 | 111.6 | +3.3 | -0.4 | +2.5 |
| 200 | 20 | 20 | 99.7 | +3.7 | -0.8 | +2.0 |
| 200 | 20 | 50 | 111.1 | +4.7 | +1.1 | +3.3 |
| 200 | 2 | 20 | 85.9 | +3.9 | +0.2 | +2.5 |
| 200 | 2 | 50 | 97.3 | +4.9 | +2.1 | +3.7 |
| 200 | -17 | 20 | 69.2 | +6.2 | +3.3 | +5.0 |
| 200 | -17 | 50 | 81.8 | +5.7 | +3.8 | +4.9 |
| 200 | -40 | 20 | 52.4 | +5.0 | +3.1 | +4.2 |
| 200 | -40 | 50 | 63.2 | +6.2 | +5.2 | +5.7 |
| **Mean** | | | | **+4.9** | **+1.9** | **+3.8** |

- **The model runs a consistent 3-6 K hot with the primary set.** SoC is 0.6-1.3 percentage points low. This is the best
  estimate of its error on this tank; I give it more weight than the 6-12 K from the older tables.
- **It holds under the remaining assumptions.** The paper says the pressure rise is not linear but gives no numbers for
  these fills: using Fill A's shape instead of a straight ramp raises the mean to +5.3 K. The h_scale band gives means of
  +4.3 to +5.6 K.
- **It settles Fill B's start temperature:** 20 C. The test appears here as the first row (96.0 C final, against 97.0 C
  digitized), so the 20 C column above applies and the 30 C one does not.
- **The error grows as the fuel gets colder** with the Melideo & Desideri set (about 0 K near 20 C, +3 to +5 K at -40 C), so
  no published set removes it everywhere.
