# Large tanks and hydrogen trailers

[Back to the README](../README.md)

Scripts: `scripts/large_tank_study.py`, `scripts/validate_tank_types.py`, `scripts/size_or_time.py`; module `h2fill.large`. Data and sources: [data/large_tanks](../data/large_tanks/README.md).

**Questions.** Does the model still work for tanks far larger than a car's? And how fast can the vessels on a hydrogen tube trailer be filled?

**Answers.**

- **Yes for both composite types, up to the sizes that have been measured.** Type 3 (metal liner) is checked up to 322 L and type 4 (plastic liner) up to 1,544 L. On 244 and 322 L tanks with measured
  histories, filled in 3 to 10 minutes, the model is within 2 C at the end (four fills). On the two largest, both type 4, it reads 2 to 7 C **too cold**, the unsafe direction. Filling them faster or
  slower makes no clear difference ([how this was tested](size-or-time.md)). On small tanks it mostly reads 3 to 8 C too hot.
  The same calibration is used for all.
- **Not verified:** type 3 above 322 L, and type 1 (all steel) at any size. No measured fills were found.
- **In mild weather, heat hardly limits a trailer fill.** At 20 C ambient, the shortest fill without chilling is 0.3 to 1.3 hours. In practice it takes about 4 hours.
- **On a hot day it can.** At 40 C the shortest fill is 0.9 to 3.8 hours for a vessel in open air. For vessels packed on a trailer, with a margin for the model's error, it is 4.9 to 8.4 hours, so
  the usual 4 hours may be too fast. Chilling the hydrogen to 0 C brings every vessel back to between 0.3 and 1.2 hours, even with both allowances.

The [web app](app.md) runs these fills too: choose "Large tank or trailer". It includes the 322 L type 3 tank, and an aluminium-lined wall for your own size, with a notice above 322 L.

## Tank types

| Type | Wall | In this project |
|---|---|---|
| 1 | all steel | trailer tubes, predicted only |
| 2 | metal, hoop-wrapped | left out |
| 3 | metal liner, fully wrapped in composite | tested: 39, 40, 130, 205, **320 and 322 L** |
| 4 | plastic liner, fully wrapped in composite | tested: 29, 36, **244, 531 and 1,544 L**; trailer vessels up to 8,500 L are predicted |

## Types 3 and 4, 244 to 322 L

Truck and bus tanks filled in 3 to 10 minutes. Nothing was tuned: the walls and the other inputs were fixed first, apart from the 244 L wall, which was changed afterwards to a better source (below).

| Tank | Fills | Model minus measured, end of fill (C) | Average over the fill (C) | Large-tank correlation, end (C) |
|---|---|---|---|---|
| **Type 3, 322 L, 350 bar** | 2 | +1.5, -0.8 | +0.4, -1.3 | +6.6, +3.6 |
| **Type 4, 244 L, 700 bar** | 2 | -0.2, +1.1 | +1.1, +3.4 | +4.4, +3.9 |
| Type 3, 320 L, 350 bar, chilled | 9 | mean +1.3 (-7 to +5) | - | mean +7.0 |
| Type 3, 320 L, 350 bar, not chilled | 3 | mean +6.4 (+4 to +9) | - | mean +16.0 |

![Measured and predicted gas temperature for type 3 and type 4 tanks, and the error of every fill](../figures/fig19_tank_types.png)

- **The 322 and 244 L fills are the good evidence.** Inlet temperature, tank pressure and the mean of 16 gas sensors are published over time. That mean is good to about 3 C, so the errors at the end are within
  the measurement. The authors' own models are within about 2 C (244 L) and 3.5 C (322 L).
- **There are only two such fills per tank,** and the ambient temperatures are inferred.
- **The 320 L fills are weaker.** Two sensors at the tank ends do not give a mean, so the temperature here follows from the hydrogen added, the pressure and the volume. The stated 0.1 kg accuracy, with 0 to 2 %
  tank expansion, makes each value uncertain by about 9 C. The inlet history of the chilled fills is described but not given: other readings of it move their mean error to between -2.7
  and +3.7 C. The wall is taken from the 322 L tank. The model adds up to 0.2 kg too little of about 6 kg, consistent with reading warm.
- **The wall matters little.** Other cited wall properties, and either end of the calibration band, keep the 322 L errors between -2.4 and +2.3 C, and the 244 L ones between -1.7 and +3.4 C.
- **The 244 L wall was first derived from the tank's weight, then replaced** by one matching its published heat capacities, for consistency with the 322 L tank. The errors hardly changed (0.0 and +1.1 C before).
  With the maker's outside diameter the modelled tank is 15 % shorter than published. A narrower one with the paper's 0.4 m bore has the right length, and gives -1.7 and +0.2 C.

**Not counted: a 350 L type 4 tank.** The model ends 12 C below the measured value on the one fill with a history. Only four sensors worked, all at the hot top of the tank, and the report says their mean is
above the true one. Its own model is 9 C too low on the same fill and 2 to 14 C too low on all twelve. This fill neither confirms nor refutes the model.

**A rough check on eleven more fills** of the same three tanks, where only the hottest sensor is reported. The model's mean should be below it, and is in ten. The exception is the 322 L tank at -20 C over 38 minutes: 3.9 C
above. Inlet temperature and pressure rise had to be assumed.

## The two largest tanks, type 4

| Fill | Measured (C) | Error, this model (C) | Error with the large-tank correlation (C) |
|---|---|---|---|
| 1544 L, fill 1: 43 min, no chilling | 78.1 | -3.7 | +0.1 |
| 1544 L, fill 2: 35 min, no chilling | 76.3 | -6.1 | -1.9 |
| 1544 L, fill 3: hot day, stopped at 19 min | 78.7 | -4.9 | -0.3 |
| 1544 L, fill 4: hot day, 0 C fuel, stopped at 23 min | 78.6 | -6.2 | -2.8 |
| 1544 L, fill 5: 43 min, 0 C fuel | 75.1 | -3.5 | -0.5 |
| 1544 L, fill 6: 43 min, no chilling | 73.7 | -3.0 | +0.8 |
| 1544 L, fill 7: 43 min, no chilling | 77.3 | -3.1 | +0.7 |
| 1544 L, fill 8: 42 min, no chilling | 76.0 | -3.4 | +0.4 |
| 1544 L, fill 9: 42 min, no chilling, cold start | 67.0 | -6.7 | -2.7 |
| 1544 L, fill 10: **89 min**, no chilling | 49.5 | -2.7 | +0.8 |
| **531 L, fill 1: 103 min, about -12 C fuel** | 55.1 | -2.1 | +0.6 |
| **531 L, fill 2: 28 min, about -26 C fuel** | 53.7 | -2.4 | +0.3 |
| **531 L, fill 3: 27 min, about -26 C fuel** | 49.6 | -1.8 | +0.9 |

![Measured and predicted gas temperature for two large tanks](../figures/fig17_large_tank_validation.png)

"Measured" is the mean of the gas sensors, which sit in the half of the tank away from the injector, so it may differ from the true average, by 0 to 3 C on the 1,544 L tank ([check](size-or-time.md#are-the-sensors-to-blame)). Measured pressure and inlet temperature are used as inputs. Nothing was tuned, and the inputs were fixed before the first run with them. (An earlier trial with
guessed inlet temperatures and a straight pressure rise gave errors of -9 to +1 C and was discarded.) The model's fill level agrees with the published one within
1 percentage point on ferry-tank fills 1 to 5. Fills 6 to 10 and the two fast 531 L fills were added later, with nothing changed.

- **Slow filling is not the cause.** Both tanks were filled two to four times more slowly without the error getting clearly worse. [Full study](size-or-time.md)
- **Why it reads cold.** The calibration comes from 5 to 20 minute fills of small tanks, where the incoming jet stirs the gas. Here it gives a gas-to-wall coefficient of 250-400
  W/m2K, probably too much. A published correlation for large tanks gives 50-80.
- **Others found the same.** The ferry-tank authors report that their own model, tuned on small tanks, was about 7 C too cold on this tank, and NREL's H2FillS about 10 C.
- **One calibration is kept for all tank sizes and both types.** A separate tuning for large tanks was considered. The 244 and 322 L tanks speak against it: the large-tank correlation makes them 4 to 7 C too hot (injector
  size assumed), where the usual calibration is within 2 C. On the largest tanks it does better. The large-tank correlation (Roy Chowdhury et al.) cuts the error to between -3 and +1 C, but it was
  fitted to the ferry tank, so agreement there is partly built in. The 531 L tank is a fairer test, and it separates the two only weakly: with 8 instead of 17 W/m2K outside, the errors become
  -0.7 (this model) and +1.7 C (that correlation). The conclusions below are the same with either, so the simpler choice was made. Results with both are shown.
- **The wall is uncertain.** Its layers are not published. Other cited wall properties, an 8 mm liner or a different outside coefficient move the errors of this model to between -9.8 and
  +0.2 C, so it reads cold in nearly every case. With the large-tank correlation the range is -5.5 to +3.2 C.
- **It is not proof for trailers.** The largest tank tested is 1544 L, the longest fill is 103 minutes, and none of the tanks is steel.

## Trailer vessels

Each fill runs at a **constant flow**, as is usual for trailers, and ends when the vessel is full at its **own** rated pressure, or at its **own** temperature limit. (Vehicle fills instead have a steady
pressure rise, 70 MPa and 85 C.) Start at 2 MPa.

**Shortest complete fill (hours), hydrogen supplied at ambient temperature:**

| Vessel | Limit | Hydrogen | 0-10 C | 20 C | 30 C | 40 C |
|---|---|---|---|---|---|---|
| Type 1 (steel), 2577 L, 166 bar | 65 C | 28 kg | 0.25* | 0.25* | 0.25* | 0.9 |
| Type 1 (steel), 2210 L, 250 bar | 65 C | 36 kg | 0.25* | 0.25* | 0.25* | 1.8 |
| Type 4 (plastic), 1745 L, 250 bar | 82 C | 29 kg | 0.25* | 0.3 | 0.9 | 2.0 |
| Type 4 (plastic), 8500 L, 250 bar | 82 C | 140 kg | 0.3 | 0.7 | 1.7 | 3.8 |

\* The fastest fill searched. Heat is not the limit there.

**The fast fills are extrapolated.** The 531 and 1,544 L test tanks were filled at 2-8 and 5-13 g/s. The 40 C fills here average 4-10 g/s, inside that range. The 20 C ones average 28-59 g/s and the 0.25 h
ones up to 155 g/s, well outside it. With no injector and the large-tank correlation, the most cautious case, the shortest fills at 20 C are 0.4, 0.6, 0.7 and 1.3 hours in the order of the table.

![Shortest complete fill against ambient temperature, with and without chilling](../figures/fig18_trailer_fills.png)

- **Ambient temperature decides.** Between 30 and 40 C the shortest fill gets at least two to seven times longer. A steel tube's 65 C limit is only 25 C above a 40 C day.
- **Steel copes better than plastic for the same rise.** Its wall soaks up heat quickly. Its lower limit cancels much of that on hot days.
- **The geometry result carries over.** The 8500 L vessel has 36 % less wall per litre than the 1745 L one, and needs about 1.9 times as long.
- **A cooler that leaves the gas 10 C above ambient costs time:** 1.4-4.8 hours at 40 C instead of 0.9-3.8.
- **At the usual pace the gas stays well below the limits in mild weather.** Filling in 4 hours gives 33-58 C at 20 C ambient, and 54-81 C at 40 C.

**How sure is this?** Shortest fill at 40 C ambient, in hours:

| | Steel 2577 L | Steel 2210 L | Plastic 1745 L | Plastic 8500 L |
|---|---|---|---|---|
| **Main case** | 0.9 | 1.8 | 2.0 | 3.8 |
| 7 C margin, the model's largest error above (with the nominal wall) | 2.5 | 4.1 | 3.1 | 5.8 |
| Large-tank correlation instead of this calibration | 1.6 | 2.8 | 2.6 | 4.5 |
| The same, with no injector: only buoyancy moves the gas | 2.5 | 3.7 | 3.0 | 5.3 |
| Packed trailer: half the heat loss outside (4 instead of 8 W/m2K, assumed) | 1.7 | 3.4 | 3.2 | 5.1 |
| **Packed trailer and 7 C margin** | **4.9** | **8.0** | **5.0** | **8.4** |
| Plastic-lined vessels held to 65 C, like the steel ones | - | - | 5.4 | 10.3 |

**The main case is optimistic:** the model reads cold on large tanks, and real trailer vessels are packed together. The row with both is the one to plan with on a hot day: 4.9 to 8.4 hours, or chill the
hydrogen. The allowed temperature matters as much: at a 65 C limit, neither plastic-lined vessel could be filled in 4 hours on such a day without chilling, even in open air.

## Limitations

- **No measured fill of a type 3 tank above 322 L was found,** so a type 3 trailer vessel is not verified. On type 4 the model turns cold on larger tanks, and it may on type 3.
- **No measured fill of a steel tube was found.** Those results are predictions with nothing behind them but the model.
- **Hot spots are not covered.** One gas temperature is assumed. These vessels are 8 to 22 times longer than wide, and gas at the far end can be hotter. The 5 m/s mixing rule has been
  tested only up to 531 L. If it held here, a 4-hour fill would need an injector of about 5 to 11 mm or smaller. An industry safety paper also warns of local hot gas when trailers are filled
  quickly (Hydrogen Safety Panel, *Compressed Hydrogen Transport Trailers*, April 2026). Without an injector, the ferry-tank authors' flow simulation showed gas about 40 C hotter at
  the top than at the bottom.
- **One vessel is modelled, not a trailer.** Packing is only represented by a lower, assumed heat loss, and the piping, valves and compressor capacity are left out. Compressor capacity is often what sets
  the fill time.
- **Temperature limits.** 82 C is the maker's allowable gas temperature for the 8500 L vessel and for the ferry tank; it is assumed for the 1745 L one, from the same maker. The 85 C used in the app for the 322 L type 3 tank is the usual vehicle-tank limit, also assumed. The US permit for these vessels sets
  a lower limit, 70 C, when they carry natural gas. Always use the limit in the vessel's own approval.
- **Glass-fibre vessels are left out** for lack of thermal data.
- **Only filling is modelled,** not driving or unloading, where vessels cool down instead.

Results: `results/tank_type_validation.csv`, `tank_type_320L_fills.csv`, `tank_type_sensitivity.csv`, `tank_type_hottest_sensor.csv`, `large_tank_validation.csv`, `large_tank_validation_sensitivity.csv`, `trailer_shortest_fill.csv`, `trailer_peak_temperature.csv`, `trailer_sensitivity.csv`.
