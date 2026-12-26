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

Wall properties and the 3.8 mm liner are from Xie et al. 2024, Table 1. No PDF or figure is included.
