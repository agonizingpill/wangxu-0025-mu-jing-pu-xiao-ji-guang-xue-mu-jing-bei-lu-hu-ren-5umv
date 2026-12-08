"""Fit Chebyshev response curves to traceable grid magnification measurements."""
from hashlib import sha256
import json

import numpy as np
from numpy.polynomial import Chebyshev

COMPARE_POSITIONS = np.array([.20, .40, .50, .60, .80])


def model(scan):
    rows = scan["readings"]
    radii = np.array([point["radius_hundredths"] for point in rows]) / 100.0
    ratios = np.array([float(point["image_pitch_um"]) for point in rows]) / float(scan["pitch_um"])
    estimated = Chebyshev.fit(radii, ratios, deg=2, domain=[0.0, 1.0])
    residual = float(np.sqrt(np.mean((estimated(radii) - ratios) ** 2)))
    return estimated(COMPARE_POSITIONS), {
        "scan_code": scan["code"], "points": len(rows), "orthogonal_coefficients": estimated.coef.round(7).tolist(),
        "rmse_x": round(residual, 7),
        "evidence_sha256": sha256(json.dumps(scan, sort_keys=True, default=str).encode()).hexdigest(),
    }
