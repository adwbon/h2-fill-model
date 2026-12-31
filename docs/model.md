# The model and its inputs

[Back to the README](../README.md)

This page describes `src/h2fill/tank.py`, the property backend, and where the wall data come from. The same model is used for vehicle tanks and for
[large tanks and trailers](large-tanks.md). Tank types are written as Type III and IV on the older pages and as 3 and 4 on the newer ones: metal liner and plastic liner, both
fully wrapped in composite.

Gas is lumped (uniform temperature, density = m/V). Open-system energy balance:

    m cv dT/dt = mdot (h_in - u - rho du/drho) - Q_gw        dm/dt = mdot

The pressure follows a prescribed history (a linear ramp, or a measured P(t)); at each step the flow that
satisfies `dP/dt` is solved algebraically from the EOS derivatives, so no flow profile is imposed. For large tanks the flow is constant instead, and the pressure follows from the mass and temperature. After the fill
the model can run a no-flow hold period.

The wall is a 1-D finite-volume model (liner + composite, 15 nodes; for steel vessels both layers are steel), radial-cylindrical by default or a planar slab
(as in the validation paper), with convection to ambient outside. Gas-to-wall heat transfer is a mixed
natural/forced correlation (`Nu = 0.10 Ra^(1/3)` blended with `Nu = 0.023 Re^0.8 Pr^0.4`) times a multiplier
`h_scale` **calibrated against experiment** (see [validation-woodfield.md](validation-woodfield.md)). Two published correlations are available instead: one measured on the 36 L tank
(`h_model="injector"`) and one for [large tanks](large-tanks.md) (`h_model="large_tank"`), where the calibrated one reads a few degrees cold on the largest. They are used only for comparison.

## When a fill ends

In the validations, the fill follows the measured pressure. In the geometry, pre-cooling, hot-spot and station studies and for vehicle tanks in the [web app](app.md), pressure rises in a straight
line and keeps rising at the same rate after 70 MPa, until the first of these (`h2fill.tank.complete_fill`):

- the tank is 100 % full, meaning the gas density at 70 MPa and 15 C;
- the gas reaches 85 C;
- the pressure reaches 87.5 MPa (1.25 x 70 MPa).

The third is a backstop: a full tank at 85 C is at 87.3 MPa, so one of the other two always comes first. The model stops at exactly the right
moment; a real station has to estimate how full the tank is from pressure and temperature signals.

- **Fill times are times to 70 MPa.** A "3 minute fill" sets how fast the pressure rises. Filling completely can take up to 35 % longer, or slightly less
  time for cold tanks that are full before 70 MPa.
- **"Warmest allowed fuel"** is the warmest constant fuel temperature that still fills the tank completely before the gas reaches 85 C.
- **Other rated pressures.** 100 % full and the pressure limit follow the rated pressure `p_nwp`, 70 MPa unless stated. The [trailer study](large-tanks.md) uses 166 and 250 bar, with
  each vessel's own temperature limit, and a constant flow instead of a steady pressure rise.
- **Until December 2026 these studies ended at 70 MPa,** which left warm tanks only 86-92 % full. All of them were rerun. The comparisons of older model versions
  further down this page were not, because they only show the effect of one change at a time.

## Wall data

**Type IV wall properties** (geometry study, pre-cooling map and large type 4 vessels) are cited values. The nominal set is the one used by
Kuroki et al. (2023), stated there to be close to the values set in SAE J2601. Two published sets for the JRC-tested 29 L Type IV
tank and one measured on the HyTransfer 36 L tank complete the spread used in the Monte Carlo:

| Source | Liner k (W/m K) | Liner rho (kg/m3) | Liner cp (J/kg K) | CFRP k, through thickness | CFRP rho | CFRP cp |
|---|---|---|---|---|---|---|
| Kuroki et al. 2023, *Energy Technol.* 11, 2300239, doi:10.1002/ente.202300239 (**nominal**) | 0.50 | 945 | 2100 | 0.50 | 1494 | 1120 |
| Molkov, Dadashzadeh & Makarov 2019, *Int. J. Hydrogen Energy* 44, 4374, doi:10.1016/j.ijhydene.2018.12.115 | 0.385 | 945 | 1580 | 0.74 | 1494 | 1120 |
| Melideo & Desideri 2024, *Int. J. Hydrogen Energy* 72, 1287, doi:10.1016/j.ijhydene.2024.05.444 | 0.51 | 950 | 1850 | 0.69 | 1578 | 1298 |
| Bourgeois et al. 2017, *Int. J. Hydrogen Energy* 42, 13789, doi:10.1016/j.ijhydene.2017.01.165 (**measured**, 40 C row) | 0.38 | 954 | 2090 | 0.54 | 1442 | 1010 |

The measured set varies with temperature. Its 40 C row is used because constants at that temperature reproduce the model's own
result with the full variation to within 0.7 K (0.15 K on average, `scripts/measured_wall_precooling.py`); no experiment was
involved in that choice. Xie et al. 2024 give other constants for the same 36 L tank, with a composite heat capacity about 27 %
lower. They are left out because the measurement supersedes them.

The two JRC-tank sets describe the same vessel yet differ by 18 % in liner volumetric heat capacity and 32 % in liner
conductivity, which shows how loosely these properties are known. Earlier versions of this project used uncited
"typical" values (liner 0.45 / 950 / 2300, CFRP 0.70 / 1550 / 1000); see "Effect of citing the wall properties" below.

**Type IV wall thickness.** The generic wall (4 mm liner, composite 0.1 D) sits inside the published range:

| Tank | Volume (L) | Inner diameter D (mm) | Liner (mm) | Composite (mm) | Composite / D | Source |
|---|---|---|---|---|---|---|
| JRC | 28.9 | 230 | 2.7 | 21.8 | 0.095 | Xie et al. 2023, doi:10.3390/hydrogen4040058 |
| HyTransfer (Hexagon) | 36 | 262 | 3.8 | 27.8 | 0.106 | Xie et al. 2024, doi:10.1016/j.ijhydene.2024.05.047 |
| Passenger car | 24 | 203 | 3.0 | 20 | 0.099 | *Energies* 2023, 16, 2918 |
| DOE/Argonne reference design | 147 | 391 | 5.0 | 37.4 | 0.096 | DOE Program Records 13010 and 15013 |
| Heavy-duty truck | 367 | 500 | 5.0 | 40 | 0.080 | *Energies* 2023, 16, 2918 |

For the HyTransfer tank, sensor coordinates in de Miguel et al. (2016b) imply a composite of about 21 mm (0.080 D) instead
of the 27.8 mm above, which Xie et al. traced from a drawing. The 21 mm value is used in its validation.

The DOE reference is the closest match to the 125 L baseline (same 391 mm inner diameter; the model has 4 mm and
39.1 mm). Swapping any published value into the model changes the allowed fuel temperature by at most 0.5 K for the 125 L
tank and 1.2 K for the smallest (15.6 L) tank of the geometry study (`scripts/wall_thickness_sensitivity.py`). That is
below the other uncertainties, so the generic values were kept. Details in `data/type_iv_dimensions.csv`.

Properties come from CoolProp (Leachman EOS) when installed, otherwise a built-in Abel-Noble approximation
(about 1 % density error at 70 MPa). All numbers in this project were produced with CoolProp 8.1.0 (HEOS backend). The model
was first developed with the built-in approximation; switching to CoolProp moved every result by about 1 K or less
and changed no conclusion (see "Effect of the property backend" below).

## Effect of the property backend

Re-running everything with CoolProp instead of the built-in Abel-Noble approximation (this comparison was made with the
earlier, uncited wall properties):

- Calibrated `h_scale` changed from 5.14 to 5.2.
- Validation peak errors changed by -0.5 to +0.2 K. The pattern (always over-predicting, about as much as the authors'
  model, worst for vessel C) did not change.
- Geometry study: peak temperatures 0.7-1.1 K cooler, allowed fuel temperatures 0.5-1.0 K warmer. The 1-to-8-tank effect
  shrank slightly (8.4 to 8.1 K in peak temperature, 20.6 to 20.1 K in fuel temperature). No conclusion changed.

The property approximation is therefore a small error source next to the validation errors. Most
automated tests run fills with the built-in backend, for speed. Those of the web app use CoolProp and compare with the saved study results.
`scripts/check_coolprop.py` compares the two (density within 1 %, peak temperature for one fill within 1.3 K).

## Effect of citing the wall properties

Replacing the uncited "typical" Type IV values with the cited nominal set changed:
- Geometry study: peak temperatures 0.2-0.3 K warmer and allowed fuel temperatures 0.4-1.1 K colder. The 1-to-8-tank
  effect is almost unchanged (8.1 to 8.0 K in peak temperature, 20.1 to 19.5 K in fuel temperature).
- Pre-cooling map: where pre-cooling was needed before and after, the required fuel is 0.1-2.6 K colder (0.9 K on
  average). 90 of 200 points then needed pre-cooling, up from 87 (now 98, because fills end later).
- Monte Carlo: the sensitivity ranking changed for long fills (see [precooling.md](precooling.md)). The old +/-20 % judgment range made the
  composite look unimportant.

The validation, and therefore h_scale, is unaffected: the Woodfield vessels use their own published properties.
