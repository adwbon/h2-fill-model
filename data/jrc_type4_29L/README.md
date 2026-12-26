# JRC GasTeF fills of a 29 L Type IV tank (transcribed tables)

`repeat_fills.csv` and `precooled_fills.csv` are transcribed by hand from tables in an open-access paper (CC BY 3.0).
The `fillA_*` and `fillB_*` files are digitized from figures; see the last section.

**Source:** B. Acosta, P. Moretto, N. de Miguel, R. Ortiz, F. Harskamp, C. Bonato, "JRC reference data from
experiments of on-board hydrogen tanks fast filling", *Int. J. Hydrogen Energy* 39 (2014) 20531-20537,
doi:10.1016/j.ijhydene.2014.03.227. Open access under CC BY 3.0.

- `repeat_fills.csv`: Table 3, statistics of 12 repeat fills of the 29 L Type IV tank, 2-76.9 MPa at an average
  pressure ramp rate of 17.8 MPa/min, hydrogen not pre-cooled. Temperatures are tank-averaged gas temperatures.
  The paper does not give the inlet (delivery) gas temperature for these tests.
- `precooled_fills.csv`: Table 5, fills with hydrogen pre-cooled to about -30 C, initial pressure 2 MPa. SoC was
  computed by the authors "using the equation in the SAE J2601" from end pressure and temperature; the final gas
  temperature is not tabulated.

The paper states that all tests were made with the tank's containment sleeve "maintained at room temperature"
(conference version, ICHS 2013), but gives no number.

## Tank (from Table 1 of the same paper, plus wall thicknesses from a second source)

| Quantity | Value | Source |
|---|---|---|
| Storage volume at 70 MPa | 28.9 L | Acosta et al. 2014, Table 1 |
| Internal / external diameter | 230 / 279 mm | Acosta et al. 2014, Table 1 |
| External length | 827 mm | Acosta et al. 2014, Table 1 |
| Liner | HDPE, 2.7 mm | Xie, Makarov, Kashkarov & Molkov, *Hydrogen* 4 (2023) 1001-1021, doi:10.3390/hydrogen4040058, Table 1 |
| Composite shell | glass and carbon fibre epoxy, 21.8 mm | same |
| Inlet orifice | 3 mm | Acosta et al. 2014 |

The two wall thicknesses add to 24.5 mm, which matches (279 - 230) / 2. Wall thermal properties for this tank are in
`h2fill.tank.TYPE_IV_SOURCES` (Molkov et al. 2019 and Melideo & Desideri 2024 both give sets for it).

## Digitized time series

Experiments: N. de Miguel et al., "The role of initial tank temperature on refuelling of on-board hydrogen tanks",
*Int. J. Hydrogen Energy* 41 (2016) 8606-8615, doi:10.1016/j.ijhydene.2016.03.158 (open access, CC BY-NC-ND 4.0).

- `equilibrium_fills.csv`: transcribed from that paper's Table 3 (Type IV rows), with fill times from its Table 2. Delivery
  temperature is 25 C for the 270 s fills and 20 C for the 200 s ones per Table 2 (Table 3 groups them as "20-25").

The curves come from later papers that replot them, traced with `scripts/digitize_demiguel2016.py`. The PDFs are not included.

- `fillA_temperature.csv`: mean gas temperature. `T_gas_C` is from Xie et al. 2023, Fig. 4 (CC BY 4.0). `T_fig3_C` and
  `T_fig5_C` are the same curve traced from Figs. 3 and 5 as a check (max difference 0.35 C); blank before 65 s, where
  other curves hide the line. Below about 4 s the curve is too steep to read reliably.
- `fillA_pressure.csv`: in-tank pressure, Xie et al. 2023, Fig. 10. In the first 14 s or so this is their simulated
  tank pressure; the measured line is the inlet pressure. 9-17 s is omitted, where the two lines merge.
- `fillB_temperature.csv`: the 14 plotted points in Molkov et al. 2019, Fig. 4(c), doi:10.1016/j.ijhydene.2018.12.115.
