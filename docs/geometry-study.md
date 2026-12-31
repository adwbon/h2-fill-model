# Geometry study: number of tanks and shape

[Back to the README](../README.md)

Script: `scripts/run_geometry_study.py`.

125 L total storage (about 5 kg H2), -40 C fuel, 20 C ambient, using the calibrated `h_scale`. Pressure rises from 2 to 70 MPa in 3 min and keeps
rising at that rate until the tank is full ([when a fill ends](model.md#when-a-fill-ends)).
Tanks are generic Type IV (4 mm HDPE liner, composite thickness 0.1 D, cited nominal wall properties; see [model.md](model.md)).

![Peak gas temperature and allowed fuel temperature against surface area per volume](../figures/fig2_surface_to_volume_effect.png)

- Splitting storage into more, smaller tanks lowers peak gas temperature (63.5 C with 1 tank to 54.6 C with 8, an 8.8 K
  drop) and raises the warmest fuel that fills them completely within the 85 C limit by 18.8 K (-17.7 C to +1.1 C).
- Every fill ends 100 % full. With -40 C fuel that takes 82.0 MPa and 212 s with 1 tank, 79.9 MPa and 206 s with 8. At the warmest allowed fuel it
  takes 87.3 MPa.
- **These numbers changed.** Fills used to end at 70 MPa, with the tanks 86-92 % full. That gave 60.9 to 52.8 C, and fuel at -13.2 to +6.3 C.
  Filling completely needs fuel about 5 K colder. The benefit of more tanks is about the same.
- The trend follows surface-area-to-volume ratio: the single-tank L/D sweep falls on the same line as the multi-tank sweep
  (every L/D point within 0.1 K of a fit to the multi-tank points).
- Composite thickness has no measurable effect over a 3-minute fill (fixed 39 mm wall vs thickness scaled with D: at most
  0.009 K difference in peak temperature; heat penetrates only the liner and the first few mm of composite), so S/V, not
  wall mass, is the lever for these tanks. This does not carry over to metal liners, where Woodfield et al. found wall heat
  capacity matters.
- The trend was also present before calibration (h_scale = 1: 8.3 K drop in peak temperature, 16.3 K gain in allowed fuel
  temperature); calibration moved peak temperatures 1.9-2.5 K cooler.
- **Splitting storage also raises the risk of hot spots.** Tanks filled in parallel share the flow, so each needs a smaller injector
  to stay mixed: 3.1 mm at most with 8 tanks in a 3 min fill, against 8.6 mm with one (see [hot-spots.md](hot-spots.md)). The cooler average
  temperatures above only count if the gas is mixed.
- **The warmer fuel saves little electricity at the station:** 0.07-0.09 kWh/kg from 1 to 8 tanks, although 30 % less heat has to be
  removed ([station.md](station.md)).

Caveats: one fill duration, one ambient, constant fuel temperature, no hose or valve model, no J2601 warm-up ramp,
equal flow split between parallel tanks, one generic wall for every tank size (published liners run from 2.7 to 5 mm).

Results: `results/geometry_study.csv`. Gas temperature during the fill:

![Gas temperature during the fill for different tank counts](../figures/fig1_gas_temperature_traces.png)
