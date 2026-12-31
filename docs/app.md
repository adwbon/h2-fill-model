# The web app

[Back to the README](../README.md)

A page for simulating one fill without writing code: choose the type of fill, describe it, press **Run simulation**, download the results.

![The app, showing a 3-minute fill of one 125 L vehicle tank](app-screenshot.jpg)

**Use it online: https://h2-fill-simulation.streamlit.app/**

## Run it on your own computer

From the repository root, with the environment from the README active:

```bash
pip install -r requirements.txt
streamlit run app/streamlit_app.py --server.address localhost
```

It opens in your browser. `--server.address localhost` means only your own computer can open it; without that, others on the same network could too.
Usage statistics are turned off (`.streamlit/config.toml`). Press Ctrl+C in the terminal to stop it.

## How it is hosted

[Streamlit Community Cloud](https://share.streamlit.io) hosts the online version for free from the GitHub repository. To host your own copy, choose *Create app*, then:

| Setting | Value |
|---|---|
| Repository, branch | `adwbon/h2-fill-model` (or your fork), `main` |
| Main file path | `app/streamlit_app.py` |
| Python version (advanced settings) | 3.12 (3.14 fails, because the pinned `numpy` has no package for it) |

It installs the packages in `app/requirements.txt`, and updates itself whenever `main` changes on GitHub. It does so without restarting, so the page reloads the model when its files have changed. If it ever
shows an error after an update, choose *Manage app*, then *Reboot*. The hosted app stores nothing that visitors enter,
but Streamlit does collect usage statistics there.

## Two types of fill

The **Type of fill** menu at the top switches between two cases. Both use the same model and the same calibration.

| | Vehicle tank | Large tank or trailer |
|---|---|---|
| How it is filled | pressure rises steadily; you set the fill time | constant flow; you set kg/h for all vessels |
| Rated pressure | 70 MPa | the vessel's own |
| Gas limit | 85 °C | the vessel's own |
| Tanks | volume, number, length / diameter, injector; wall from five published sets or your own values | six real vessels, or your own size with a type 1 (steel), type 3 (aluminium liner) or type 4 (plastic liner) wall; number, injector, packed or in open air (packed is on for trailer vessels) |
| Main answer besides peak temperature | the warmest fuel allowed | the fastest flow allowed |
| How the model errs in tests | usually 3-8 °C too hot | 2-7 °C too cold on the two largest (531 and 1,544 L); within 2 °C at 244 and 322 L |

Both also take the fuel or supply temperature, starting pressure, ambient temperature and, if different, the tank's starting temperature. You can stop when full or at a pressure you set.

![The app, showing four 8,500 L trailer vessels filled at 150 kg/h](app-screenshot-large.jpg)

## When the fill ends

With **Stop when full** on, the fill goes on until the first of these (figures for vehicle tanks):

- the tank is 100 % full, meaning the gas density at 70 MPa and 15 °C;
- the gas reaches 85 °C;
- the pressure reaches 87.5 MPa (1.25 × 70 MPa).

Large tanks use their own rated pressure, gas limit and 1.25 times the rated pressure instead. The third is a backstop. A full tank at 85 °C is at 87.3 MPa, so one of the other two always comes first. The fill time is the time to reach 70 MPa, so a
fill that goes on to a higher pressure takes a little longer. The [published studies](model.md#when-a-fill-ends) end their fills the same way.

With it off, the fill ends at the final pressure you enter, even if the gas is over its limit.

The page opens on the main case of the [geometry study](geometry-study.md): one 125 L tank, 3 minutes to 70 MPa, -40 °C fuel, 20 °C ambient. The large-tank case opens on a
trailer of four packed 8,500 L vessels at 150 kg/h, which takes just under 4 hours.

## What you get

- **Why the fill ended**, and how full the tank was.
- **Peak gas temperature**, against the 85 °C limit. The range beside it covers the calibration uncertainty only, not the wall properties or the
  errors found in validation.
- **Warmest fuel** (vehicle tanks) or **fastest flow** (large tanks) that lets the fill finish without passing the gas limit, with everything else unchanged. For large tanks,
  treat the flow as an upper bound, because the model reads cold on them. It matches the [trailer study](large-tanks.md). Fills
  shorter than 15 minutes are not searched, or 3 minutes for vessels up to 322 L.
- **State of charge and hydrogen added**, for all tanks together.
- **A mixing check** from the [5 m/s inlet-speed rule](hot-spots.md). The injector diameter affects only this check.
- **A warning that the real gas is probably hotter than shown,** for every tank above 322 L. [Why](size-or-time.md)
- **A notice when an input goes beyond the published tests.** For large tanks: 244-1,544 L, 0.3-1.7 hours for type 4; 39-322 L, 2.5-20 minutes for type 3; nothing for type 1 (steel). For vehicle tanks: 29-322 L, 3-20 minute fills, fuel from -40 to 44 °C, starting
  temperatures from -13.5 to 50 °C, final pressures of about 40-84 MPa. Each range is checked on its own: no test combined a large plastic-lined tank, 70 MPa and
  -40 °C fuel, for example, and the 322 L type 3 tank itself was only filled in 2.5 to 5 minutes; the longer type 3 fills are of 130 and 205 L tanks.

The convection multiplier `h_scale` is not an input, because it comes from the [calibration](validation-woodfield.md) and is not a property of a tank. It is the same for both types of fill. On large
tanks the app warns when the gas comes within 7 °C of the limit, the largest error found there.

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

This works for both types of fill.

## Not included

Station energy, metal end fittings, separate dome walls, measured pressure histories and the alternative large-tank correlation are in the Python model but not in the app.

The calculations are in `src/h2fill/interface.py` and the page is in `app/streamlit_app.py`. The tests check that the app gives the same numbers as the
saved geometry and hot-spot studies.
