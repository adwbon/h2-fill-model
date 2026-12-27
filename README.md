# H2 tank fill model: how tank geometry sets the fill temperature

An open, from-scratch model of a 70 MPa hydrogen vehicle tank fill, built from public sources only and
written as an independent study. It asks: for a fixed amount of on-board storage, how much do
**surface-area-to-volume ratio, number of tanks, and L/D** change the gas temperature during a fast fill,
and therefore how much pre-cooling is needed?

**Status:** Phase 1 complete (model, validation against published experiments, geometry study). Phase 2 complete
(pre-cooling map over ambient temperature, initial pressure and fill time, with a Monte Carlo on uncertain inputs).
Validation is good for the 205 L vessel and shows a known over-prediction for thick-walled vessels (see below). A blind
check on a 29 L Type IV tank (JRC data) shows the model over-predicting final gas temperature by 3-6 K (mean 4.9 K) on
ten fills with well-defined starting conditions, and by 6-12 K on older tabulated fills where some inputs were assumed.
A second Type IV tank (HyTransfer, 36 L) gave the same size of error, +4 to +6 K. With wall properties and boss data since
published for that tank, the errors there centre on zero (gas -3 to +2 K, wall -2 to +2 K); the 29 L tank is still unexplained.
A 40 L Type III tank with measured inlet histories is over-predicted by 5-6 K. There the published measurements do not close an
energy balance on the wall, by about 30 %, for reasons not yet known.

## Model

Gas is lumped (uniform temperature, density = m/V). Open-system energy balance:

    m cv dT/dt = mdot (h_in - u - rho du/drho) - Q_gw        dm/dt = mdot

The pressure follows a prescribed history (a linear ramp, or a measured P(t)); at each step the flow that
satisfies `dP/dt` is solved algebraically from the EOS derivatives, so no flow profile is imposed. After the fill
the model can run a no-flow hold period.

The wall is a 1-D finite-volume model (liner + composite, 15 nodes), radial-cylindrical by default or a planar slab
(as in the validation paper), with convection to ambient outside. Gas-to-wall heat transfer is a mixed
natural/forced correlation (`Nu = 0.10 Ra^(1/3)` blended with `Nu = 0.023 Re^0.8 Pr^0.4`) times a multiplier
`h_scale` **calibrated against experiment** (see Validation).

**Type IV wall properties** (geometry study and Phase 2) are cited values. The nominal set is the one used by
Kuroki et al. (2023), stated there to be close to the values set in SAE J2601. Two published sets for the JRC-tested 29 L Type IV
tank and one measured on the HyTransfer 36 L tank complete the spread used in the Monte Carlo:

| Source | Liner k (W/m K) | Liner rho (kg/m3) | Liner cp (J/kg K) | CFRP k, through thickness | CFRP rho | CFRP cp |
|---|---|---|---|---|---|---|
| Kuroki et al. 2023, *Energy Technol.* 11, 2300239, doi:10.1002/ente.202300239 (**nominal**) | 0.50 | 945 | 2100 | 0.50 | 1494 | 1120 |
| Molkov, Dadashzadeh & Makarov 2019, *Int. J. Hydrogen Energy* 44, 4374, doi:10.1016/j.ijhydene.2018.12.115 | 0.385 | 945 | 1580 | 0.74 | 1494 | 1120 |
| Melideo & Desideri 2024, *Int. J. Hydrogen Energy* 72, 1287, doi:10.1016/j.ijhydene.2024.05.444 | 0.51 | 950 | 1850 | 0.69 | 1578 | 1298 |
| Bourgeois et al. 2017, *Int. J. Hydrogen Energy* 42, 13789, doi:10.1016/j.ijhydene.2017.01.165 (**measured**, 40 C row) | 0.38 | 954 | 2090 | 0.54 | 1442 | 1010 |

The measured set varies with temperature. Its 40 C row is used because constants at that temperature reproduce the model's own
result with the full variation to within 0.8 K (0.1 K on average, `scripts/measured_wall_precooling.py`); no experiment was
involved in that choice. Xie et al. 2024 give other constants for the same 36 L tank, with a composite heat capacity about 27 %
lower. They are left out because the measurement supersedes them.

The two JRC-tank sets describe the same vessel yet differ by 18 % in liner volumetric heat capacity and 32 % in liner
conductivity, which shows how loosely these properties are known. Earlier versions of this project used uncited
"typical" values (liner 0.45 / 950 / 2300, CFRP 0.70 / 1550 / 1000); see "Effect of citing the wall properties" below.

**Type IV wall thickness.** The generic wall (4 mm liner, composite 0.1 D) sits inside the published range:

| Tank | Volume (L) | Inner diameter D (mm) | Liner (mm) | Composite (mm) | Composite / D | Source |
|---|---|---|---|---|---|---|
| JRC | 28.9 | 230 | 2.7 | 21.8 | 0.095 | Xie et al. 2023, doi:10.3390/hydrogen4040058 |
| HyTransfer (Hexagon) | 36 | 262 | 3.8 | 27.8 | 0.106 | Xie et al. 2024, doi:10.1016/j.ijhydene.2024.05.047 |
| Passenger car | 24 | 203 | 3.0 | 20 | 0.099 | *Energies* 2023, 16, 2918 |
| DOE/Argonne reference design | 147 | 391 | 5.0 | 37.4 | 0.096 | DOE Program Records 13010 and 15013 |
| Heavy-duty truck | 367 | 500 | 5.0 | 40 | 0.080 | *Energies* 2023, 16, 2918 |

For the HyTransfer tank, sensor coordinates in de Miguel et al. (2016b) imply a composite of about 21 mm (0.080 D) instead
of the 27.8 mm above, which Xie et al. traced from a drawing. The 21 mm value is used in its validation.

The DOE reference is the closest match to the 125 L baseline (same 391 mm inner diameter; the model has 4 mm and
39.1 mm). Swapping any published value into the model changes the allowed fuel temperature by at most 0.5 K for the 125 L
tank and 0.8 K for the smallest (15.6 L) tank of the geometry study (`scripts/wall_thickness_sensitivity.py`). That is
well below the other uncertainties, so the generic values were kept. Details in `data/type_iv_dimensions.csv`.

Properties come from CoolProp (Leachman EOS) when installed, otherwise a built-in Abel-Noble approximation
(about 1 % density error at 70 MPa). All numbers below were produced with CoolProp 8.1.0 (HEOS backend). The model
was first developed with the built-in approximation; switching to CoolProp moved every result by about 1 K or less
and changed no conclusion (see "Effect of the property backend" below).

## Validation

Source: Woodfield, Monde & Takano (2008), *J. Therm. Sci. Technol.* 3(2), 241-253, doi:10.1299/jtst.3.241:
three commercial Type III vessels (205 L, 39 L at 35 MPa; 130 L at 70 MPa) filled at Powertech with measured
pressure, gas temperatures at four thermocouples and, for one test, measured inlet temperature. Their figures
are vector graphics, so measured points were extracted directly (`scripts/digitize_woodfield2008.py`, tick-mark
calibrated, <= 0.1 C and <= 1 s calibration residual). The PDF is not redistributed; see `data/woodfield2008/README.md`.

Protocol (`scripts/validate_woodfield.py`):

1. **Replicate the authors' model** (planar wall, constant h = 500 / 250 W/m2K) and compare with their calculated curve.
   For vessel A (5 min fill, inlet taken from their measured Fig. 3, nothing fitted to their curve) the peak matches
   within 0.3 K and the whole curve within 2.3 K RMS. This verifies the implementation.
2. **Calibrate one parameter** (`h_scale`) on that single case. Result: 5.2, giving a mean h during the fill of about
   600 W/m2K, close to the 500 W/m2K the authors assumed. My original uncalibrated correlation gave only about 170 W/m2K.
   The minimum is flat (`figures/fig4_h_scale_profile.png`): RMSE stays within 0.6 K of the best fit for h_scale from
   3.1 to 11.9, so the data pin the value down only to about a factor of two either way.
3. **Predict the other five cases with no retuning.**

| Case | S/V (1/m) | Peak error (K) | RMSE (K) | Authors' model peak error (K) |
|---|---|---|---|---|
| A, 5 min (calibration) | 11.4 | +3.9 | 4.6 | +5.5 |
| A, 10 min | 11.4 | +6.4 | 5.0 | +5.2 |
| A, 20 min | 11.4 | +7.9 | 6.9 | +6.0 |
| B, 39 L, 5 min | 17.6 | +7.7 | 8.7 | +8.0 |
| C, 130 L / 70 MPa, 10 min | 10.2 | +24.9 | 19.0 | +21.2 |
| C, 20 min | 10.2 | +26.5 | 19.3 | +21.1 |

Errors are model minus measured mean of the thermocouples (at least 3 reporting). Full numbers in
`results/validation_woodfield.csv`, plot in `figures/fig3_validation_woodfield.png`.

**How to read this**

- The model always over-predicts, and by about the same amount as the authors' own model. They attribute this to the
  extra liner and composite mass in the dome sections, which a constant-thickness wall ignores; it is worst for the
  short, thick-walled 70 MPa vessel C. I have not corrected for it because the vessels' true masses are not published.
  Treat absolute temperatures as conservative (high), especially for thick-walled tanks.
- Thermocouples disagree with each other by 5-15 K (TD near the inlet reads lowest, TB far end highest), so a
  single-number "measured" temperature is itself uncertain.
- **Inlet temperature is only measured for case A 5 min.** For the other cases it is not published, so a constant
  effective value was inferred by matching the authors' calculated curve. The inferred values for vessel C (35-44 C)
  are poorly constrained (the authors evidently used a time-varying inlet there), so treat vessel C results as weak
  evidence either way.
- `h_scale` is partly a fudge factor: it also absorbs the missing dome mass. Calibration was on Al-lined Type III
  vessels; applying it to plastic-lined Type IV tanks assumes gas-side convection is independent of liner material.
  The Type IV check below found that h_scale barely matters there (about +/-1 K over its whole band). The Type IV
  error comes from elsewhere.
- Fill-start time is ambiguous by up to about 50 s in the 20-minute tests (temperature and pressure records disagree).
- Calibration minimises RMSE over the whole A_5min record, so even the calibration case keeps a +3.9 K peak error and a
  +3.1 K mean bias. The calibrated correlation and the authors' constant h give nearly the same curves (within about
  1.3 K at the peak) in every case, so the validation tests the energy balance and wall model more than the convection
  correlation itself.
- **Reproducibility.** Repeated runs of the same case differ by up to about 3 mK: the adaptive BDF solver amplifies
  round-off-level (about 1e-11) differences from the vectorised linear algebra into slightly different step choices.
  That is negligible for any single result, but the flat calibration objective turns it into about +/-0.05 in the
  fitted h_scale (5.21 and 5.25 in two identical runs), and the inlet-temperature fits shift by up to about 0.1 K.
  Reported numbers can therefore move by about 0.1 K between runs. Tightening the solver tolerance would remove this
  at 3-5x the run time; I judged it not worth it at this precision.

## Type IV check: JRC 29 L tank, blind (`scripts/validate_jrc_type4.py`)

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

**How to read this**

- **The model over-predicts in every case: +6 to +12 K with the primary set.** The mean error is +9.2 K for the
  primary set, +6.0 K for the Melideo & Desideri set and +8.3 K for the J2601 set. This is the same direction as on the
  Woodfield vessels, and similar in size to the Woodfield 205 L and 39 L results (+4 to +8 K).
- **Better convection cannot close the gap.** h_scale over its full band changes the error by only about 1-2 K. Even
  h_scale = 1000 (essentially infinite gas-side h) leaves +9 K on the repeat fills and +10 K on pre-cooled fill 1. The
  heat flow is limited by conduction into the HDPE liner, so the model under-predicts the heat the tank absorbs, not
  the convection.
- **Some inputs are assumptions, and they matter.** Starting pre-cooled fill 1 entirely at 20 C, or making its inlet
  10 K warmer, raises its error from +11 K to +23 K or +18 K. An earlier version of this README argued that such
  corrections could only widen the gap and called 6-12 K a lower bound. **That was wrong:** the time-resolved fills
  below, whose start and inlet temperatures are stated, give smaller errors (+3.6 and +5.8 K).
- **Other candidate causes, not tested:**
  - wall properties outside the cited range;
  - a thicker liner in the domes (since tested: it does not help, see the dome study below);
  - the measured average (five central thermocouples) running below the true mass-weighted mean.

  The tank's stainless-steel end bosses were tested as a bounding study (next section): they can explain only part of
  the gap.

- **What it means for the rest of the project:** the model is conservative (too hot) on both Type III and Type IV
  tanks. The Phase 2 map therefore probably asks for colder fuel than a real tank of that geometry needs. The size of
  that margin for the 125 L generic tank is not quantified.
- **The wall properties are not pinned down.** On these seven fills all three property sets over-predict. On the
  time-resolved fills below the Melideo & Desideri set ends within about 1 K, but choosing it for that reason would be
  tuning, so the primary set stays as it was.

### Time-resolved fills (`scripts/validate_jrc_transient.py`)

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

### Can the end bosses explain it? A bounding study (`scripts/boss_bounding_study.py`)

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

### Ten fills from thermal equilibrium (`scripts/validate_jrc_equilibrium.py`)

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

## Second Type IV tank: HyTransfer 36 L, blind (`scripts/validate_hytransfer.py`)

**Data.** A 36 L, 70 MPa Hexagon tank from the EU HyTransfer project, filled by two laboratories: the JRC (de Miguel et al.
2016b, *Int. J. Hydrogen Energy* 41, 19447) and Air Liquide (reported by Xie et al. 2024). Unlike the JRC 29 L tank it has
aluminium bosses. The primary wall properties are the set published for this tank (liner 0.414 W/m K, 914 kg/m3,
1799 J/kg K; composite 0.616, 1365, 783). Property set and geometry were fixed before the first run. Sources, and which
histories were read from plots, are in `data/hytransfer_36L/README.md`. **Later data on this tank change the picture; see
"HyTransfer 36 L with measured properties and bosses" below.**

| Fill | Gas uniformity | Measured gas (C) | Error, gas (K) | Measured interface (C) | Error, interface (K) |
|---|---|---|---|---|---|
| JRC, 3 mm injector, 2 g/s, 660 s | within 1.4 K | 62.9 | +4.4 | 51.7 | +4.7 |
| JRC, 3 mm injector, 8 g/s, 186 s | within 1.9 K | 73.8 | +6.1 | 45.8 | +8.8 |
| Air Liquide, 10 mm inlet, 2 g/s, 620 s | stratified, about 51 K | 68.9 | +3.7 | - | - |

"Interface" is a thermocouple between the liner and the composite. Figure: `figures/fig9_validation_hytransfer.png`; all
variants in `results/validation_hytransfer.csv`.

- **The same over-prediction appears on a second tank.** With each tank's own published properties the model runs 3-6 K hot
  on both. That makes an error in one laboratory's data, or in one tank's bosses, an unlikely full explanation.
- **It depends on the property set, as before.** The other three sets give -1.2 to +5.7 K on the two JRC fills. None is
  adopted: the primary set was chosen because it was published for this tank.
- **A more conductive liner is not the answer.** Raising liner conductivity by 30 % lowers the gas error by only 1.0-1.4 K and
  makes the interface error worse (+5.9 and +11.7 K).
- **No single change fixes both temperatures.** A 5 mm liner cuts the interface error to +1.6 and +3.0 K but leaves the gas
  at +4.1 and +6.0 K. An illustrative 2.5 kJ/K boss (no source) cuts the gas error to +1.4 and +3.3 K but leaves the
  interface at +2.5 and +7.4 K.
- **The error grows during the Air Liquide fill,** whose inlet history is known: about -4 K at 50 s, +3.7 K at the end. That is
  what a missing heat sink would look like, though stratified gas and sensor averaging could contribute.
- **Caveats.** The JRC inlet temperature is only given as an average, and 5 K on the inlet moves the gas by 3-4 K. The real
  fuel was probably warmer early in the fill, which would raise the prediction. The interface sensor is a single point
  near the top, in a gradient of roughly 5 K per mm, so its 8 g/s value deserves less weight.

## Do temperature-dependent wall properties explain it? (`scripts/wall_temperature_dependence.py`)

**No.** An earlier version of this README listed this as a leading candidate, because polyethylene stores about 30 % more heat
per degree at 80 C than at 25 C. That was only half the story: its conductivity falls as it warms, and the two effects nearly
cancel. Published curves (NIST calorimetry for polyethylene, measured carbon/epoxy; sources in
`data/wall_temperature_dependence/README.md`) were applied on top of each tank's own cited constants. Nothing was fitted, and
the primary combination was fixed before the first run. Mean error in final gas temperature (K), primary property sets:

| Wall properties | JRC 29 L, ten fills | HyTransfer 36 L, three fills | HyTransfer interface, 2 and 8 g/s |
|---|---|---|---|
| Constant (used everywhere else) | +4.9 | +4.7 | +4.7, +8.8 |
| **All vary with temperature (primary)** | **+5.0** | **+4.6** | **+3.4, +6.6** |
| Liner heat capacity only | +4.3 | +4.3 | +4.4, +8.1 |
| Conductivities only | +5.8 | +5.1 | +4.1, +7.4 |
| All, liner conductivity held constant | +3.9 | +4.1 | +3.9, +7.8 |
| All, liner conductivity rising (most favourable) | +2.5 | +3.5 | +4.6, +9.5 |
| All, constants taken as 50 C values instead of 25 C | +5.3 | +5.3 | +5.2, +8.9 |

- **The gas error barely moves,** by at most 0.5 K on any of the 13 fills. The interface error improves by 1.3 and 2.3 K but
  stays large.
- **The most favourable case is not enough either.** One source reports liner conductivity rising with temperature, against
  the majority. Using it leaves +2.5 and +3.5 K and makes the 8 g/s interface worse.
- **Main uncertainty: the reference temperature.** No tank paper says at what temperature its constants apply. I assumed 25 C;
  assuming 50 C makes the error slightly larger, so this does not rescue the idea.
- **Other results are unaffected.** The 1-tank and 8-tank peaks in the geometry study move by less than 0.05 K, and the Type
  III calibration case by 0.2 K (`h_scale` was not re-calibrated). The option therefore stays off in every other result.

Figure: `figures/fig10_wall_temperature_dependence.png`; all variants in `results/wall_temperature_dependence.csv`.

## Do the domes explain it? (`scripts/dome_wall_study.py`)

**No.** An earlier version of this README listed extra composite in the domes as a candidate. Two things count against it:

- **The premise is wrong for the one tank with published dome data.** The HyTransfer 36 L domes have *thinner* composite than
  the cylinder (22.26 against 27.75 mm) and a thicker liner (5.27 against 3.81 mm).
- **Extra composite there would not matter anyway.** Heat reaches only the inner part of the composite during a fill.

The model can now give the two domes (30 % and 35 % of the inner area) their own spherical wall in parallel with the cylinder
(`TankSpec.dome_liner_t`, `dome_comp_t`; off by default). Mean error in final gas temperature (K), nothing fitted, main cases
fixed before the first run:

| Domes | JRC 29 L, ten fills | HyTransfer 36 L, three fills |
|---|---|---|
| One wall for the whole tank (used everywhere else) | +4.9 | +4.7 |
| Separate domes, same thickness | +4.7 | +4.4 |
| **Dome estimate** | **+4.7** (46 mm composite: all 10.4 kg of unaccounted mass) | **+4.4** (published dome wall) |
| Bound: 100 mm of dome composite | +4.7 | +4.3 |
| Dome liner twice as thick | +5.3 | +4.4 |

- **The most the domes can remove is about 0.6 K on any fill,** and most of that comes from their spherical shape, not from
  extra material. The liner/composite interface error does not improve much either (+4.5 and +8.8 K with the published domes).
- **The JRC estimate is deliberately too generous.** It leaves no mass at all for the steel bosses.
- **This does not carry over to the Woodfield vessels.** Their authors blame extra dome mass for the over-prediction there, and
  those have aluminium liners, which pass heat to the composite far more easily. That has not been tested here.
- **That leaves the bosses as the leading candidate.** They are tested next.
- **Grid error, found while checking this.** The default wall grid (3 liner and 12 composite nodes) gives a final gas
  temperature 0.15-0.25 K lower than a grid about four times finer, on the two fills checked. The true over-prediction is
  therefore slightly larger than reported. The grid was left unchanged so that all results stay comparable.

Figure: `figures/fig11_dome_wall_study.png`; all variants in `results/dome_wall_study.csv`.

## Do the bosses explain it? Sized from a published heat share (`scripts/boss_heat_share_study.py`)

*This section was written before I had the full paper. The next section repeats the check with its data and supersedes the
conclusion about the wall temperature.*

**Probably most of the gas error on the 36 L tank, if the published share is right. Not all of it, and not the wall
temperature.** The HyTransfer project's final webinar (Air Liquide, 7 December 2016, slide "Type IV - impact of bosses") says
the bosses take 23 % of the heat passing through the wall in a 3-minute fill of the 36 L tank. The model gives them none.

**Method, fixed before the first run.** The boss is the lumped heat sink described above. Its heat capacity is solved so that it
takes 23 % of the heat accumulated over a 180 s, 2-75 MPa, -20 C fill. No measured gas or wall temperature from the
validation fills is used, so those remain predictions. One share cannot fix both the wetted area and the heat capacity, so
the area is swept and the result is a range. I have not picked a boss, and the option stays off everywhere else.

| HyTransfer 36 L, error (K) | No boss | 0.015 m2, 8.6 kJ/K | 0.02 m2, 3.3 kJ/K | 0.03 m2, 2.2 kJ/K | 0.045 m2, 1.9 kJ/K |
|---|---|---|---|---|---|
| Gas, JRC 2 g/s | +4.4 | -1.5 | +0.8 | +2.2 | +3.0 |
| Gas, JRC 8 g/s | +6.1 | +1.6 | +1.9 | +2.3 | +2.9 |
| Gas, Air Liquide 2 g/s | +3.7 | -3.4 | -0.7 | +1.1 | +2.1 |
| Interface, JRC 2 g/s | +4.7 | +0.5 | +1.8 | +2.8 | +3.5 |
| Interface, JRC 8 g/s | +8.8 | +6.6 | +6.6 | +6.6 | +6.7 |
| Boss warming / gas warming, 180 s fill | - | 0.22 | 0.56 | 0.81 | 0.92 |

- **On the fast fill, the one closest to the 3-minute case, the gas error falls from +6.1 to between +1.6 and +2.9 K.** This
  holds for any wetted area. Over the h_scale band it stays at +2.0 to +2.8 K (0.03 m2). Reading the 23 % as the share at the end
  of the fill instead gives +1.5 to +3.3 K.
- **The slow fills depend strongly on the unknown wetted area,** from -3.4 to +3.0 K. A share measured in 3 minutes does not
  settle a 10-minute fill.
- **The smallest area is hard to believe.** JRC measured the outside of an aluminium boss on its 19 L tank warming by 62 % as
  much as the gas in a 310 s fill (Acosta et al. 2014, Table 2). A boss of 0.015 m2 would warm by only 22 %.
- **The liner/composite interface is still 6.6 K too hot on the fast fill.** The bosses do not explain that, so something about
  the wall, or that single sensor, is still unaccounted for.
- **The required bosses look heavy.** Leaving out the smallest area, 1.9-3.3 kJ/K is 2.1-3.7 kg of aluminium. The DOE reference
  design for a much larger 144 L tank has 0.9 kg of aluminium boss (Program Record 24006). Valves, plugs and test fittings add metal, but
  the real sink may be smaller. A 1 kJ/K, 0.01 m2 boss (about 1.1 kg) removes only 1.9 K of gas error on the fast fill.
- **The source has since been checked.** The full paper (Bourgeois et al. 2017) confirms aluminium bosses and 23 % of the heat on
  average through the fill, and adds that they cover 5 % of the wall surface (0.031 m2). That picks out the 0.03 m2 column above.

**JRC 29 L tank: a what-if only.** It has steel bosses and no published share. Imposing 23 % there brings the mean error of the
ten fills from +4.9 to between -0.4 and +1.7 K, but it widens the spread from 3 K to 6-9 K. Fills with fuel at 20-25 C become
up to 4.5 K too cold, while the -40 C, 50 C start fill stays 5 K too hot. A good average there would be misleading: a boss
this size does not fit that tank fill by fill, which agrees with the earlier bounding study.

**What this means elsewhere.** The geometry study and Phase 2 still have no bosses, so they stay on the hot side. Splitting storage
into more tanks also multiplies the bosses, an effect the geometry study leaves out.

Figure: `figures/fig12_boss_heat_share.png`; `results/boss_heat_share_sizing.csv` and `results/boss_heat_share_study.csv`.

## HyTransfer 36 L with measured properties and bosses (`scripts/validate_hytransfer_measured.py`)

**On this tank the over-prediction is now largely explained: by the wall data I was using, and by the missing bosses.** The source
is the HyTransfer project's own paper: Bourgeois et al. 2017, *Int. J. Hydrogen Energy* 42, 13789-13809,
doi:10.1016/j.ijhydene.2017.01.165. It gives, for this tank:

- liner and composite properties measured at 23-100 C by the French metrology laboratory LNE;
- a 270 mm bore, 4.1 mm liner and about 23 mm composite. That adds up to 324 mm outside, against a published 325 mm. **My earlier
  geometry added up to 312 mm, so it was probably wrong**;
- aluminium bosses on 5 % of the wall surface that take 23 % of the heat on average over a 3-minute fill;
- a new, time-resolved fill (Fig. 8a: gas, liner/composite interface and outer surface), extracted from the vector artwork.

The boss heat capacity is not given, so it is solved to match the 23 % share: 2.2 kJ/K. No measured temperature is used, and
`h_scale` is unchanged. End-of-fill error (K):

| | Fig. 8a, 8 g/s | JRC 8 g/s | JRC 2 g/s | Air Liquide 2 g/s |
|---|---|---|---|---|
| **Gas:** earlier result | +0.8 | +6.1 | +4.4 | +3.7 |
| Gas: measured properties | +0.1 | +5.3 | +2.9 | +2.0 |
| Gas: and the authors' geometry | +0.4 | +5.7 | +3.3 | +2.5 |
| **Gas: and bosses** | **-3.1** | **+2.1** | **+1.4** | **+0.2** |
| **Interface:** earlier result | +4.8 | +8.8 | +4.7 | - |
| Interface: measured properties | +0.8 | +4.5 | +1.2 | - |
| Interface: and the authors' geometry | -0.5 | +3.2 | +0.5 | - |
| **Interface: and bosses** | **-2.0** | **+1.6** | **-1.0** | - |

- **The wall temperature error was mostly bad input data.** The measured composite stores about 27 % more heat per volume at 23 C
  than the set I had used, and more still when warm. That alone removes 3.5-4.3 K of the interface error.
- **The bosses then lower the gas by 1.9-3.6 K.** The authors report about 4.5 K for a 3-minute fill in their own model.
- **The gas error is now centred on zero (mean +0.1 K) but still spreads over 5 K.** The two 8 g/s fills are nominally the same,
  yet the model is 3.1 K too cold on one and 2.1 K too hot on the other. The likely cause is the fuel temperature: neither source
  gives its history, only -20 C, and 5 K on it moves the gas by about 4 K. In Fig. 8a the measured gas reaches 64 C at 30 s
  where the model has 56 C, which points to warmer fuel early on. **An average near zero on four fills is not proof.**
- **Fig. 8a may have ended at a higher pressure than its caption says** (750 bar, against about 815 bar for the paper's own end
  criterion). That would change its gas error from -3.1 to -1.0 K; see the 40 L tank below.
- **It does not depend much on the convection model.** The paper also gives a correlation measured on this tank. It is well below
  the calibrated one late in the fill (about 600 against 1350 W/m2K), but the final gas error changes by only 0.7-1.2 K, except for
  the Air Liquide fill (+5.6 K), whose gas was stratified, outside the correlation's stated range.
- **The authors' own model, run with the real inlet history, is 1.5 K (gas) and 1.3 K (interface) too cold on Fig. 8a.** Mine, with
  their correlation, is 2.4 and 2.7 K too cold.
- **The boss model is crude.** It is one lump at uniform temperature. In the paper's Fig. 7 the boss heat flow keeps rising slowly
  through the fill (about 640 to 710 W), while mine falls from 720 to 440 W, so the real bosses probably store more heat
  than 2.2 kJ/K. That capacity already equals 2.5 kg of aluminium.

**What this does not show.** The 29 L JRC tank has steel bosses and no measured properties, so its +4.9 K mean error is still
unexplained, though the same two causes are the obvious suspects. The geometry study and the nominal Phase 2 map use generic
properties and no bosses, and are unchanged; the measured properties were later added to the Monte Carlo ranges.

Figure: `figures/fig13_validation_hytransfer_measured.png`; `results/validation_hytransfer_measured.csv` and `..._boss.csv`.

## Type III check with measured inlet histories: HyTransfer 40 L (`scripts/validate_type3_40l.py`)

**The model runs 5-7 K too hot here as well. Convection is not the cause. The published measurements do not close an energy
balance on this tank's wall either, by about 30 %, and I do not know why.** This is the best-documented tank so far. Its wall properties were measured, and for two JRC
fills so were the inlet temperature and pressure (Melideo et al. 2015). An aluminium liner also removes the plastic-liner
questions. Geometry and all primary choices were fixed before the first run; nothing is fitted. Error at 190 s (K):

| Fill | Gas | Liner/composite | Outer surface | RMS from 20 s, gas / liner |
|---|---|---|---|---|
| EXP01, -20 C fuel | +5.2 | +6.3 | +1.4 | 5.9 / 5.9 |
| EXP02, 0 C fuel, then -30 to -38 C | +6.2 | +6.9 | +1.7 | 6.6 / 6.5 |

**Energy balance from the measurements alone.** Using measured pressure, gas and inlet temperature, and the measured liner
temperature, with no convection model:

| By 190 s | Left the gas | In the liner | In the composite | Unaccounted for |
|---|---|---|---|---|
| EXP01 | 823 kJ | 294 kJ | 292 kJ | 237 kJ (29 %) |
| EXP02 | 886 kJ | 295 kJ | 326 kJ | 264 kJ (30 %) |

- **It is not convection.** Gas and liner are too hot by similar amounts, and across the whole h_scale band neither drops below
  +4.3 K. The model stores too little heat, or is given too much.
- **Metal ends cannot be the main answer.** I described this tank earlier as having no bosses, which is what Bourgeois et al. say.
  Melideo et al. say it has two metallic bosses and draw them. But holding the missing heat would take 6.6-7.5 kg of aluminium
  even if it became as hot as the gas, and the vessel's published mass leaves about 0.3 kg beyond the modelled wall. Only parts
  outside that mass (valve, plugs, test fittings) or a wrong wall mass could change this.
- **How firm is the 30 %?** Shifting one reading at a time (inlet or gas by 2 K, liner sensor by 3 K, liner 1 mm thicker or thinner)
  gives 21-37 %, so no single one removes it. Several together could shrink it a lot. The same calculation closes to within
  2 % on a simulated fill, so the method itself is not the cause.
- **Half of it appears in the first 20 s.** The modelled liner is already 6 K too hot by then and stays about 6 K too hot. The
  in-tank pressure is my estimate in this period, but its shape is not the cause: joining it to the inlet curve at 8, 18 or 40 s
  leaves the final share at 28-32 % and the gas error at +4.9 to +6.3 K. (8 s is probably more realistic than the 18 s fixed
  beforehand, judging by the flow a 3 mm injector can pass.) A slow inlet sensor cannot explain it alone: the fuel would have had
  to be more than 30 K colder than measured for the whole 20 s. After that the unaccounted share is 19-20 %.
- **What could still explain it:** gas or liner sensors that do not represent the averages, the flow or pressure data, wall
  dimensions, or heat going to parts outside the vessel. The data here cannot separate these.
- **The liner thickness is the weakest input.** It is scaled from a figure, not stated. 4 and 6 mm give gas errors of +7.2 and
  +3.5 K in EXP01. The published mass rules out a liner much thicker than 6 mm if the wall is uniform.
- **The inlet history matters.** Using the nominal instead of the measured fuel temperature changes the EXP02 gas error from +6.2 to
  -0.4 K. Agreement found with nominal inlet temperatures, as on the 36 L tank, should be read with that in mind.
- **Evidence against a missing heat sink.** For another fill of this tank (Fig. 8b), Bourgeois et al. use a similar model without
  bosses and end only 1.8 K (gas) and 1.7 K (liner) too hot. Their convection correlation was partly fitted to this tank, and they do
  not give their wall thicknesses. My model gives -0.3 K (gas) on that fill with an assumed constant -20 C inlet. Its caption says 750 bar, but the paper's end criterion (100 % state of charge) needs about 815 bar, which gives
  +1.6 K. The same doubt applies to Fig. 8(a) of the 36 L tank: its -3.1 K would become -1.0 K.
- **Other caveats.** The gas and liner readings are single sensors near the top. The JRC's own CFD model was also too hot at them, by 3-4 K.

**What this changes.** The over-prediction is not specific to plastic liners, and it survives measured inlet histories. This tank does
not confirm the boss explanation found for the 36 L tank, nor contradict it. Until the energy balance closes, I would not use the
size of the error on this tank to correct other results, and none has been corrected.

Figure: `figures/fig14_validation_type3_40l.png`; `results/validation_type3_40l.csv`, `results/type3_40l_energy_balance.csv`.

## Geometry study (`scripts/run_geometry_study.py`)

125 L total storage (about 5 kg H2 at 70 MPa), 3 min fill 2 to 70 MPa, -40 C fuel, 20 C ambient, using the calibrated `h_scale`.
Tanks are generic Type IV (4 mm HDPE liner, composite thickness 0.1 D, cited nominal wall properties; see Model).

- Splitting storage into more, smaller tanks lowers peak gas temperature (60.9 C with 1 tank to 52.9 C with 8, an 8.0 K
  drop) and raises the warmest fuel temperature that still meets the 85 C limit by 19.5 K (-13.2 C to +6.3 C).
- The trend follows surface-area-to-volume ratio: the single-tank L/D sweep falls on the same line as the multi-tank sweep
  (every L/D point within 0.1 K of a fit to the multi-tank points).
- Composite thickness has no measurable effect over a 3-minute fill (fixed 39 mm wall vs thickness scaled with D: at most
  0.008 K difference in peak temperature; heat penetrates only the liner and the first few mm of composite), so S/V, not
  wall mass, is the lever for these tanks. This does not carry over to metal liners, where Woodfield et al. found wall heat
  capacity matters.
- The trend was also present before calibration (h_scale = 1: 7.5 K drop in peak temperature, 16.5 K gain in allowed fuel
  temperature); calibration moved peak temperatures 2.0-2.5 K cooler.
- **Splitting storage also raises the risk of hot spots.** Tanks filled in parallel share the flow, so each needs a smaller injector
  to stay mixed: 3.4 mm at most with 8 tanks in 3 min, against 9.5 mm with one (see Hot spots in Phase 2). The cooler average
  temperatures above only count if the gas is mixed.

Caveats: one fill duration, one ambient, constant fuel temperature, no hose or valve model, no J2601 warm-up ramp,
equal flow split between parallel tanks, one generic wall for every tank size (published liners run from 2.7 to 5 mm).


## Effect of the property backend

Re-running everything with CoolProp instead of the built-in Abel-Noble approximation (this comparison was made with the
earlier, uncited wall properties):

- Calibrated `h_scale` changed from 5.14 to 5.2.
- Validation peak errors changed by -0.5 to +0.2 K. The pattern (always over-predicting, about as much as the authors'
  model, worst for vessel C) did not change.
- Geometry study: peak temperatures 0.7-1.1 K cooler, allowed fuel temperatures 0.5-1.0 K warmer. The 1-to-8-tank effect
  shrank slightly (8.4 to 8.1 K in peak temperature, 20.6 to 20.1 K in fuel temperature). No conclusion changed.

The property approximation is therefore a small error source next to the validation errors above. One testing gap:
the pytest suite runs full fills only with the built-in backend. CoolProp is checked against it in
`scripts/check_coolprop.py` (density within 1 %, peak temperature for one fill within 1.3 K), but no automated
test runs a full fill with CoolProp.

## Effect of citing the wall properties

Replacing the uncited "typical" Type IV values with the cited nominal set (see Model) changed:
- Geometry study: peak temperatures 0.2-0.3 K warmer and allowed fuel temperatures 0.4-1.1 K colder. The 1-to-8-tank
  effect is almost unchanged (8.1 to 8.0 K in peak temperature, 20.1 to 19.5 K in fuel temperature).
- Pre-cooling map: where pre-cooling was needed before and after, the required fuel is 0.1-2.6 K colder (0.9 K on
  average). 90 of 200 points now need pre-cooling (was 87).
- Monte Carlo: the sensitivity ranking changed for long fills (see Phase 2). The old +/-20 % judgment range made the
  composite look unimportant.

The validation, and therefore h_scale, is unaffected: the Woodfield vessels use their own published properties.

## Phase 2: pre-cooling map and Monte Carlo (`scripts/run_precooling_map.py`)

Question: how cold must the fuel be to keep the gas at or below 85 C, across ambient temperature, initial tank pressure
and fill time, and how sure is that answer?

**Set-up.** Single 125 L Type IV tank (L/D 2, the geometry-study baseline), linear pressure ramp to 70 MPa (or 100 % state of charge, if reached first), gas and wall
starting at ambient. For each point the model finds the warmest constant fuel temperature that keeps peak gas
temperature at or below 85 C. "None" means fuel at ambient temperature already meets the limit.
Grid: ambient -40 to 50 C (10 K steps) x initial pressure 2 / 5 / 10 / 20 MPa x fill time 2 / 3 / 5 / 7.5 / 10 min
(200 points). Results in `results/precooling_map.csv`, map in `figures/fig5_precooling_map.png`.

**Deterministic map (calibrated h_scale).**

- Pre-cooling is needed at 90 of 200 points. The hardest case on the grid (50 C ambient, 2 MPa start, 2 min fill)
  needs fuel at -25.7 C. No point needs fuel colder than -40 C and none is infeasible.
- At ambient -10 C and below, no pre-cooling is needed at any initial pressure or fill time.
- Initial pressure matters as much as fill time. At 20 C ambient and 3 min: -13.2 C fuel from 2 MPa, -9.4 C from 5 MPa,
  -1.6 C from 10 MPa, and none from 20 MPa.
- Every fill that ends exactly at the limit ends at 85 C and 70 MPa, so at 85.6 % state of charge (SOC). Colder fuel
  than the map value gives a fuller tank.
- **Fills stop at 70 MPa or at 100 % SOC, whichever comes first** (`FillScenario.soc_stop`). Only four points reach 100 % first, all
  at -40 C ambient from 20 MPa in 3 to 10 min. They stop at 67.7-69.9 MPa, up to 27 s early. Before this stop was added they
  ran on to as much as 102 %. None of them needs pre-cooling, so no fuel temperature in the map changed. The Monte Carlo was
  not rerun: its fullest sample reaches 97.6 %. The stop assumes the station knows the SOC exactly; a real one estimates it
  from pressure and temperature signals.

**Do not read this as "-40 C pre-cooling is more than needed".** The map is warmer than the -40 C fuel used for the
fastest standard fills. Several things the model leaves out push the other way:
- It tracks bulk (mean) gas temperature. With a wide injector, slow fills can leave much hotter gas at the top (see Hot spots
  below); for this single tank with typical injectors, the published mixing rule predicts little of this.
- Fuel is assumed at its set temperature from the first second; station hose and heat-exchanger warm-up is not modelled.
- The tank starts at ambient; a vehicle parked in the sun can start hotter.
- It covers one generic tank, while a fill standard has to cover worst-case tanks.
The absolute numbers are for this generic tank and model, not a fuelling recommendation. (Against that, the
validations show the model over-predicting bulk temperature: by 4-8 K on the Woodfield 205 L and 39 L vessels, by 3-6 K on the
29 L Type IV tank, and by 0-6 K on the 36 L one with its measured wall but no bosses, as in Phase 2. That errs on the cold-fuel
side. The measured wall below pushes the other way, so the net direction for a real tank is not established.)

**Monte Carlo (initial pressure 2 MPa, the hottest case).** 400 Latin-hypercube samples, the same samples reused at all
50 (ambient, fill time) points (20,000 solves):

- `h_scale`: log-uniform over 3.1-11.9, the range the calibration cannot rule out (see Validation; written to
  `results/h_scale_band.csv` by `scripts/validate_woodfield.py`).
- Liner and composite conductivity and volumetric heat capacity: each uniform between the lowest and highest cited
  value (liner k 0.38-0.51 W/m K, liner rho*cp 1.49-1.99 MJ/m3 K, CFRP k 0.50-0.74 W/m K, CFRP rho*cp
  1.46-2.05 MJ/m3 K; `h2fill.precool.WALL_RANGES`).

The wall ranges span four published sources (two of them for the same tank, one of them measured), and the h_scale band uses a
judgment threshold. The percentiles are therefore conditional on these ranges, not calibrated probabilities. The nominal
(SAE J2601) set sits near the top of the cited liner heat-capacity range, so the Monte Carlo median is up to 1.5 K
colder than the nominal map.
Results in `results/precooling_mc_summary.csv` (per-sample values in `precooling_mc_samples.csv`);
figure `figures/fig6_precooling_mc.png`.

- The median is between 1.5 K colder and 0.4 K warmer than the nominal map. The 5th percentile (95 % of samples meet the
  limit) is 1.3-3.4 K colder than nominal. The P5-P95 spread is 1.4-5.6 K. At 20 C ambient and 3 min: P5 -15.8 C,
  P50 -14.3 C, P95 -12.8 C (nominal -13.2 C). These figures cover the 26 points where every sample needs pre-cooling.
- **Adding the measured wall widened one range and moved the results little.** It lowered the floor of the composite heat
  capacity from 1.67 to 1.46 MJ/m3 K; the other limits barely changed. With the same random samples, the required fuel is 0.2 K
  colder on average and at most 1.4 K. The largest shift in a 5th percentile is 0.7 K, at 10 min. The nominal map is unchanged.
- **Which input matters depends on fill time.** Share of variance from a linear fit (R2 = 0.99 in each case):

  | Case | Liner k | Liner rho*cp | h_scale | CFRP k | CFRP rho*cp |
  |---|---|---|---|---|---|
  | 40 C, 2 min | 43 % | 31 % | 21 % | 2 % | 2 % |
  | 20 C, 3 min | 44 % | 29 % | 15 % | 7 % | 5 % |
  | 20 C, 10 min | 23 % | 12 % | 6 % | 35 % | 24 % |

  Median Spearman correlation over the grid, by fill time:

  | Fill time | h_scale | Liner k | Liner rho*cp | CFRP k | CFRP rho*cp |
  |---|---|---|---|---|---|
  | 2 min | 0.43 | 0.62 | 0.59 | 0.18 | 0.18 |
  | 3 min | 0.41 | 0.61 | 0.57 | 0.28 | 0.26 |
  | 5 min | 0.39 | 0.55 | 0.52 | 0.41 | 0.36 |
  | 7.5 min | 0.34 | 0.48 | 0.46 | 0.52 | 0.45 |
  | 10 min | 0.32 | 0.41 | 0.41 | 0.58 | 0.49 |

  For fast fills (up to about 5 min) the liner dominates: the 4 mm HDPE liner (about 0.008 m2K/W) is a much larger
  resistance than the gas-side film (about 0.002 m2K/W at h = 600 W/m2K). In 3 minutes heat penetrates roughly
  sqrt(alpha t), about 7 mm, so the liner's ability to absorb heat sets the flow. In longer fills heat reaches the composite,
  and CFRP through-thickness conductivity becomes the largest single factor, with CFRP heat capacity second at 10 min. h_scale is third at
  2-3 min and last or close to last in the longest fills: its factor-of-four range moves the answer by about 1 K.
- **This corrects the earlier finding.** With uncited values and +/-20 % ranges the liner led at every fill time: the
  composite was about 3 % of the variance at 20 C / 3 min, and the median Spearman of its conductivity at 10 min was 0.47 (now 0.58). A likely
  cause, not tested separately, is the uncited composite conductivity (0.70 W/m K). At the cited nominal 0.50 W/m K the
  composite is a larger resistance, so it matters more once heat reaches it.
- Consequence: narrowing the liner properties matters most for fast fills, both CFRP properties for slow
  ones, and a better h calibration matters less than either. This depends on the cited ranges and on the h_scale band,
  which was calibrated on Al-lined vessels.

**The one measured wall needs colder fuel than the nominal one** (`scripts/measured_wall_precooling.py`). With the properties measured
on the 36 L tank, varying with temperature, in the same generic 125 L tank:

| Fill time | 2 min | 3 min | 5 min | 7.5 min | 10 min |
|---|---|---|---|---|---|
| Colder than nominal by (K), mean over ambient temperatures | 1.6 | 1.9 | 2.0 | 2.2 | 2.4 |
| Range (K) | 0.7-2.6 | 0.8-3.0 | 0.9-3.1 | 1.0-3.5 | 1.1-3.9 |

  The table covers the 27 points where every wall tested needs pre-cooling. (The Monte Carlo figures above cover 26, where every
  random sample does.) At two more points the answer itself changes: 0 C ambient with a 5 min fill, and -10 C with a 2 min fill,
  need no pre-cooling with the nominal wall but -2.1 C and -10.5 C fuel with the measured one.

- **It lies at or below the cold end of the Monte Carlo,** under its 5th percentile at 5 of the 27 points, by up to 0.8 K, all of them
  7.5-10 min fills. As constants, this set only reaches about the 5th percentile, because its low conductivities and low composite
  heat capacity act together. The change of the properties with temperature, which the Monte Carlo cannot represent, does the
  rest. So the 5th percentile should not be read as a safe limit.
- **This is an effect of the wall alone, not a claim that real tanks need colder fuel.** The model leaves out the bosses, which act the
  other way: on the 36 L tank they lowered the gas by 2-4 K. The two numbers cannot be subtracted. One is gas temperature and
  the other fuel temperature (5 K of fuel is worth roughly 3-4 K of gas), and the boss effect may be different in a 125 L tank.
- The nominal map keeps the SAE J2601 values, so that it stays comparable with the rest of the project.

**Hot spots: which injectors keep the gas mixed?** (`scripts/hot_spot_study.py`, `h2fill.mixing`)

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

**Phase 2 limitations** (in addition to those above): one tank size and shape; linear pressure ramp (no J2601 ramp-rate
tables or communication protocol); constant fuel temperature; a single gas temperature (hot spots are only checked, see above); no hot-soak; no bosses; the Monte Carlo covers
only the 2 MPa start; wall-property ranges span only four published sources, one of them measured, and are sampled
independently; wall thickness is not varied in the Monte Carlo (it matters by at most 0.5 K, see Model).

## Run

    pip install -r requirements.txt
    python scripts/validate_woodfield.py        # calibrates h_scale, writes the h_scale band, results + figures
    python scripts/validate_jrc_type4.py        # blind Type IV check (needs the h_scale results above)
    python scripts/validate_jrc_transient.py    # the same tank, two time-resolved fills
    python scripts/validate_jrc_equilibrium.py  # the same tank, ten fills from thermal equilibrium
    python scripts/validate_hytransfer.py       # a second Type IV tank (36 L)
    python scripts/wall_temperature_dependence.py  # both tanks with temperature-dependent wall properties
    python scripts/validate_hytransfer_measured.py  # 36 L tank with measured wall properties and bosses
    python scripts/validate_type3_40l.py       # 40 L Type III tank with measured inlet histories, energy balance (run after the line above)
    python scripts/boss_heat_share_study.py     # bosses sized from a published 23 % heat share
    python scripts/dome_wall_study.py           # both tanks with a separate wall for the domes
    python scripts/wall_thickness_sensitivity.py  # generic wall against published dimensions
    python scripts/boss_bounding_study.py       # can the end bosses explain the Type IV over-prediction?
    python scripts/run_geometry_study.py        # uses the calibrated h_scale
    python scripts/measured_wall_precooling.py  # Phase 2 with the wall measured on the 36 L tank, against the nominal one
    python scripts/run_precooling_map.py        # Phase 2; about 30 min on 8 cores (--quick for a smoke test,
                                                #   --plot-only to redraw figures from saved results)
    python scripts/hot_spot_study.py            # which injectors keep the gas mixed, and the cost of a hot-spot margin
    pytest -q

## Next

1. Explain why the 40 L tank's measurements do not close an energy balance, and the 29 L tank's remaining error. Most useful would be
   an in-tank pressure or mass-flow record, averaged temperatures for EXP01/EXP02, or the 40 L tank's wall drawing.
2. Add the station side (pre-cooler duty, compression energy).
