# Blind check: HyTransfer 40 L Type III tank

[Back to the README](../README.md)

Script: `scripts/validate_type3_40l.py`.

**The model runs 5-7 K too hot here as well. Convection is not the cause. The published measurements do not close an energy
balance on this tank's wall either, by about 30 %, and I do not know why.** This is the best-documented tank so far. Its wall properties were measured, and for two JRC
fills so were the inlet temperature and pressure (Melideo et al. 2015). An aluminium liner also removes the plastic-liner
questions. Geometry and all primary choices were fixed before the first run; nothing is fitted. Error at 190 s (K):

| Fill | Gas | Liner/composite | Outer surface | RMS from 20 s, gas / liner |
|---|---|---|---|---|
| EXP01, -20 C fuel | +5.2 | +6.3 | +1.4 | 5.9 / 5.9 |
| EXP02, 0 C fuel, then -30 to -38 C | +6.2 | +6.9 | +1.7 | 6.6 / 6.5 |

**Energy balance from the measurements alone.** Using measured pressure, gas and inlet temperature, and the measured liner
temperature, with no convection model:

| By 190 s | Left the gas | In the liner | In the composite | Unaccounted for |
|---|---|---|---|---|
| EXP01 | 823 kJ | 294 kJ | 292 kJ | 237 kJ (29 %) |
| EXP02 | 886 kJ | 295 kJ | 326 kJ | 264 kJ (30 %) |

- **It is not convection.** Gas and liner are too hot by similar amounts, and across the whole h_scale band neither drops below
  +4.3 K. The model stores too little heat, or is given too much.
- **Metal ends cannot be the main answer.** I described this tank earlier as having no bosses, which is what Bourgeois et al. say.
  Melideo et al. say it has two metallic bosses and draw them. But holding the missing heat would take 6.6-7.5 kg of aluminium
  even if it became as hot as the gas, and the vessel's published mass leaves about 0.3 kg beyond the modelled wall. Only parts
  outside that mass (valve, plugs, test fittings) or a wrong wall mass could change this.
- **How firm is the 30 %?** Shifting one reading at a time (inlet or gas by 2 K, liner sensor by 3 K, liner 1 mm thicker or thinner)
  gives 21-37 %, so no single one removes it. Several together could shrink it a lot. The same calculation closes to within
  2 % on a simulated fill, so the method itself is not the cause.
- **Half of it appears in the first 20 s.** The modelled liner is already 6 K too hot by then and stays about 6 K too hot. The
  in-tank pressure is my estimate in this period, but its shape is not the cause: joining it to the inlet curve at 8, 18 or 40 s
  leaves the final share at 28-32 % and the gas error at +4.9 to +6.3 K. (8 s is probably more realistic than the 18 s fixed
  beforehand, judging by the flow a 3 mm injector can pass.) A slow inlet sensor cannot explain it alone: the fuel would have had
  to be more than 30 K colder than measured for the whole 20 s. After that the unaccounted share is 19-20 %.
- **What could still explain it:** gas or liner sensors that do not represent the averages, the flow or pressure data, wall
  dimensions, or heat going to parts outside the vessel. The data here cannot separate these.
- **The liner thickness is the weakest input.** It is scaled from a figure, not stated. 4 and 6 mm give gas errors of +7.2 and
  +3.5 K in EXP01. The published mass rules out a liner much thicker than 6 mm if the wall is uniform.
- **The inlet history matters.** Using the nominal instead of the measured fuel temperature changes the EXP02 gas error from +6.2 to
  -0.4 K. Agreement found with nominal inlet temperatures, as on the 36 L tank, should be read with that in mind.
- **Evidence against a missing heat sink.** For another fill of this tank (Fig. 8b), Bourgeois et al. use a similar model without
  bosses and end only 1.8 K (gas) and 1.7 K (liner) too hot. Their convection correlation was partly fitted to this tank, and they do
  not give their wall thicknesses. My model gives -0.3 K (gas) on that fill with an assumed constant -20 C inlet. Its caption says 750 bar, but the paper's end criterion (100 % state of charge) needs about 815 bar, which gives
  +1.6 K. The same doubt applies to Fig. 8(a) of the 36 L tank: its -3.1 K would become -1.0 K.
- **Other caveats.** The gas and liner readings are single sensors near the top. The JRC's own CFD model was also too hot at them, by 3-4 K.

**What this changes.** The over-prediction is not specific to plastic liners, and it survives measured inlet histories. This tank does
not confirm the boss explanation found for the 36 L tank, nor contradict it. Until the energy balance closes, I would not use the
size of the error on this tank to correct other results, and none has been corrected.

Figure: `figures/fig14_validation_type3_40l.png`; `results/validation_type3_40l.csv`, `results/type3_40l_energy_balance.csv`.


![validation type3 40l](../figures/fig14_validation_type3_40l.png)
