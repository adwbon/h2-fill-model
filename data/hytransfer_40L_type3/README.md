# HyTransfer 40 L Type III tank (aluminium liner, 70 MPa)

**Fills EXP01 and EXP02.** D. Melideo, D. Baraldi, B. Acosta-Iborra, R. Ortiz Cebolla, P. Moretto, "CFD investigation of filling and
emptying of hydrogen tanks", ICHS 2015, paper 137, https://hysafe.info/ichs2015/images/papers/137.pdf. The PDF is not included.
Traced with `scripts/digitize_melideo2015.py` and checked by overlaying the traces on the figures.

- `inlet.csv`: Fig. 2, pressure and temperature measured at the tank inlet. The pressure is that of the inlet line, which leads the
  tank during the first 15-20 s.
- `temperatures.csv`: Fig. 4, one reading every 10 s. TT3 is a gas sensor and TC7 a liner/composite sensor, both near the top of
  the tank; EWT2 is on the outside. **Single sensors, not averages.** The last points are within 0.5 K of the end values in Table 3.

**Fig. 8(b) fill and wall properties.** Bourgeois et al. 2017, *Int. J. Hydrogen Energy* 42, 13789, doi:10.1016/j.ijhydene.2017.01.165.

- `measured_wall_properties.csv`: Table 3, Type 3 tank, 23-100 C.
- `bourgeois_fig8b.csv`: Fig. 8(b), averaged sensors, from the vector artwork (`scripts/digitize_bourgeois2017.py`). No inlet history
  is given. The caption says 750 bar, but the stated end criterion (100 % state of charge) would need about 815 bar.

## Geometry, and two conflicts between sources

| Quantity | Value | Source |
|---|---|---|
| Volume, bore | 40 L, 267 mm | Bourgeois et al. 2017, Table 4 |
| Outside diameter, vessel mass | 329 mm, 41.5 kg | Acosta et al. 2014, *Int. J. Hydrogen Energy* 39, 20531, Table 1 (JRC's 40 L Type III tank) |
| Liner / composite split | 5.1 / 25.9 mm | Scaled from the proportions in Melideo et al. 2015, Fig. 8; not stated anywhere as numbers |

- **Bore.** Acosta et al. give 290 mm, and a 2024 paper (*Energies* 17, 1375) uses 290 mm with a 4 mm liner and 15 mm composite. That wall
  weighs 23.4 kg. With 267 mm it weighs 41.2 kg, so 267 mm is used.
- **Bosses.** Bourgeois et al. say this tank has none; Melideo et al. say it has two metallic bosses, and draw them. They are probably
  aluminium ends in one piece with the liner. No source gives a size.
