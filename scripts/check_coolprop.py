"""Smoke test for the CoolProp backend. Run this first:  python scripts/check_coolprop.py

Checks that CoolProp imports, that its hydrogen properties agree with the built-in approximation to a few percent,
that every property call the model uses works, and that a full fill runs with both backends (reporting timing).
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

try:
    import CoolProp
except ImportError:
    sys.exit("CoolProp is not installed. Run:  pip install CoolProp")

from h2fill import AbelNoble, FillScenario, TankSpec, get_props, simulate  # noqa: E402

cp, an = get_props("coolprop"), AbelNoble()
print("CoolProp", CoolProp.__version__, "| backend:", cp.name)

print("\nDensity (kg/m3), CoolProp vs built-in:")
for P, T in [(2e6, 293.15), (35e6, 320.0), (70e6, 288.15), (70e6, 358.15)]:
    a, b = cp.rho_PT(P, T), an.rho_PT(P, T)
    print(f"  {P/1e6:5.0f} MPa {T-273.15:6.1f} C : {a:7.2f} vs {b:7.2f}  ({100*(b/a-1):+.2f} %)")

print("\nEvery property call the model makes (70 MPa, 288 K state):")
rho = cp.rho_PT(70e6, 288.15)
for name, val in [
    ("P(T,rho)", cp.P(288.15, rho)), ("u", cp.u(288.15, rho)), ("cv", cp.cv(288.15, rho)),
    ("h(T,P)", cp.h_TP(233.15, 70e6)), ("dP/dT", cp.dP_dT(288.15, rho)), ("dP/drho", cp.dP_drho(288.15, rho)),
    ("du/drho", cp.du_drho(288.15, rho)), ("transport", cp.transport(288.15, rho, 70e6)),
]:
    print(f"  {name:10s} {val}")

print("\nOne 3-minute fill into a 125 L tank, both backends:")
tank, sc = TankSpec(0.125), FillScenario()
res = {}
for label, props in [("built-in", an), ("CoolProp", cp)]:
    t0 = time.time()
    r = simulate(tank, sc, props=props)
    res[label] = r
    print(f"  {label:9s} peak gas {r.T_gas_max-273.15:6.2f} C | final mass {r.m_final:.3f} kg | SOC {r.soc:.3f} | {time.time()-t0:.1f} s")
d = res["CoolProp"].T_gas_max - res["built-in"].T_gas_max
print(f"\nPeak temperature difference (CoolProp - built-in): {d:+.2f} K  -> {'OK' if abs(d) < 3 else 'CHECK: larger than expected'}")
