# Blind check: HyTransfer 36 L Type IV tank

[Back to the README](../README.md)

The first section is the original blind check. The second repeats it with data measured on this tank, and changes its conclusion.

## Second Type IV tank: HyTransfer 36 L, blind (`scripts/validate_hytransfer.py`)

**Data.** A 36 L, 70 MPa Hexagon tank from the EU HyTransfer project, filled by two laboratories: the JRC (de Miguel et al.
2016b, *Int. J. Hydrogen Energy* 41, 19447) and Air Liquide (reported by Xie et al. 2024). Unlike the JRC 29 L tank it has
aluminium bosses. The primary wall properties are the set published for this tank (liner 0.414 W/m K, 914 kg/m3,
1799 J/kg K; composite 0.616, 1365, 783). Property set and geometry were fixed before the first run. Sources, and which
histories were read from plots, are in `data/hytransfer_36L/README.md`. **Later data on this tank change the picture; see
"HyTransfer 36 L with measured properties and bosses" below.**

| Fill | Gas uniformity | Measured gas (C) | Error, gas (K) | Measured interface (C) | Error, interface (K) |
|---|---|---|---|---|---|
| JRC, 3 mm injector, 2 g/s, 660 s | within 1.4 K | 62.9 | +4.4 | 51.7 | +4.7 |
| JRC, 3 mm injector, 8 g/s, 186 s | within 1.9 K | 73.8 | +6.1 | 45.8 | +8.8 |
| Air Liquide, 10 mm inlet, 2 g/s, 620 s | stratified, about 51 K | 68.9 | +3.7 | - | - |

"Interface" is a thermocouple between the liner and the composite. Figure: `figures/fig9_validation_hytransfer.png`; all
variants in `results/validation_hytransfer.csv`.

![validation hytransfer](../figures/fig9_validation_hytransfer.png)

- **The same over-prediction appears on a second tank.** With each tank's own published properties the model runs 3-6 K hot
  on both. That makes an error in one laboratory's data, or in one tank's bosses, an unlikely full explanation.
- **It depends on the property set, as before.** The other three sets give -1.2 to +5.7 K on the two JRC fills. None is
  adopted: the primary set was chosen because it was published for this tank.
- **A more conductive liner is not the answer.** Raising liner conductivity by 30 % lowers the gas error by only 1.0-1.4 K and
  makes the interface error worse (+5.9 and +11.7 K).
- **No single change fixes both temperatures.** A 5 mm liner cuts the interface error to +1.6 and +3.0 K but leaves the gas
  at +4.1 and +6.0 K. An illustrative 2.5 kJ/K boss (no source) cuts the gas error to +1.4 and +3.3 K but leaves the
  interface at +2.5 and +7.4 K.
- **The error grows during the Air Liquide fill,** whose inlet history is known: about -4 K at 50 s, +3.7 K at the end. That is
  what a missing heat sink would look like, though stratified gas and sensor averaging could contribute.
- **Caveats.** The JRC inlet temperature is only given as an average, and 5 K on the inlet moves the gas by 3-4 K. The real
  fuel was probably warmer early in the fill, which would raise the prediction. The interface sensor is a single point
  near the top, in a gradient of roughly 5 K per mm, so its 8 g/s value deserves less weight.

## HyTransfer 36 L with measured properties and bosses (`scripts/validate_hytransfer_measured.py`)

**On this tank the over-prediction is now largely explained: by the wall data I was using, and by the missing bosses.** The source
is the HyTransfer project's own paper: Bourgeois et al. 2017, *Int. J. Hydrogen Energy* 42, 13789-13809,
doi:10.1016/j.ijhydene.2017.01.165. It gives, for this tank:

- liner and composite properties measured at 23-100 C by the French metrology laboratory LNE;
- a 270 mm bore, 4.1 mm liner and about 23 mm composite. That adds up to 324 mm outside, against a published 325 mm. **My earlier
  geometry added up to 312 mm, so it was probably wrong**;
- aluminium bosses on 5 % of the wall surface that take 23 % of the heat on average over a 3-minute fill;
- a new, time-resolved fill (Fig. 8a: gas, liner/composite interface and outer surface), extracted from the vector artwork.

The boss heat capacity is not given, so it is solved to match the 23 % share: 2.2 kJ/K. No measured temperature is used, and
`h_scale` is unchanged. End-of-fill error (K):

| | Fig. 8a, 8 g/s | JRC 8 g/s | JRC 2 g/s | Air Liquide 2 g/s |
|---|---|---|---|---|
| **Gas:** earlier result | +0.8 | +6.1 | +4.4 | +3.7 |
| Gas: measured properties | +0.1 | +5.3 | +2.9 | +2.0 |
| Gas: and the authors' geometry | +0.4 | +5.7 | +3.3 | +2.5 |
| **Gas: and bosses** | **-3.1** | **+2.1** | **+1.4** | **+0.2** |
| **Interface:** earlier result | +4.8 | +8.8 | +4.7 | - |
| Interface: measured properties | +0.8 | +4.5 | +1.2 | - |
| Interface: and the authors' geometry | -0.5 | +3.2 | +0.5 | - |
| **Interface: and bosses** | **-2.0** | **+1.6** | **-1.0** | - |

- **The wall temperature error was mostly bad input data.** The measured composite stores about 27 % more heat per volume at 23 C
  than the set I had used, and more still when warm. That alone removes 3.5-4.3 K of the interface error.
- **The bosses then lower the gas by 1.9-3.6 K.** The authors report about 4.5 K for a 3-minute fill in their own model.
- **The gas error is now centred on zero (mean +0.1 K) but still spreads over 5 K.** The two 8 g/s fills are nominally the same,
  yet the model is 3.1 K too cold on one and 2.1 K too hot on the other. The likely cause is the fuel temperature: neither source
  gives its history, only -20 C, and 5 K on it moves the gas by about 4 K. In Fig. 8a the measured gas reaches 64 C at 30 s
  where the model has 56 C, which points to warmer fuel early on. **An average near zero on four fills is not proof.**
- **Fig. 8a may have ended at a higher pressure than its caption says** (750 bar, against about 815 bar for the paper's own end
  criterion). That would change its gas error from -3.1 to -1.0 K; see the [40 L tank](validation-hytransfer-40l.md).
- **It does not depend much on the convection model.** The paper also gives a correlation measured on this tank. It is well below
  the calibrated one late in the fill (about 600 against 1350 W/m2K), but the final gas error changes by only 0.7-1.2 K, except for
  the Air Liquide fill (+5.6 K), whose gas was stratified, outside the correlation's stated range.
- **The authors' own model, run with the real inlet history, is 1.5 K (gas) and 1.3 K (interface) too cold on Fig. 8a.** Mine, with
  their correlation, is 2.4 and 2.7 K too cold.
- **The boss model is crude.** It is one lump at uniform temperature. In the paper's Fig. 7 the boss heat flow keeps rising slowly
  through the fill (about 640 to 710 W), while mine falls from 720 to 440 W, so the real bosses probably store more heat
  than 2.2 kJ/K. That capacity already equals 2.5 kg of aluminium.

**What this does not show.** The 29 L JRC tank has steel bosses and no measured properties, so its +4.9 K mean error is still
unexplained, though the same two causes are the obvious suspects. The geometry study and the nominal Phase 2 map use generic
properties and no bosses, and are unchanged; the measured properties were later added to the Monte Carlo ranges.

Figure: `figures/fig13_validation_hytransfer_measured.png`; `results/validation_hytransfer_measured.csv` and `..._boss.csv`.


![validation hytransfer measured](../figures/fig13_validation_hytransfer_measured.png)
