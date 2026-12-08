"""Apply the classroom optical tolerance to both curves and their fit quality."""
import numpy as np

from domain.response_curve import COMPARE_POSITIONS, model

MAX_DIFFERENCE_PCT = 1.2
MAX_REFERENCE_OFFSET_PCT = 2.0
MAX_RESIDUAL_X = 0.08


def compare(lending, receiving):
    left, first = model(lending)
    right, second = model(receiving)
    nominal = float(lending["nominal_x"])
    difference = np.abs(left - right) * 100 / nominal
    offset = max(float(np.max(np.abs(left - nominal))), float(np.max(np.abs(right - nominal)))) * 100 / nominal
    reasons = []
    if float(np.max(difference)) > MAX_DIFFERENCE_PCT:
        reasons.append("inter_lab_difference")
    if offset > MAX_REFERENCE_OFFSET_PCT:
        reasons.append("nominal_offset")
    if max(first["rmse_x"], second["rmse_x"]) > MAX_RESIDUAL_X:
        reasons.append("unstable_response_fit")
    return {
        "method": "chebyshev_degree_2", "lending": first, "receiving": second,
        "grid_trace_ref": lending["trace_ref"], "outcome": "compatible" if not reasons else "hold",
        "hold_reasons": reasons, "maximum_difference_pct": round(float(np.max(difference)), 5),
        "maximum_nominal_offset_pct": round(offset, 5),
        "cross_field": [
            {"radius": float(at), "lending_x": round(float(x), 6), "receiving_x": round(float(y), 6)}
            for at, x, y in zip(COMPARE_POSITIONS, left, right, strict=True)
        ],
    }
