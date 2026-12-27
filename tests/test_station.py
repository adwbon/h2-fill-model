"""Station side: cooling duty, uncooled inlet temperature, chiller efficiency and compression."""
import numpy as np
import pytest

from h2fill import AbelNoble, FillScenario, TankSpec, simulate
from h2fill import station as st

P, TA, TF = AbelNoble(), 293.15, 253.15
R = simulate(TankSpec(0.125), FillScenario(T_amb=TA, T_fuel=TF, fill_time_s=180.0), props=P, h_scale=5.0)


def test_cooling_closes_the_energy_balance_from_store_to_tank():
    """Heat out at the chiller = enthalpy drawn from the store - energy gained by the gas - heat passed to the tank wall."""
    c = st.cooling(R, TF, TA, P)
    dU = R.m[-1] * P.u(R.T_gas[-1], R.m[-1] / 0.125) - R.m[0] * P.u(R.T_gas[0], R.m[0] / 0.125)
    wall = np.sum(0.5 * (R.Q_wall[1:] + R.Q_wall[:-1]) * np.diff(R.t))
    assert c["heat_kWh"] * 3.6e6 == pytest.approx(P.h_TP(TA, st.P_STORE) * (R.m[-1] - R.m[0]) - dU - wall, rel=0.01)
    assert c["dispensed_kg"] == pytest.approx(R.m[-1] - R.m[0])
    assert c["peak_kW"] >= c["mean_kW"] > 0


def test_ambient_cooler_leaves_nothing_for_the_chiller_when_fuel_is_at_ambient():
    r = simulate(TankSpec(0.125), FillScenario(T_amb=TA, T_fuel=TA, fill_time_s=180.0), props=P, h_scale=5.0)
    assert st.cooling(r, TA, TA, P, ambient_cooler=True)["heat_kWh"] == pytest.approx(0.0, abs=1e-9)
    assert st.cooling(r, TA, TA, P)["heat_kWh"] > 0  # throttling still warms the gas


def test_less_throttling_means_less_cooling():
    full, cascade = st.cooling(R, TF, TA, P), st.cooling(R, TF, TA, P, cascade_margin=5e6)
    assert cascade["heat_kWh"] < full["heat_kWh"] < st.cooling(R, TF, TA, P, P_store=95e6)["heat_kWh"]


def test_uncooled_gas_arrives_warmer_than_ambient_and_keeps_its_enthalpy():
    f = st.uncooled_fuel_temperature(TA, P)
    assert f(5e6) > f(40e6) > TA
    assert f(st.P_STORE) == pytest.approx(TA, abs=0.01)
    assert P.h_TP(f(20e6), 20e6) == pytest.approx(P.h_TP(TA, st.P_STORE), rel=1e-6)


def test_chiller_efficiency():
    assert st.cop_published(308.15) == pytest.approx(0.852, abs=0.001)
    assert st.cop_carnot_scaled(TA, 233.15) == pytest.approx(st.cop_published(TA))
    assert st.cop_carnot_scaled(TA, 263.15) > st.cop_published(TA)


def test_compression_matches_published_minimum_work():
    pytest.importorskip("CoolProp")
    for p2, kwh in ((35e6, 1.05), (70e6, 1.36), (88e6, 1.47)):  # DOE Program Record 9013
        assert st.isothermal_work(2e6, p2) == pytest.approx(kwh, abs=0.015)
    assert st.compression_work(2e6, 88e6) == pytest.approx(3.0, rel=0.08)
    many = st.compression_work(2e6, 88e6, eta_isentropic=1.0, eta_drive=1.0, stages=60)
    assert many == pytest.approx(st.isothermal_work(2e6, 88e6), rel=0.02)
