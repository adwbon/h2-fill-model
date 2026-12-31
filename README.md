# How hot does a hydrogen tank get when you fill it?

An open Python model of 70 MPa hydrogen vehicle tank fills, built from public sources only and checked against published
experiments on six tanks.

**[Try it in your browser](https://h2-fill-simulation.streamlit.app/)**: enter the tanks and the fill, run it, and download the results. Nothing to install. If nobody has
used it for a while, it may take a little time to wake up.

Filling a hydrogen tank in a few minutes compresses the gas and heats it. The limit is 85 °C, so stations chill the fuel first.
This project asks two questions:

1. For the same amount of storage, does the **number and shape of the tanks** change how hot the gas gets?
2. How **cold must the fuel be**, for a given ambient temperature, starting pressure and fill time?

## Main results

Every fill below ends when the tank is completely full, unless the gas reaches 85 °C first. Fill times are times to 70 MPa. [Details](docs/model.md#when-a-fill-ends)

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

*These are model results for a generic tank, not a fuelling recommendation. Real standards must also cover hot-soaked vehicles, station
warm-up and worst-case tanks.*

## How far can you trust it?

One parameter was calibrated, on one fill. Everything else is a prediction, with nothing adjusted to improve the fit.
**The model usually predicts gas that is too hot.** Error in peak or final gas temperature:

| Tank | Fills | Error (°C) | Comment |
|---|---|---|---|
| [205 L, aluminium liner](docs/validation-woodfield.md) | 3 | +4 to +8 | includes the calibration fill (+4) |
| [39 L, aluminium liner](docs/validation-woodfield.md) | 1 | +8 | |
| [130 L, aluminium liner, thick wall](docs/validation-woodfield.md) | 2 | +25 to +27 | inlet temperature inferred, weak evidence |
| [29 L, plastic liner](docs/validation-jrc-29l.md) | 10 | +3 to +6 | best-documented fills; +6 to +12 on older data |
| [36 L, plastic liner](docs/validation-hytransfer-36l.md) | 4 | -3 to +2 | with measured wall data, and end fittings sized from a published heat share; +1 to +6 before |
| [40 L, aluminium liner](docs/validation-hytransfer-40l.md) | 2 | +5 to +6 | the measurements leave about 30 % of the heat unexplained |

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
- **The gas has one temperature.** Hot spots are checked with a mixing rule, not calculated.
- **The main results use one generic plastic-lined tank** without bosses, a straight pressure ramp and constant fuel temperature. The one
  measured wall would need fuel 0.6-3.6 °C colder; bosses would act the other way.

## How it works

The gas is treated as one well-mixed volume with real-gas properties (CoolProp). Its energy balance is solved together with
one-dimensional heat flow through the liner and composite. The pressure history is prescribed, and the mass flow follows from it.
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

[![The web app](docs/app-screenshot.jpg)](https://h2-fill-simulation.streamlit.app/)

A single fill in Python:

```python
import sys; sys.path.insert(0, "src")
from h2fill import TankSpec, complete_fill, get_props, simulate

tank = TankSpec(volume_m3=0.125)
fill = complete_fill(T_amb=293.15, T_fuel=233.15, P0=2e6, time_to_nwp_s=180)  # 3 min to 70 MPa, then on until full
result = simulate(tank, fill, props=get_props(), h_scale=5.2)
print(f"peak {result.T_gas_max - 273.15:.1f} C, {100 * result.soc:.0f} % full")
```

The saved results are in `results/`, so nothing needs rerunning to read them. [All scripts, in order](docs/running.md)

## Where things are

| Folder | Contents |
|---|---|
| [docs/](docs/) | One page per study: method, results, caveats |
| `app/` | The web app |
| `src/h2fill/` | The model, tank data loaders and pre-cooling solver |
| `scripts/` | One script per study, each writing to `results/` and `figures/` |
| `data/` | Digitized and transcribed measurements, each folder with its sources |
| `tests/` | Automated tests |

**All pages:** [model](docs/model.md) · [geometry study](docs/geometry-study.md) · [pre-cooling](docs/precooling.md) ·
[hot spots](docs/hot-spots.md) · [station](docs/station.md) · [calibration](docs/validation-woodfield.md) · [29 L tank](docs/validation-jrc-29l.md) ·
[36 L tank](docs/validation-hytransfer-36l.md) · [40 L tank](docs/validation-hytransfer-40l.md) ·
[causes of the error](docs/over-prediction-causes.md) · [web app](docs/app.md) · [running it](docs/running.md)

## Next

Explain why the 40 L tank's measurements do not close an energy balance, and the 29 L tank's remaining error. Most useful would be an
in-tank pressure or mass-flow record, averaged temperatures for the two 40 L fills, or that tank's wall drawing.

## Sources

The measurements come from Woodfield et al. 2008, Acosta et al. 2014, de Miguel et al. 2016, Melideo et al. 2015, Molkov et al. 2019, Xie et al. 2023
and 2024, and Bourgeois et al. 2017. Full citations are in the [study pages](docs/) and in the README of each `data/` folder. No paper is
redistributed here; please cite the original authors when using the digitized data.

## Licence

The code, documentation and figures are under the [MIT licence](LICENSE), © 2026 Adwoa Bonsu. The licence does not cover the published measurements in
`data/`, which belong to their original authors; please cite them as described in each folder.
