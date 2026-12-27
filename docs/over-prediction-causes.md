# What causes the Type IV over-prediction?

[Back to the README](../README.md)

Three explanations were tested on the 29 L and 36 L tanks, in this order. The outcome for the 36 L tank is in
[validation-hytransfer-36l.md](validation-hytransfer-36l.md#hytransfer-36-l-with-measured-properties-and-bosses-scriptsvalidate_hytransfer_measuredpy).

## Do temperature-dependent wall properties explain it? (`scripts/wall_temperature_dependence.py`)

**No.** An earlier version of this write-up listed this as a leading candidate, because polyethylene stores about 30 % more heat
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

![wall temperature dependence](../figures/fig10_wall_temperature_dependence.png)

## Do the domes explain it? (`scripts/dome_wall_study.py`)

**No.** An earlier version of this write-up listed extra composite in the domes as a candidate. Two things count against it:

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

![dome wall study](../figures/fig11_dome_wall_study.png)

## Do the bosses explain it? Sized from a published heat share (`scripts/boss_heat_share_study.py`)

*This section was written before I had the full paper. The [36 L page](validation-hytransfer-36l.md) repeats the check with its data and supersedes the
conclusion about the wall temperature.*

**Probably most of the gas error on the 36 L tank, if the published share is right. Not all of it, and not the wall
temperature.** The HyTransfer project's final webinar (Air Liquide, 7 December 2016, slide "Type IV - impact of bosses") says
the bosses take 23 % of the heat passing through the wall in a 3-minute fill of the 36 L tank. The model gives them none.

**Method, fixed before the first run.** The boss is the lumped heat sink of the [bounding study](validation-jrc-29l.md). Its heat capacity is solved so that it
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


![boss heat share](../figures/fig12_boss_heat_share.png)
