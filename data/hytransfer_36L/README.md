# HyTransfer 36 L Type IV tank (Hexagon)

**JRC fills.** N. de Miguel, B. Acosta, P. Moretto, R. Ortiz Cebolla, "Influence of the gas injector configuration on the
temperature evolution during refueling of on-board hydrogen tanks", *Int. J. Hydrogen Energy* 41 (2016) 19447-19454,
https://www.sciencedirect.com/science/article/pii/S0360319916307340

- `jrc_end_of_fill.csv`: transcribed from Table 1. `T_liner_interface_C` is a thermocouple between liner and composite near
  the top of the tank; `well_mixed` is my label (gas maximum minus minimum below 5 K).
- `jrc_histories.csv`: read by eye from the plots, about +/-0.5 MPa and +/-1 C. 2 g/s from Fig. 4 (3 mm injector); 8 g/s from
  Fig. 7 (6 mm injector), also used as the pressure history of the 3 mm, 8 g/s fill, which is not plotted.
- Conditions from the text: start 2 MPa and 20 C in equilibrium; inlet -20 C on average (its history is not given).
- Fig. 2 gives the wall: interface at radius 135 mm, outer surface at 156 mm.

**Air Liquide fill.** Experiment of Gonin et al., as reported by Xie, Makarov, Kashkarov & Molkov, *Int. J. Hydrogen Energy*
70 (2024) 715-728, doi:10.1016/j.ijhydene.2024.05.047. Inlet temperature and pressure are that paper's Eqs. 1-4.

- `airliquide_temperature.csv`: mean of ten thermocouples, traced from Fig. 10 with `scripts/digitize_hytransfer.py`.
  `T_check_C` is the same curve from the second panel (max difference 0.3 C).

**Measured properties, bosses and a third data set.** T. Bourgeois, T. Brachmann, F. Barth, F. Ammouri, D. Baraldi, D. Melideo,
B. Acosta-Iborra, D. Zaepffel, D. Saury, D. Lemonnier, "Optimization of hydrogen vehicle refuelling requirements", *Int. J.
Hydrogen Energy* 42 (2017) 13789-13809, doi:10.1016/j.ijhydene.2017.01.165. The paper is not included.

- `measured_wall_properties.csv`: Table 3, Type 4 tank, measured at 23-100 C.
- `bourgeois_fig8a.csv`: Fig. 8(a), extracted from the vector artwork with `scripts/digitize_bourgeois2017.py` (axis calibration
  within 0.03 C and 0.07 s). `authors_*` columns are the authors' own model, for comparison only. The caption gives 20 to
  750 bar in 180 s with a -20 C inlet; the curves show about 162 s, which matches 8 g/s into 37 L. No inlet or pressure
  history is given.
- From the text and other figures: 37 L, 270 mm bore (Table 4); liner about 4.1 mm and composite to about 27 mm (dashed lines
  in Fig. 14); bosses 5 % of the wall surface and 23 % of the heat, aluminium (p. 13798).

**Dome wall.** Kashkarov, Molkov & Makarov, ICHS 2021 paper 13 (https://hysafe.info/uploads/papers/2021/13.pdf), and Molkov et
al., "Performance of hydrogen storage tank with TPRD in an engulfing fire", *Int. J. Hydrogen Energy* 2021, both give for a
36 L, 70 MPa tank (325 mm outside, 910 mm long): domes 5.27 mm liner and 22.26 mm composite, cylinder 3.81 and 27.75 mm. I
take this to be the same tank design because volume, diameter and cylinder wall match Xie et al. 2024. The ICHS paper credits the dome values to a private
communication (P. Heggem, 2013), so they cannot be checked further. Used only by
`scripts/dome_wall_study.py`.

Wall properties and the 3.8 mm liner are from Xie et al. 2024, Table 1. No PDF or figure is included.
