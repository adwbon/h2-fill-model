# H2 tank fill model: how tank geometry sets the fill temperature

An open, from-scratch model of a 70 MPa hydrogen vehicle tank fill, built from public sources only and
written as an independent study. It asks: for a fixed amount of on-board storage, how much do
**surface-area-to-volume ratio, number of tanks, and L/D** change the gas temperature during a fast fill,
and therefore how much pre-cooling is needed?

**Status:** Phase 1 complete (model, validation against published experiments, geometry study). Phase 2 complete
(pre-cooling map over ambient temperature, initial pressure and fill time, with a Monte Carlo on uncertain inputs).
Validation is good for the 205 L vessel and shows a known over-prediction for thick-walled vessels (see below).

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
Kuroki et al. (2023), stated there to be close to the values set in SAE J2601. Two other published sets, both for the
JRC-tested 29 L Type IV tank, give the spread used in the Monte Carlo:

| Source | Liner k (W/m K) | Liner rho (kg/m3) | Liner cp (J/kg K) | CFRP k, through thickness | CFRP rho | CFRP cp |
|---|---|---|---|---|---|---|
| Kuroki et al. 2023, *Energy Technol.* 11, 2300239, doi:10.1002/ente.202300239 (**nominal**) | 0.50 | 945 | 2100 | 0.50 | 1494 | 1120 |
| Molkov, Dadashzadeh & Makarov 2019, *Int. J. Hydrogen Energy* 44, 4374, doi:10.1016/j.ijhydene.2018.12.115 | 0.385 | 945 | 1580 | 0.74 | 1494 | 1120 |
| Melideo & Desideri 2024, *Int. J. Hydrogen Energy* 72, 1287, doi:10.1016/j.ijhydene.2024.05.444 | 0.51 | 950 | 1850 | 0.69 | 1578 | 1298 |

The two JRC-tank sets describe the same vessel yet differ by 18 % in liner volumetric heat capacity and 32 % in liner
conductivity, which shows how loosely these properties are known. Earlier versions of this project used uncited
"typical" values (liner 0.45 / 950 / 2300, CFRP 0.70 / 1550 / 1000); see "Effect of citing the wall properties" below.
Liner thickness (4 mm) and composite thickness (0.1 D) are still generic, not cited.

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

Caveats: one fill duration, one ambient, constant fuel temperature, no hose or valve model, no J2601 warm-up ramp,
equal flow split between parallel tanks, liner and composite thicknesses are generic, not cited.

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

**Set-up.** Single 125 L Type IV tank (L/D 2, the geometry-study baseline), linear pressure ramp to 70 MPa, gas and wall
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
  than the map value gives a fuller tank. At four points (-40 C ambient, 20 MPa start) the fixed 70 MPa end pressure
  gives SOC slightly above 100 % (up to 102 %); a real fill would stop earlier. These are flagged in the CSV.

**Do not read this as "-40 C pre-cooling is more than needed".** The map is warmer than the -40 C fuel used for the
fastest standard fills. Several things the model leaves out push the other way:
- It tracks bulk (mean) gas temperature; real tanks stratify, and local temperatures exceed the mean.
- Fuel is assumed at its set temperature from the first second; station hose and heat-exchanger warm-up is not modelled.
- The tank starts at ambient; a vehicle parked in the sun can start hotter.
- It covers one generic tank, while a fill standard has to cover worst-case tanks.
The absolute numbers are for this generic tank and model, not a fuelling recommendation. (Against that, the validation
shows the model over-predicts bulk temperature, which errs on the cold-fuel side.)

**Monte Carlo (initial pressure 2 MPa, the hottest case).** 400 Latin-hypercube samples, the same samples reused at all
50 (ambient, fill time) points (20,000 solves):

- `h_scale`: log-uniform over 3.1-11.9, the range the calibration cannot rule out (see Validation; written to
  `results/h_scale_band.csv` by `scripts/validate_woodfield.py`).
- Liner and composite conductivity and volumetric heat capacity: each uniform between the lowest and highest cited
  value (liner k 0.385-0.51 W/m K, liner rho*cp 1.49-1.98 MJ/m3 K, CFRP k 0.50-0.74 W/m K, CFRP rho*cp
  1.67-2.05 MJ/m3 K; `h2fill.precool.WALL_RANGES`).

The wall ranges span three published sources (two of them for the same tank), and the h_scale band uses a judgment
threshold. The percentiles are therefore conditional on these ranges, not calibrated probabilities. The nominal
(SAE J2601) set sits at the top of the cited liner heat-capacity range, so the Monte Carlo median is up to 1.3 K
colder than the nominal map.
Results in `results/precooling_mc_summary.csv` (per-sample values in `precooling_mc_samples.csv`);
figure `figures/fig6_precooling_mc.png`.

- The median is between 1.3 K colder and 0.9 K warmer than the nominal map. The 5th percentile (95 % of samples meet the
  limit) is 1.1-3.2 K colder than nominal. The P5-P95 spread is 1.3-5.4 K. At 20 C ambient and 3 min: P5 -15.6 C,
  P50 -14.1 C, P95 -12.6 C (nominal -13.2 C).
- **Which input matters depends on fill time.** Share of variance from a linear fit (R2 = 0.99 in each case):

  | Case | Liner k | Liner rho*cp | h_scale | CFRP k | CFRP rho*cp |
  |---|---|---|---|---|---|
  | 40 C, 2 min | 43 % | 31 % | 23 % | 2 % | 1 % |
  | 20 C, 3 min | 45 % | 29 % | 16 % | 8 % | 2 % |
  | 20 C, 10 min | 26 % | 14 % | 8 % | 42 % | 10 % |

  Median Spearman correlation over the grid, by fill time:

  | Fill time | h_scale | Liner k | Liner rho*cp | CFRP k | CFRP rho*cp |
  |---|---|---|---|---|---|
  | 2 min | 0.45 | 0.62 | 0.60 | 0.19 | 0.13 |
  | 3 min | 0.43 | 0.62 | 0.58 | 0.29 | 0.18 |
  | 5 min | 0.40 | 0.57 | 0.53 | 0.44 | 0.25 |
  | 7.5 min | 0.36 | 0.50 | 0.48 | 0.57 | 0.31 |
  | 10 min | 0.34 | 0.44 | 0.44 | 0.64 | 0.34 |

  For fast fills (up to about 5 min) the liner dominates: the 4 mm HDPE liner (about 0.008 m2K/W) is a much larger
  resistance than the gas-side film (about 0.002 m2K/W at h = 600 W/m2K). In 3 minutes heat penetrates roughly
  sqrt(alpha t), about 7 mm, so the liner's ability to absorb heat sets the flow. In longer fills heat reaches the composite,
  and CFRP through-thickness conductivity becomes the largest single factor. h_scale is third or fourth throughout: its
  factor-of-four range moves the answer by about 1 K.
- **This corrects the earlier finding.** With uncited values and +/-20 % ranges the liner led at every fill time: the
  composite was about 3 % of the variance at 20 C / 3 min, and its median Spearman at 10 min was 0.47 (now 0.64). A likely
  cause, not tested separately, is the uncited composite conductivity (0.70 W/m K). At the cited nominal 0.50 W/m K the
  composite is a larger resistance, so it matters more once heat reaches it.
- Consequence: narrowing the liner properties matters most for fast fills, CFRP through-thickness conductivity for slow
  ones, and a better h calibration matters less than either. This depends on the cited ranges and on the h_scale band,
  which was calibrated on Al-lined vessels.

**Phase 2 limitations** (in addition to those above): one tank size and shape; linear pressure ramp (no J2601 ramp-rate
tables or communication protocol); constant fuel temperature; no stratification or hot-soak; the Monte Carlo covers
only the 2 MPa start; wall-property ranges span only three published sources (no measured data for these tanks);
liner and composite thicknesses are generic.

## Run

    pip install -r requirements.txt
    python scripts/validate_woodfield.py        # calibrates h_scale, writes the h_scale band, results + figures
    python scripts/run_geometry_study.py        # uses the calibrated h_scale
    python scripts/run_precooling_map.py        # Phase 2; about 1 h on 8 cores (--quick for a smoke test,
                                                #   --plot-only to redraw figures from saved results)
    pytest -q

## Next

1. Test against JRC GasTeF Type IV data (19-40 L, 70 MPa, including pre-cooled fills) for a plastic-liner check. These
   are the tanks behind two of the cited property sets, so the check would also constrain the wall properties.
2. Cite liner and composite thicknesses for representative tanks.
3. Add an SOC <= 100 % stop condition, and a stratification or hot-spot margin.
4. Add the station side (pre-cooler duty, compression energy).
