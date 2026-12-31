# The station side: cooling and compression energy

[Back to the README](../README.md)

Script: `scripts/station_study.py`; module `h2fill.station`. All choices below were fixed before the first run, except when a fill ends: see [What changed](#what-changed).

**Question.** More, smaller tanks can accept much warmer fuel ([geometry study](geometry-study.md)). How much energy does that save at the
station?

**Answer: little electricity, but 30 % less heat to remove.** Going from 1 to 8 tanks saves 0.07-0.09 kWh of chiller electricity per
kg of hydrogen. That is 2-3 % of the energy per fill if the hydrogen is compressed from 2 MPa (3.2 kWh/kg), and 4-6 % from
20 MPa (1.4 kWh/kg). The heat removed falls by 30 %, from 1.2 to 0.8 kWh per fill, and its peak rate by 24 %. The saving only exists if the
station can supply warmer fuel to a vehicle that allows it. These shares leave out standby use.

![Chiller electricity, peak cooling rate, and comparison with compression, for 1 to 8 tanks](../figures/fig16_station.png)

## Model

1. Hydrogen is compressed into a store at 88 MPa and ambient temperature (the 700 bar refuelling pressure in DOE Program Record 9013).
2. A valve throttles it to the tank pressure. Hydrogen warms when throttled from high pressure: from 88 MPa and 20 C it leaves at
   60 C when the tank is at 2 MPa and at 29 C when it is at 70 MPa.
3. A chiller cools it to the fuel temperature. The heat removed is the flow times the enthalpy difference between store and fuel,
   added up over each simulated fill.

**Chiller electricity** is given as a range, because the published efficiency is only for -40 C stations:

- *Published COP:* 1.6 exp(-0.018 T), T = ambient in C, used at every fuel temperature. It comes from Elgowainy et al. 2017 (*Int. J.
  Hydrogen Energy* 42, 29067, doi:10.1016/j.ijhydene.2017.09.087). I have not seen the full paper and took the formula from a review
  (Genovese et al. 2023, *Energies* 16, 2890, doi:10.3390/en16062890). It gives 1.1 at 20 C.
- *Scaled COP:* the same chiller keeps its share of the ideal (Carnot) efficiency at warmer fuel temperatures, with the refrigerant
  5 K below the fuel and 10 K above ambient (both assumed).

**Compression** is staged, with cooling to 25 C between stages, a pressure ratio of at most 2.2 per stage (assumed), and 56 % isentropic and
92 % motor efficiency (DOE Program Record 9013).

## Checks against published figures

| Quantity | Published | This model |
|---|---|---|
| Least work to compress from 2 to 35 / 70 / 88 MPa (kWh/kg) | 1.05 / 1.36 / 1.47 | 1.05 / 1.36 / 1.48 |
| Station compressor, 2 to 88 MPa (kWh/kg) | 3.0 | 3.2 |
| Compressor, 2 to 18 MPa, 65 % efficient (kWh/kg) | 1.6 | 1.5 |
| Compressor, 18 to 87.5 MPa, 65 % efficient (kWh/kg) | 1.3 | 1.3 |
| Heat to cool from 35 to -40 C, without throttling (kWh/kg) | about 0.3 | 0.31 |
| Chiller electricity for a -40 C fill (kWh/kg) | about 0.3 (field data) | 0.31 (at 20 C) |

Sources: DOE Program Record 9013; DOE/Argonne tank assessment 2010; Elgowainy, DOE Annual Progress Report 2015; Elgowainy et al. 2017. Older DOE
figures for pre-cooling are lower (0.14 and 0.2 kWh/kg). NREL averages for compression at US stations range from 1.4 to
3.7 kWh/kg over the years, with supply pressures that are not stated, so they are not a check.

## Tank count

125 L in total, 20 C ambient, 2 to 70 MPa in 3 minutes and on until full, as in the geometry study. Every fill dispenses 4.8 kg.

| | 1 tank | 2 | 4 | 8 tanks |
|---|---|---|---|---|
| **Station always at -40 C:** chiller electricity (kWh/kg) | 0.31 | 0.31 | 0.31 | 0.31 |
| Peak heat removal (kW) | 49 | 49 | 49 | 50 |
| **Warmest fuel each allows** (C) | -18 | -13 | -7 | +1 |
| Heat removed (kWh/kg) | 0.25 | 0.23 | 0.21 | 0.18 |
| Chiller electricity (kWh/kg) | 0.15-0.23 | 0.12-0.21 | 0.09-0.19 | 0.06-0.16 |
| Peak heat removal (kW) | 36 | 33 | 31 | 27 |

- **With a station fixed at -40 C, tank count makes no difference to the energy.** Every kilogram is cooled just as far.
- **Not cooling further than needed matters more than tank count.** For one tank, supplying fuel at -18 C instead of -40 C saves
  0.09-0.17 kWh/kg, more than going from 1 to 8 tanks does. The tank ends equally full either way, but at -18 C the gas ends right at the 85 C
  limit, with nothing in reserve.
- **Throttling is a large part of the load.** With an air cooler that first brings the gas back to ambient, peak cooling at the warmest
  allowed fuel falls to 17 kW for 1 tank and 9 kW for 8. The electricity saving from 1 to 8 tanks is then 0.06-0.07 kWh/kg. A store
  that always sits just above the tank pressure (an ideal cascade, 5 MPa above) does almost the same. A 95 MPa store adds about 0.015 kWh/kg of heat.
- **Eight tanks need small injectors** to stay mixed (3.1 mm or less here; see [hot-spots.md](hot-spots.md)).

## Pre-cooling map

At the 98 map points that need pre-cooling, the chiller removes 0.09-0.43 kWh/kg (0.26 on average). The hardest case, 2 minutes at 50 C
ambient from 2 MPa, needs 84 kW at its peak and 0.56-0.66 kWh/kg of electricity.

**"No pre-cooling needed" does not always mean no cooler.** The [pre-cooling map](precooling.md) assumes fuel at ambient temperature at those
102 points, but throttled gas arrives warmer. With no cooler of any kind, 78 of them still fill completely and 24 do not: they reach 85 C with the
tank 34-99 % full, and would get as hot as 102 C if the fill went on. The 24 include eleven at -10 and -20 C ambient. An air cooler that brings the gas back to ambient would be enough at all of them.

## Standby

A station keeps its heat exchanger cold between fills. Measured use was 54 kWh per day at 25 C ambient for a heat exchanger at -40 C
(Elgowainy 2015); a later report gives about 10 kWh per day at 10-18 C. Spread over the hydrogen sold, 54 kWh per day is:

| Hydrogen sold per day (kg) | 20 | 50 | 100 | 200 | 1000 |
|---|---|---|---|---|---|
| Standby energy (kWh/kg) | 2.7 | 1.1 | 0.54 | 0.27 | 0.05 |

Below about 170 kg per day, standby uses more than cooling the hydrogen itself does at -40 C (0.31 kWh/kg). 54 kWh is near the top of
what has been reported: a 2016 DOE review gives 20-60 kWh per day. Warmer fuel should lower standby use too, but I found no
data on that.

## What changed

Fills used to end at 70 MPa, or earlier if the tank was full. They now go on until it is full ([when a fill ends](model.md#when-a-fill-ends)). The saving from more
tanks was 0.07-0.08 kWh/kg, about 2 % (from 2 MPa) or 5 % (from 20 MPa). It is now 0.07-0.09 kWh/kg, or 2-3 % and 4-6 %, so the conclusion stands. All fills now
end equally full, which makes the comparison between fuel temperatures fairer than before.

## Limitations

- **The 88 MPa store is only just high enough.** The hottest fills end at 87.3 MPa, which leaves 0.7 MPa for losses in valves and hoses. A real station would need a higher
  store pressure to fill completely. The 95 MPa store above shows how little that changes the cooling.
- One store pressure, no pressure drop in hoses and valves, no heat gain, no warm-up of equipment, and a chiller that follows the load exactly.
  Real units use a large cold mass to flatten the peak: the optimum in Elgowainy et al. is a 13 kW refrigerator with 1400 kg of metal. So
  the peak rates here are heat-removal rates, not refrigerator ratings, and how much smaller the equipment could be depends on that mass.
- The COP formula is used from 0 to 50 C ambient. I could not confirm the range it was fitted to.
- The fuel temperatures come from the fill model, which tends to predict gas that is too hot on tanks of this size and leaves out bosses. Real tanks may allow
  warmer fuel than used here.
- Costs are not considered.

Results: `results/station_checks.csv`, `station_tank_count.csv`, `station_saving.csv`, `station_map.csv`,
`station_no_cooler.csv`, `station_standby.csv`.
