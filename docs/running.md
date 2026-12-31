# Running everything

[Back to the README](../README.md)

Run from the repository root, in this order. `validate_woodfield.py` comes first because the others read its calibration.

    pip install -r requirements.txt
    python scripts/validate_woodfield.py        # calibrates h_scale, writes the h_scale band, results + figures
    python scripts/validate_jrc_type4.py        # blind Type IV check (needs the h_scale results above)
    python scripts/validate_jrc_transient.py    # the same tank, two time-resolved fills
    python scripts/validate_jrc_equilibrium.py  # the same tank, ten fills from thermal equilibrium
    python scripts/validate_hytransfer.py       # a second Type IV tank (36 L)
    python scripts/wall_temperature_dependence.py  # 29 and 36 L tanks with temperature-dependent wall properties
    python scripts/validate_hytransfer_measured.py  # 36 L tank with measured wall properties and bosses
    python scripts/validate_type3_40l.py       # 40 L Type III tank with measured inlet histories, energy balance (run after the line above)
    python scripts/boss_heat_share_study.py     # bosses sized from a published 23 % heat share
    python scripts/dome_wall_study.py           # 29 and 36 L tanks with a separate wall for the domes
    python scripts/wall_thickness_sensitivity.py  # generic wall against published dimensions
    python scripts/boss_bounding_study.py       # can the end bosses explain the Type IV over-prediction?
    python scripts/run_geometry_study.py        # uses the calibrated h_scale
    python scripts/measured_wall_precooling.py  # Phase 2 with the wall measured on the 36 L tank, against the nominal one
    python scripts/run_precooling_map.py        # Phase 2; about 30 min on 8 cores (--quick for a smoke test,
                                                #   --plot-only to redraw figures from saved results)
    python scripts/hot_spot_study.py            # which injectors keep the gas mixed, and the cost of a hot-spot margin
    python scripts/station_study.py             # cooling and compression energy at the station
    python scripts/large_tank_study.py          # 531 and 1,544 L tanks, and four trailer vessels; about 2 min
    python scripts/validate_tank_types.py       # types 3 and 4 at 244-350 L (run after the line above)
    python scripts/size_or_time.py              # why the largest tanks read cold; run after the two lines above
    streamlit run app/streamlit_app.py --server.address localhost  # the web app, see app.md
    pytest -q
