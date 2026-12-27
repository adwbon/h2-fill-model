# Pre-cooling map and Monte Carlo

[Back to the README](../README.md)

Scripts: `scripts/run_precooling_map.py`, `scripts/measured_wall_precooling.py`. Other pages and the code call this study "Phase 2".

Question: how cold must the fuel be to keep the gas at or below 85 C, across ambient temperature, initial tank pressure
and fill time, and how sure is that answer?

**Set-up.** Single 125 L Type IV tank (L/D 2, the geometry-study baseline), linear pressure ramp to 70 MPa (or 100 % state of charge, if reached first), gas and wall
starting at ambient. For each point the model finds the warmest constant fuel temperature that keeps peak gas
temperature at or below 85 C. "None" means fuel at ambient temperature already meets the limit.
Grid: ambient -40 to 50 C (10 K steps) x initial pressure 2 / 5 / 10 / 20 MPa x fill time 2 / 3 / 5 / 7.5 / 10 min
(200 points). Results in `results/precooling_map.csv`, map in `figures/fig5_precooling_map.png`.

![precooling map](../figures/fig5_precooling_map.png)

**Deterministic map (calibrated h_scale).**

- Pre-cooling is needed at 90 of 200 points. The hardest case on the grid (50 C ambient, 2 MPa start, 2 min fill)
  needs fuel at -25.7 C. No point needs fuel colder than -40 C and none is infeasible.
- At ambient -10 C and below, no pre-cooling is needed at any initial pressure or fill time.
- **"None" assumes the fuel arrives at ambient temperature.** Hydrogen warms when throttled from high-pressure storage. With no cooler
  at all, 29 of the 110 "none" points would exceed 85 C; an air cooler that brings the gas back to ambient is enough
  ([station.md](station.md)).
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
- It tracks bulk (mean) gas temperature. With a wide injector, slow fills can leave much hotter gas at the top (see
  [hot-spots.md](hot-spots.md)); for this single tank with typical injectors, the published mixing rule predicts little of this.
- Fuel is assumed at its set temperature from the first second; station hose and heat-exchanger warm-up is not modelled.
- The tank starts at ambient; a vehicle parked in the sun can start hotter.
- It covers one generic tank, while a fill standard has to cover worst-case tanks.
The absolute numbers are for this generic tank and model, not a fuelling recommendation. (Against that, the
validations show the model over-predicting bulk temperature: by 4-8 K on the Woodfield 205 L and 39 L vessels, by 3-6 K on the
29 L Type IV tank, and by 0-6 K on the 36 L one with its measured wall but no bosses, as in Phase 2. That errs on the cold-fuel
side. The measured wall below pushes the other way, so the net direction for a real tank is not established.)

**Monte Carlo (initial pressure 2 MPa, the hottest case).** 400 Latin-hypercube samples, the same samples reused at all
50 (ambient, fill time) points (20,000 solves):

- `h_scale`: log-uniform over 3.1-11.9, the range the calibration cannot rule out (see [validation-woodfield.md](validation-woodfield.md); written to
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

![precooling mc](../figures/fig6_precooling_mc.png)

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

**Limitations** (in addition to those of the model itself): one tank size and shape; linear pressure ramp (no J2601 ramp-rate
tables or communication protocol); constant fuel temperature; a single gas temperature (hot spots are [checked separately](hot-spots.md)); no hot-soak; no bosses; the Monte Carlo covers
only the 2 MPa start; wall-property ranges span only four published sources, one of them measured, and are sampled
independently; wall thickness is not varied in the Monte Carlo (it matters by at most 0.5 K, see [model.md](model.md)).
