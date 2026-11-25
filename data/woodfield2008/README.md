# Digitized data: Woodfield, Monde & Takano (2008)

P. L. Woodfield, M. Monde, T. Takano, "Heat Transfer Characteristics for Practical Hydrogen Pressure Vessels Being
Filled at High Pressure", Journal of Thermal Science and Technology 3(2), 241-253 (2008). doi:10.1299/jtst.3.241

These CSVs are values read from the paper's published figures for the purpose of model validation; they are not
the authors' raw data. Cite the paper when using them. The paper's PDF is not included; download it from J-STAGE.

| File | Source figure | Contents |
|---|---|---|
| A_5min, A_10min, A_20min | Fig. 5(a)-(c) | vessel A (205 L, 35 MPa) |
| B_5min | Fig. 5(d) | vessel B (39 L, 35 MPa) |
| C_10min, C_20min | Fig. 6(a)-(b) | vessel C (130 L, 70 MPa) |
| A_5min_inlet | Fig. 3 | measured inlet temperature to vessel A |

Columns: `series, t_s, value`. Series: `P_MPa` (pressure), `T_TD_C`, `T_TA_C`, `T_TB_C`, `T_TE_C` (gas
thermocouples), `calc_gas_C` (the authors' own calculated gas temperature), `inlet_C`.
Regenerate with `python scripts/digitize_woodfield2008.py path/to/paper.pdf`.
