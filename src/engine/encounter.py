"""Short, linear encounter with Gaussian relative position in the encounter plane."""
import math

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr


def plane_pc(miss_m, covariance_m2, combined_radius_m):
    """Integrate over a hard-body disk in the principal axes of relative covariance."""
    mean = np.asarray(miss_m, dtype=float)
    cov = np.asarray(covariance_m2, dtype=float)
    radius = float(combined_radius_m)
    if (mean.shape != (2,) or cov.shape != (2, 2) or not np.isfinite(mean).all()
            or not np.isfinite(cov).all() or not math.isfinite(radius) or radius <= 0
            or not np.allclose(cov, cov.T, rtol=1e-12, atol=0)):
        raise ValueError("Expected finite 2D inputs, symmetric covariance and positive radius")
    values, axes = np.linalg.eigh(cov)
    if values[0] <= 0 or values[0] < values[1] * 1e-12:
        raise ValueError("Covariance must be positive definite and well conditioned")
    sx, sy = np.sqrt(values)
    mx, my = np.abs(axes.T @ mean)

    def integrand(z):
        x = mx + sx * z
        half = math.sqrt(max(0., (radius - x) * (radius + x)))
        # Reflect positive mean to avoid subtracting two CDFs near one.
        mass = ndtr((half - my) / sy) - ndtr((-half - my) / sy)
        return math.exp(-z*z/2) * mass / math.sqrt(2*math.pi)

    lo = max(-12., (-radius - mx) / sx)
    hi = min(12., (radius - mx) / sx)
    if lo >= hi:
        return None
    value, error = quad(integrand, lo, hi, epsabs=1e-15, epsrel=1e-9, points=[0.])
    if not math.isfinite(value) or error > 1e-9:
        raise ValueError("Integration failed")
    return min(1., value) if value >= 1e-12 else None
