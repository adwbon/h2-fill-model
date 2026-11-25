# H2 tank fill model: how tank geometry sets the fill temperature

An open, from-scratch model of a 70 MPa hydrogen vehicle tank fill, built from public sources only and
written as an independent study. It asks: for a fixed amount of on-board storage, how much do
**surface-area-to-volume ratio, number of tanks, and L/D** change the gas temperature during a fast fill,
and therefore how much pre-cooling is needed?

**Status:** Phase 1 complete (model, validation against published experiments, geometry study).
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
2. **Calibrate one parameter** (`h_scale`) on that single case. Result: 5.25, giving a mean h during the fill of about
   600 W/m2K, close to the 500 W/m2K the authors assumed. My original uncalibrated correlation gave only about 170 W/m2K.
3. **Predict the other five cases with no retuning.**

| Case | S/V (1/m) | Peak error (K) | RMSE (K) | Authors' model peak error (K) |
|---|---|---|---|---|
| A, 5 min (calibration) | 11.4 | +3.9 | 4.6 | +5.5 |
| A, 10 min | 11.4 | +6.4 | 5.0 | +5.2 |
| A, 20 min | 11.4 | +7.9 | 6.9 | +6.0 |
| B, 39 L, 5 min | 17.6 | +7.7 | 8.7 | +8.0 |
| C, 130 L / 70 MPa, 10 min | 10.2 | +25.0 | 19.0 | +21.2 |
| C, 20 min | 10.2 | +26.5 | 19.2 | +21.1 |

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

## Geometry study (`scripts/run_geometry_study.py`)

125 L total storage (about 5 kg H2 at 70 MPa), 3 min fill 2 to 70 MPa, -40 C fuel, 20 C ambient, using the calibrated `h_scale`.
Tanks are generic Type IV (4 mm HDPE liner, composite thickness 0.1 D).

- Splitting storage into more, smaller tanks lowers peak gas temperature (60.6 C with 1 tank to 52.5 C with 8, an 8.1 K
  drop) and raises the warmest fuel temperature that still meets the 85 C limit by 20.1 K (-12.7 C to +7.4 C).
- The trend follows surface-area-to-volume ratio: the single-tank L/D sweep falls on the same line as the multi-tank sweep
  (every L/D point within 0.1 K of a fit to the multi-tank points).
- Composite thickness has no measurable effect over a 3-minute fill (fixed 39 mm wall vs thickness scaled with D: at most
  0.005 K difference in peak temperature; heat penetrates only the liner and the first few mm of composite), so S/V, not
  wall mass, is the lever for these tanks. This does not carry over to metal liners, where Woodfield et al. found wall heat
  capacity matters.
- The trend was also present before calibration (h_scale = 1: 7.5 K drop in peak temperature, 16.9 K gain in allowed fuel
  temperature); calibration moved peak temperatures 2.1-2.6 K cooler.

## Effect of the property backend

Re-running everything with CoolProp instead of the built-in Abel-Noble approximation:

- Calibrated `h_scale` changed from 5.14 to 5.25.
- Validation peak errors changed by -0.5 to +0.2 K. The pattern (always over-predicting, about as much as the authors'
  model, worst for vessel C) did not change.
- Geometry study: peak temperatures 0.7-1.1 K cooler, allowed fuel temperatures 0.5-1.0 K warmer. The 1-to-8-tank effect
  shrank slightly (8.4 to 8.1 K in peak temperature, 20.6 to 20.1 K in fuel temperature). No conclusion changed.

The property approximation is therefore a small error source next to the validation errors above. One testing gap:
the pytest suite runs full fills only with the built-in backend. CoolProp is checked against it in
`scripts/check_coolprop.py` (density within 1 %, peak temperature for one fill within 1.3 K), but no automated
test runs a full fill with CoolProp.

Caveats: one fill duration, one ambient, constant fuel temperature, no hose or valve model, no J2601 warm-up ramp,
equal flow split between parallel tanks, tank wall properties are typical values, not cited.

## Run

    pip install -r requirements.txt
    python scripts/validate_woodfield.py        # calibrates h_scale, writes results + figure
    python scripts/run_geometry_study.py        # uses the calibrated h_scale
    pytest -q

## Next

1. Sweep ambient temperature, initial pressure and fill time; Monte Carlo on uncertain inputs (h_scale included).
2. Test against JRC GasTeF Type IV data (19-40 L, 70 MPa, including pre-cooled fills) for a plastic-liner check.
3. Add the station side (pre-cooler duty, compression energy).
