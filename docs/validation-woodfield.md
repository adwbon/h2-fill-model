# Calibration and validation: Woodfield Type III vessels

[Back to the README](../README.md)

Script: `scripts/validate_woodfield.py`.

Source: Woodfield, Monde & Takano (2008), *J. Therm. Sci. Technol.* 3(2), 241-253, doi:10.1299/jtst.3.241:
three commercial Type III vessels (205 L, 39 L at 35 MPa; 130 L at 70 MPa) filled at Powertech with measured
pressure, gas temperatures at four thermocouples and, for one test, measured inlet temperature. Their figures
are vector graphics, so measured points were extracted directly (`scripts/digitize_woodfield2008.py`, tick-mark
calibrated, <= 0.1 C and <= 1 s calibration residual). The PDF is not redistributed; see `data/woodfield2008/README.md`.

Protocol (`scripts/validate_woodfield.py`):

1. **Replicate the authors' model** (planar wall, constant h = 500 / 250 W/m2K) and compare with their calculated curve.
   For vessel A (5 min fill, inlet taken from their measured Fig. 3, nothing fitted to their curve) the peak matches
   within 0.3 K and the whole curve within 2.3 K RMS. This verifies the implementation.
2. **Calibrate one parameter** (`h_scale`) on that single case. Result: 5.2, giving a mean h during the fill of about
   600 W/m2K, close to the 500 W/m2K the authors assumed. My original uncalibrated correlation gave only about 170 W/m2K.
   The minimum is flat (`figures/fig4_h_scale_profile.png`): RMSE stays within 0.6 K of the best fit for h_scale from
   3.1 to 11.9, so the data pin the value down only to about a factor of two either way.
3. **Predict the other five cases with no retuning.**

![h scale profile](../figures/fig4_h_scale_profile.png)

| Case | S/V (1/m) | Peak error (K) | RMSE (K) | Authors' model peak error (K) |
|---|---|---|---|---|
| A, 5 min (calibration) | 11.4 | +3.9 | 4.6 | +5.5 |
| A, 10 min | 11.4 | +6.4 | 5.0 | +5.2 |
| A, 20 min | 11.4 | +7.9 | 6.9 | +6.0 |
| B, 39 L, 5 min | 17.6 | +7.7 | 8.7 | +8.0 |
| C, 130 L / 70 MPa, 10 min | 10.2 | +24.9 | 19.0 | +21.2 |
| C, 20 min | 10.2 | +26.5 | 19.3 | +21.1 |

Errors are model minus measured mean of the thermocouples (at least 3 reporting). Full numbers in
`results/validation_woodfield.csv`, plot in `figures/fig3_validation_woodfield.png`.

![validation woodfield](../figures/fig3_validation_woodfield.png)

**How to read this**

- The model always over-predicts, and by about the same amount as the authors' own model. They attribute this to the
  extra liner and composite mass in the dome sections, which a constant-thickness wall ignores; it is worst for the
  short, thick-walled 70 MPa vessel C. I have not corrected for it because the vessels' true masses are not published.
  Treat absolute temperatures as conservative (high), especially for thick-walled tanks. This does not hold above 205 L ([large tanks](large-tanks.md)).
- Thermocouples disagree with each other by 5-15 K (TD near the inlet reads lowest, TB far end highest), so a
  single-number "measured" temperature is itself uncertain.
- **Inlet temperature is only measured for case A 5 min.** For the other cases it is not published, so a constant
  effective value was inferred by matching the authors' calculated curve. The inferred values for vessel C (35-44 C)
  are poorly constrained (the authors evidently used a time-varying inlet there), so treat vessel C results as weak
  evidence either way.
- `h_scale` is partly a fudge factor: it also absorbs the missing dome mass. Calibration was on Al-lined Type III
  vessels; applying it to plastic-lined Type IV tanks assumes gas-side convection is independent of liner material.
  The [Type IV check](validation-jrc-29l.md) found that h_scale barely matters there (about +/-1 K over its whole band). The Type IV
  error comes from elsewhere.
- Fill-start time is ambiguous by up to about 50 s in the 20-minute tests (temperature and pressure records disagree).
- Calibration minimises RMSE over the whole A_5min record, so even the calibration case keeps a +3.9 K peak error and a
  +3.1 K mean bias. The calibrated correlation and the authors' constant h give nearly the same curves (within about
  1.3 K at the peak) in every case, so the validation tests the energy balance and wall model more than the convection
  correlation itself.
- **Reproducibility.** Repeated runs of the same case differ by up to about 3 mK: the adaptive BDF solver amplifies
  round-off-level (about 1e-11) differences from the vectorised linear algebra into slightly different step choices.
  That is negligible for any single result, but the flat calibration objective turns it into about +/-0.05 in the
  fitted h_scale (5.21 and 5.25 in two identical runs), and the inlet-temperature fits shift by up to about 0.1 K.
  Reported numbers can therefore move by about 0.1 K between runs. Tightening the solver tolerance would remove this
  at 3-5x the run time; I judged it not worth it at this precision.
