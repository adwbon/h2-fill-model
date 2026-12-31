# How hot does a hydrogen tank get when you fill it?

An open Python model of hydrogen tank fills, from vehicle tanks at 70 MPa to the vessels on hydrogen trailers. It is built from public sources only
and checked against published experiments on eleven tanks, from 29 to 1,544 L, of both composite types: type 3 (metal liner) and type 4 (plastic liner).

**[Try it in your browser](https://h2-fill-simulation.streamlit.app/)**: choose a vehicle tank or a large tank or trailer, describe the fill, run it, and
download the results. Nothing to install. If nobody has used it for a while, it may take a little time to wake up.

Filling a hydrogen tank compresses the gas and heats it, and every tank has a temperature limit: 85 °C for vehicles, often 65 or 82 °C for trailer
vessels. Vehicle stations chill the fuel to stay below it. Trailers are filled slowly instead. This project asks three questions:

1. **Vehicles:** for the same amount of storage, does the **number and shape of the tanks** change how hot the gas gets?
2. **Vehicles:** how **cold must the fuel be**, for a given ambient temperature, starting pressure and fill time?
3. **Trailers:** how **fast can a large vessel be filled** without chilling the hydrogen?

## Main results

Every fill below ends when the tank is completely full, unless the gas reaches its limit first. [Details](docs/model.md#when-a-fill-ends)

### Vehicle tanks

70 MPa, with the pressure rising steadily. Fill times are times to 70 MPa.

**More, smaller tanks run cooler.** For 125 L of storage, a 3-minute fill and -40 °C fuel, going from one tank to eight lowers the
peak gas temperature from 63.5 to 54.6 °C. Seen the other way, the fuel can be 18.8 °C warmer and still meet the limit (+1.1 instead of -17.7 °C). What matters is
the wall area per litre; tank count and tank shape fall on the same line.

![Peak gas temperature falls, and the allowed fuel temperature rises, as surface area per volume increases](figures/fig2_surface_to_volume_effect.png)

**There is a catch.** Tanks filled together share the flow, so gas enters each one more slowly and mixes less. By a published mixing rule,
eight tanks need injectors of 3.1 mm or less in a 3-minute fill, against 8.6 mm for one tank. Wider ones risk hot spots at the top
of the tank, which this model does not calculate. [Details](docs/hot-spots.md)

**Pre-cooling is needed at 98 of 200 operating points** for a single 125 L tank. The hardest case, a 2-minute fill at 50 °C ambient, needs fuel at
-29.5 °C. At -20 °C ambient and below, fuel at ambient temperature is cold enough, although some of those fills need an air cooler,
because hydrogen warms up as it leaves high-pressure storage. Uncertain inputs move these fuel temperatures by a few degrees, and the tank
wall matters more than the gas-side heat transfer. [Map and Monte Carlo](docs/precooling.md)

**At the station, more tanks save little electricity.** Going from one tank to eight removes 30 % less heat per fill, but saves only
0.07-0.09 kWh of electricity per kg of hydrogen: 2-3 % of the energy per fill if the hydrogen is compressed from 2 MPa, 4-6 % from 20 MPa. A
station that always chills to -40 °C saves nothing. [Station energy](docs/station.md)

**These results replace earlier ones that ended each fill at 70 MPa,** with the tanks often only 86-92 % full. Filling completely needs colder fuel: -17.7 °C
instead of -13.2 °C for one tank, and 4-13 °C colder across the pre-cooling map. The benefit of more tanks is about the same.

### Large tanks and trailers

Constant flow, at each vessel's own rated pressure (166 or 250 bar) and temperature limit (65 °C for steel, 82 °C for plastic-lined).

**Heat matters mainly on hot days.** At 20 °C ambient, four real trailer vessels (1,745 to 8,500 L) can be filled in roughly 0.3 to
1.3 hours without chilling, against about 4 hours in practice. At 40 °C the shortest fill is 0.9 to 3.8 hours in open air, but 4.9 to
8.4 hours for vessels packed on a trailer with a margin for the model's error, so 4 hours may be too fast. Chilling the hydrogen to 0 °C solves that.

![Shortest complete fill of four trailer vessels against ambient temperature, with and without chilling](figures/fig18_trailer_fills.png)

**These are predictions beyond the tests.** The largest tank with measured fills holds 1,544 L, the fast fills are extrapolated, and no measured fill of a steel (type 1)
trailer tube was found. [Large tanks and trailers](docs/large-tanks.md)

*These are model results, not a fuelling recommendation or a filling procedure. Real standards must also cover hot-soaked vehicles, station
warm-up and worst-case tanks.*

## How far can you trust it?

One parameter was calibrated, on one fill. Everything else is a prediction, with nothing adjusted to improve the fit.
**The model is usually a few degrees too hot on tanks up to 205 L, about right at 244 to 322 L, and a few degrees too cold on the two largest.** Too cold is the unsafe direction.
Slow filling is not the cause: filling the same tank two to four times more slowly left the error unchanged, within about 2 °C. [How this was tested](docs/size-or-time.md)
Error in peak or final gas temperature:

| Tank | Type | Fills | Error (°C) | Comment |
|---|---|---|---|---|
| [205 L](docs/validation-woodfield.md) | 3 | 3 | +4 to +8 | includes the calibration fill (+4) |
| [39 L](docs/validation-woodfield.md) | 3 | 1 | +8 | |
| [130 L, thick wall](docs/validation-woodfield.md) | 3 | 2 | +25 to +27 | inlet temperature inferred, weak evidence |
| [29 L](docs/validation-jrc-29l.md) | 4 | 10 | +3 to +6 | best-documented fills; +6 to +12 on older data |
| [36 L](docs/validation-hytransfer-36l.md) | 4 | 4 | -3 to +2 | with measured wall data, and end fittings sized from a published heat share; +1 to +6 before |
| [40 L](docs/validation-hytransfer-40l.md) | 3 | 2 | +5 to +6 | the measurements leave about 30 % of the heat unexplained |
| [322 L](docs/large-tanks.md) | 3 | 2 | -1 to +1.5 | 2.5-5 minutes |
| [320 L](docs/large-tanks.md) | 3 | 12 | +1 chilled, +6 not (means) | temperature worked out from the hydrogen added, uncertain by about 9 °C per fill |
| [244 L](docs/large-tanks.md) | 4 | 2 | 0 to +1 | 5-10 minutes |
| [531 L](docs/large-tanks.md) | 4 | 3 | **-2** | 28 and 103 minutes |
| [1,544 L](docs/large-tanks.md) | 4 | 10 | **-7 to -3** | 19 to 89 minutes; -3 to +1 with a heat-transfer correlation others fitted to this tank |

- **On the 36 L tank the error is largely explained** by better wall data and by the metal end fittings (bosses), which the basic model
  leaves out. On the 29 L and 40 L tanks it is not. [What was tested and ruled out](docs/over-prediction-causes.md)
- **Trust comparisons more than absolute temperatures.** The effect of tank count was there before calibration too, at nearly the same
  size (8.3 against 8.8 °C).

### Known limitations

- **Inlet temperatures were inferred** for all calibration-source fills except the 205 L, 5-minute one, because they are not published.
- **Extra wall mass in the domes is left out,** which the authors of the calibration data blame for the over-prediction. Their own model
  shares it.
- **The calibrated multiplier (`h_scale`) partly absorbs that error.** It is also only known to within a factor of about two either way.
- **It was calibrated on aluminium-lined tanks** and is applied to plastic-lined ones. There it changes the result by only about 1 °C.
- **Some results go beyond the tests.** The smallest tank tested was 29 L, but with eight tanks each holds 15.6 L. On the pre-cooling map, 180 of the
  200 points go beyond the tests in some way: 88 are 2-minute fills or start at -20 °C or below (tested: about 3 minutes, and -13.5 °C), and 119
  end above 84 MPa, the highest pressure tested. Those 119 include every fill that needs pre-cooling; they end at 87.3 MPa.
- **One calibration is used for all tank sizes,** although it reads cold on the largest. It has been checked up to 1,544 L and 103 minutes on type 4 tanks, up to 322 L on type 3 (5 minutes at 322 L, 20 minutes at 205 L and below), and never on a steel tube (type 1).
- **One 350 L tank is not counted.** The model reads 12 °C low there, but its sensors all sat in the hottest part of the tank. [Details](docs/large-tanks.md)
- **The gas has one temperature.** Hot spots are checked with a mixing rule, not calculated. That rule has been tested only up to 531 L.
- **One vessel is modelled, not a whole trailer.** Packing is an assumed lower heat loss; piping, valves and compressor limits are left out.
- **The vehicle results use one generic plastic-lined (type 4) tank** without bosses, a straight pressure ramp and constant fuel temperature. The one
  measured wall would need fuel 0.6-3.6 °C colder; bosses would act the other way.

## How it works

The gas is treated as one well-mixed volume with real-gas properties (CoolProp). Its energy balance is solved together with
one-dimensional heat flow through the wall. For vehicle tanks the pressure history is prescribed and the mass flow follows from it. For large tanks
the flow is constant and the pressure follows. One calibration is used for every size.
Gas-to-wall heat transfer uses a standard correlation times the one calibrated multiplier. [Equations, wall data and sources](docs/model.md)

## Try it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q
python scripts/run_geometry_study.py
```

**The web app** is [online](https://h2-fill-simulation.streamlit.app/), or run it on your own computer. [What it does](docs/app.md)

```bash
streamlit run app/streamlit_app.py --server.address localhost
```

| Vehicle tank | Large tank or trailer |
|---|---|
| [![The web app, filling a vehicle tank](docs/app-screenshot.jpg)](https://h2-fill-simulation.streamlit.app/) | [![The web app, filling trailer vessels](docs/app-screenshot-large.jpg)](https://h2-fill-simulation.streamlit.app/) |

A single fill of a vehicle tank in Python:

```python
import sys; sys.path.insert(0, "src")
from h2fill import TankSpec, complete_fill, get_props, simulate

tank = TankSpec(volume_m3=0.125)
fill = complete_fill(T_amb=293.15, T_fuel=233.15, P0=2e6, time_to_nwp_s=180)  # 3 min to 70 MPa, then on until full
result = simulate(tank, fill, props=get_props(), h_scale=5.2)
print(f"peak {result.T_gas_max - 273.15:.1f} C, {100 * result.soc:.0f} % full")
```

And of a trailer vessel:

```python
from h2fill import complete_fill_at_flow, large

vessel = large.TRAILER[3]  # type 4, 8,500 L, 250 bar
fill = complete_fill_at_flow(T_amb=293.15, T_fuel=293.15, P0=2e6, mdot=0.0104, p_nwp=vessel.p_nwp, T_limit=vessel.T_limit_C + 273.15)  # kg/s
result = simulate(vessel.tank(), fill, props=get_props(), h_scale=5.2)
print(f"peak {result.T_gas_max - 273.15:.1f} C after {result.t_fill_end / 3600:.1f} h")
```

The saved results are in `results/`, so nothing needs rerunning to read them. [All scripts, in order](docs/running.md)

## Where things are

| Folder | Contents |
|---|---|
| [docs/](docs/) | One page per study: method, results, caveats |
| `app/` | The web app |
| `src/h2fill/` | The model, tank and trailer vessel data, and the solvers for fuel temperature and fill speed |
| `scripts/` | One script per study, each writing to `results/` and `figures/` |
| `data/` | Digitized and transcribed measurements, each folder with its sources |
| `tests/` | Automated tests |

**All pages:** [model](docs/model.md) · Vehicles: [geometry study](docs/geometry-study.md) · [pre-cooling](docs/precooling.md) ·
[hot spots](docs/hot-spots.md) · [station](docs/station.md) · Large vessels: [large tanks and trailers](docs/large-tanks.md) · [size or fill time](docs/size-or-time.md) · Checks: [calibration](docs/validation-woodfield.md) · [29 L tank](docs/validation-jrc-29l.md) ·
[36 L tank](docs/validation-hytransfer-36l.md) · [40 L tank](docs/validation-hytransfer-40l.md) ·
[causes of the error](docs/over-prediction-causes.md) · Using it: [web app](docs/app.md) · [running it](docs/running.md)

## Next

Explain why the 40 L tank's measurements do not close an energy balance, and the 29 L tank's remaining error. Most useful would be an
in-tank pressure or mass-flow record, averaged temperatures for the two 40 L fills, or that tank's wall drawing.

For trailers, measured fills are what is missing: any steel tube, any type 3 tank above 322 L, or any vessel above
1,544 L, which would show whether the model gets colder still.

## Sources

The measurements come from Woodfield et al. 2008, Acosta et al. 2014, de Miguel et al. 2016, Melideo et al. 2015, Molkov et al. 2019, Xie et al. 2023
and 2024, Bourgeois et al. 2017, Carrere et al. 2021, Ammouri et al. 2023 and the PRHYDE project, Gonin et al. 2023, the US Marine Hydrogen Demonstration report, Klopčič et al. 2024, NREL, and Roy Chowdhury et al. 2026. Full citations are in the [study pages](docs/) and in the README of each `data/` folder. No paper is
redistributed here; please cite the original authors when using the digitized data.

## Licence

The code, documentation and figures are under the [MIT licence](LICENSE), © 2026 Adwoa Bonsu. The licence does not cover the published measurements in
`data/`, which belong to their original authors; please cite them as described in each folder.
