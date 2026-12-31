# Pre-cooling map and Monte Carlo

[Back to the README](../README.md)

Scripts: `scripts/run_precooling_map.py`, `scripts/measured_wall_precooling.py`. Other pages and the code call this study "Phase 2".

Question: how cold must the fuel be to fill the tank completely with the gas at or below 85 C, across ambient temperature, initial tank pressure
and fill time, and how sure is that answer?

**Set-up.** Single 125 L Type IV tank (L/D 2, the geometry-study baseline), gas and wall starting at ambient, linear pressure ramp that goes on
until the tank is 100 % full ([when a fill ends](model.md#when-a-fill-ends)). For each point the model finds the warmest constant fuel temperature
that allows this with peak gas temperature at or below 85 C. "None" means fuel at ambient temperature already meets the limit.
Grid: ambient -40 to 50 C (10 K steps) x initial pressure 2 / 5 / 10 / 20 MPa x fill time 2 / 3 / 5 / 7.5 / 10 min
to 70 MPa (200 points). Results in `results/precooling_map.csv`, map in `figures/fig5_precooling_map.png`.

![precooling map](../figures/fig5_precooling_map.png)

**Deterministic map (calibrated h_scale).**

- Pre-cooling is needed at 98 of 200 points. The hardest case on the grid (50 C ambient, 2 MPa start, 2 min fill)
  needs fuel at -29.5 C. No point needs fuel colder than -40 C and none is infeasible.
- At ambient -20 C and below, no pre-cooling is needed at any initial pressure or fill time. At -10 C, only the 2 min fill from 2 MPa needs it.
- **"None" assumes the fuel arrives at ambient temperature.** Hydrogen warms when throttled from high-pressure storage. With no cooler
  at all, 24 of the 102 "none" points would reach 85 C before the tank is full; an air cooler that brings the gas back to ambient is enough
  ([station.md](station.md)).
- Initial pressure matters as much as fill time. At 20 C ambient and 3 min: -17.7 C fuel from 2 MPa, -14.6 C from 5 MPa,
  -8.5 C from 10 MPa, and +8.8 C from 20 MPa.
- Every fill in the map ends 100 % full. Those at the warmest allowed fuel end at 85 C and 87.3 MPa; the ones that need no pre-cooling end at
  67.7-87.0 MPa.
- **These results replace a map that ended fills at 70 MPa** (or at 100 % full, if sooner), where the hottest fills were only 86 % full. It had 90 points needing
  pre-cooling and -25.7 C as the hardest case. Where both maps need pre-cooling, filling completely takes fuel 3.8-13.0 K colder (6.1 K on average).
  The change grows with the starting pressure, from 4.5 K on average at 2 MPa to 10.1 K at 20 MPa. Fill time makes little difference to it.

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
side. On tanks above 205 L the model reads about right or too cold ([large tanks](large-tanks.md)), so do not carry this over to them. The measured wall below pushes the other way, so the net direction for a real tank is not established.)

**Monte Carlo (initial pressure 2 MPa, the hottest case).** 400 Latin-hypercube samples, the same samples reused at all
50 (ambient, fill time) points (20,000 solves):

- `h_scale`: log-uniform over 3.1-11.9, the range the calibration cannot rule out (see [validation-woodfield.md](validation-woodfield.md); written to
  `results/h_scale_band.csv` by `scripts/validate_woodfield.py`).
- Liner and composite conductivity and volumetric heat capacity: each uniform between the lowest and highest cited
  value (liner k 0.38-0.51 W/m K, liner rho*cp 1.49-1.99 MJ/m3 K, CFRP k 0.50-0.74 W/m K, CFRP rho*cp
  1.46-2.05 MJ/m3 K; `h2fill.precool.WALL_RANGES`).

The wall ranges span four published sources (two of them for the same tank, one of them measured), and the h_scale band uses a
judgment threshold. The percentiles are therefore conditional on these ranges, not calibrated probabilities. The nominal
(SAE J2601) set sits near the top of the cited liner heat-capacity range, so the Monte Carlo median is up to 1.4 K
colder than the nominal map.
Results in `results/precooling_mc_summary.csv` (per-sample values in `precooling_mc_samples.csv`);
figure `figures/fig6_precooling_mc.png`.

![precooling mc](../figures/fig6_precooling_mc.png)

- The median is between 1.4 K colder and 0.8 K warmer than the nominal map. The 5th percentile (95 % of samples meet the
  limit) is 1.1-3.2 K colder than nominal. The P5-P95 spread is 1.2-6.5 K. At 20 C ambient and 3 min: P5 -19.9 C,
  P50 -18.5 C, P95 -17.1 C (nominal -17.7 C). These figures cover the 28 points where every sample needs pre-cooling.
- **Adding the measured wall widened one range and moved the results little.** It lowered the floor of the composite heat
  capacity from 1.67 to 1.46 MJ/m3 K; the other limits barely changed. With the same random samples, the required fuel is 0.2 K
  colder on average and at most 1.4 K. The largest shift in a 5th percentile is 0.7 K, at 10 min. (This comparison was made when fills ended at 70 MPa, and was not repeated.)
- **Which input matters depends on fill time.** Share of variance from a linear fit (R2 = 0.99 in each case):

  | Case | Liner k | Liner rho*cp | h_scale | CFRP k | CFRP rho*cp |
  |---|---|---|---|---|---|
  | 40 C, 2 min | 45 % | 31 % | 18 % | 4 % | 3 % |
  | 20 C, 3 min | 43 % | 27 % | 12 % | 11 % | 8 % |
  | 20 C, 10 min | 19 % | 10 % | 4 % | 40 % | 27 % |

  Median Spearman correlation over the grid, by fill time:

  | Fill time | h_scale | Liner k | Liner rho*cp | CFRP k | CFRP rho*cp |
  |---|---|---|---|---|---|
  | 2 min | 0.39 | 0.63 | 0.59 | 0.23 | 0.22 |
  | 3 min | 0.37 | 0.60 | 0.56 | 0.33 | 0.30 |
  | 5 min | 0.34 | 0.52 | 0.50 | 0.48 | 0.41 |
  | 7.5 min | 0.31 | 0.44 | 0.43 | 0.57 | 0.48 |
  | 10 min | 0.28 | 0.37 | 0.38 | 0.62 | 0.53 |

  For fast fills (up to about 5 min) the liner dominates: the 4 mm HDPE liner (about 0.008 m2K/W) is a much larger
  resistance than the gas-side film (about 0.002 m2K/W at h = 600 W/m2K). In 3 minutes heat penetrates roughly
  sqrt(alpha t), about 7 mm, so the liner's ability to absorb heat sets the flow. In longer fills heat reaches the composite,
  and CFRP through-thickness conductivity becomes the largest single factor, with CFRP heat capacity second at 10 min. h_scale is third at
  2-3 min and last in fills of 5 min or more: its factor-of-four range moves the answer by about 1 K.
- **This corrects the earlier finding.** With uncited values and +/-20 % ranges the liner led at every fill time: the
  composite was about 3 % of the variance at 20 C / 3 min, and the median Spearman of its conductivity at 10 min was 0.47 (now 0.62). A likely
  cause, not tested separately, is the uncited composite conductivity (0.70 W/m K). At the cited nominal 0.50 W/m K the
  composite is a larger resistance, so it matters more once heat reaches it.
- Consequence: narrowing the liner properties matters most for fast fills, both CFRP properties for slow
  ones, and a better h calibration matters less than either. This depends on the cited ranges and on the h_scale band,
  which was calibrated on Al-lined vessels.

**The one measured wall needs colder fuel than the nominal one** (`scripts/measured_wall_precooling.py`). With the properties measured
on the 36 L tank, varying with temperature, in the same generic 125 L tank:

| Fill time | 2 min | 3 min | 5 min | 7.5 min | 10 min |
|---|---|---|---|---|---|
| Colder than nominal by (K), mean over ambient temperatures | 1.7 | 1.7 | 2.1 | 2.0 | 2.2 |
| Range (K) | 0.6-2.8 | 0.7-2.9 | 0.8-3.4 | 0.9-3.3 | 0.9-3.6 |

  The table covers the 29 points where every wall tested needs pre-cooling. (The Monte Carlo figures above cover 28, where every
  random sample does.) At two more points the answer itself changes: 0 C ambient with a 7.5 min fill, and -10 C with a 3 min fill,
  need no pre-cooling with the nominal wall but -0.3 C and -10.5 C fuel with the measured one.

- **It lies at or below the cold end of the Monte Carlo,** under its 5th percentile at 9 of the 29 points, by up to 0.9 K, all of them
  fills of 5 min or more. As constants, this set only reaches about the 5th percentile, because its low conductivities and low composite
  heat capacity act together. The change of the properties with temperature, which the Monte Carlo cannot represent, does the
  rest. So the 5th percentile should not be read as a safe limit.
- **This is an effect of the wall alone, not a claim that real tanks need colder fuel.** The model leaves out the bosses, which act the
  other way: on the 36 L tank they lowered the gas by 2-4 K. The two numbers cannot be subtracted. One is gas temperature and
  the other fuel temperature (5 K of fuel is worth roughly 4-5 K of gas), and the boss effect may be different in a 125 L tank.
- The nominal map keeps the SAE J2601 values, so that it stays comparable with the rest of the project.

**Limitations** (in addition to those of the model itself): one tank size and shape; linear pressure ramp (no J2601 ramp-rate
tables or communication protocol); constant fuel temperature; a single gas temperature (hot spots are [checked separately](hot-spots.md)); no hot-soak; no bosses; the Monte Carlo covers
only the 2 MPa start; wall-property ranges span only four published sources, one of them measured, and are sampled
independently; wall thickness is not varied in the Monte Carlo (it matters by at most 0.5 K, see [model.md](model.md)).
