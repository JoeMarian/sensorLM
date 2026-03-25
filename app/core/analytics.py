import numpy as np
from scipy.stats import skew


def compute_analytics(values, setpoint=60):
    values = np.array(values, dtype=float)

    mean = float(np.mean(values))
    variance = float(np.var(values))

    # ---------- Robust skew handling ----------
    if variance < 1e-6:
        skewness = 0.0
    else:
        skewness = float(skew(values))

    # ---------- First derivative ----------
    if len(values) > 1:
        dT_dt = float(np.mean(np.diff(values)))
    else:
        dT_dt = 0.0

    # ---------- Steady-state error ----------
    steady_state_error = abs(setpoint - mean)

    # ---------- Oscillation index ----------
    if len(values) > 2:
        zero_crossings = np.sum(np.diff(np.sign(np.diff(values))) != 0)
        oscillation_index = float(zero_crossings)
    else:
        oscillation_index = 0.0

    # ---------- Energy proxy ----------
    if len(values) > 1:
        energy_proxy = float(np.sum(np.abs(np.diff(values))))
    else:
        energy_proxy = 0.0

    return {
        "mean": mean,
        "variance": variance,
        "skew": skewness,
        "dT_dt": dT_dt,
        "steady_state_error": steady_state_error,
        "oscillation_index": oscillation_index,
        "energy_proxy": energy_proxy
    }
