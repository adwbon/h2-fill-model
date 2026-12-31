# The web app

[Back to the README](../README.md)

A page for simulating one fill without writing code: describe the tanks and the fill, press **Run simulation**, download the results.

![The app, showing a 3-minute fill of one 125 L tank](app-screenshot.jpg)

## Start it

From the repository root, with the environment from the README active:

```bash
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

It opens in your browser. It runs on your computer only: other computers cannot reach it, and usage statistics are turned off
(`.streamlit/config.toml`). Press Ctrl+C in the terminal to stop it.

## What you can enter

| Group | Inputs |
|---|---|
| Tanks | total volume, number of tanks, length / diameter, injector diameter |
| Tank wall | one of five published sets of wall properties or your own values, liner and composite thickness |
| Fill | fuel temperature, fill time, starting and final pressure, stop when full |
| Surroundings | ambient temperature, and the tank's starting temperature if it differs |

The page opens on the main case of the [geometry study](geometry-study.md): one 125 L tank, 3 minutes, -40 °C fuel, 20 °C ambient.

## What you get

- **Peak gas temperature**, against the 85 °C limit. The range beside it covers the calibration uncertainty only, not the wall properties or the
  errors found in validation.
- **Warmest fuel** that keeps the gas at 85 °C, with everything else unchanged.
- **State of charge and hydrogen added**, for all tanks together.
- **A mixing check** from the [5 m/s inlet-speed rule](hot-spots.md). The injector diameter affects only this check.
- **A notice when an input goes beyond the published tests**: 29-205 L tanks, 3-20 minute fills, fuel from -40 to 44 °C, starting
  temperatures from -13.5 to 50 °C, final pressures of about 40-84 MPa. Each range is checked on its own: no test combined a large plastic-lined tank, 70 MPa and
  -40 °C fuel, for example.

The convection multiplier `h_scale` is not an input, because it comes from the [calibration](validation-woodfield.md) and is not a property of a tank.

## Downloads

| File | Contents |
|---|---|
| CSV | temperatures, pressure, flow, mass and state of charge over time, with units in the column names |
| JSON | every input and result, the calibration and wall source used, the code version, and the caveats |
| PNG | the charts |

The JSON file is enough to repeat a run in Python:

```python
import json, sys; sys.path.insert(0, "src")
from h2fill.interface import Inputs, run

saved = json.load(open("h2fill_1x125L_180s_fuel-40C.json"))
print(run(Inputs(**saved["inputs"])).results["peak_gas_C"])
```

## Not included

Station energy, metal end fittings, separate dome walls and measured pressure histories are in the Python model but not in the app.

The calculations are in `src/h2fill/interface.py` and the page is in `app/streamlit_app.py`. The tests check that the app gives the same numbers as the
saved geometry and hot-spot studies.
