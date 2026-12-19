"""Short-horizon, protected-object screening in SGP4 TEME coordinates."""
from datetime import datetime, timedelta

import numpy as np
from scipy.optimize import brentq
from sgp4.api import Satrec, jday
from sgp4.io import verify_checksum

STEP = 30
LIMIT_KM = 5
WINDOW = 6 * 3600
PROTECTED = (25544, 48274)


def candidates(relative):
    """Closest point of each relative chord. Allow 4 km for LEO curvature."""
    start = relative[:-1]
    delta = np.diff(relative, axis=0)
    dot = lambda a, b: np.einsum("ij,ij->i", a, b)
    fraction = np.clip(-dot(start, delta) / np.maximum(dot(delta, delta), 1e-30), 0, 1)
    closest = start + fraction[:, None] * delta
    return np.flatnonzero(dot(closest, closest) <= (LIMIT_KM + 4)**2)


def refine(primary, other, jd, fr, index):
    def state(t):
        a, x, v = primary.sgp4(jd, fr + t / 86400)
        b, y, w = other.sgp4(jd, fr + t / 86400)
        if a or b:
            raise ValueError("SGP4 error")
        return np.subtract(x, y), np.subtract(v, w)

    def rate(t):
        return np.dot(*state(t))

    lo, hi = index * STEP, (index + 1) * STEP
    if not rate(lo) < 0 <= rate(hi):
        return None
    t = brentq(rate, lo, hi, xtol=1e-5)
    r, v = state(t)
    if np.linalg.norm(r) <= LIMIT_KM:
        return t, float(np.linalg.norm(r)), float(np.linalg.norm(v))


def screen(orbits, generated_at):
    start = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
    jd, fr = jday(*start.timetuple()[:5], start.second + start.microsecond / 1e6)
    fractions = fr + np.arange(0, WINDOW + 1, STEP) / 86400
    days = np.full_like(fractions, jd)
    records = {}
    for o in orbits:
        try:
            a, b = o["line1"].rstrip(), o["line2"].rstrip()
            if (len(a) != 69 or len(b) != 69 or not a.startswith("1 ") or not b.startswith("2 ")
                    or a[2:7] != b[2:7] or not a[-1].isdigit() or not b[-1].isdigit()):
                continue
            verify_checksum(a, b)
            sat = Satrec.twoline2rv(a, b)
            age = jd + fr - sat.jdsatepoch - sat.jdsatepochF
            if (sat.satnum == int(o["norad_id"]) and -1 <= age <= 7
                    and o.get("status") != "decayed" and sat.altp * sat.radiusearthkm >= 80):
                records[sat.satnum] = sat
        except (KeyError, ValueError, TypeError, AttributeError):
            continue

    def track(sat):
        errors, positions, _ = sat.sgp4_array(days, fractions)
        if not errors.any() and np.isfinite(positions).all():
            return positions

    targets = {}
    for key in PROTECTED:
        if key in records:
            positions = track(records[key])
            if positions is not None:
                targets[key] = positions

    events = []
    checked = 0
    failures = 0
    for key, sat in records.items():
        if not targets:
            break
        positions = track(sat)
        if positions is None:
            continue
        checked += 1
        for target, reference in targets.items():
            if key == target or (key in targets and key < target):
                continue
            for i in candidates(positions - reference):
                try:
                    result = refine(records[target], sat, jd, fr, int(i))
                except (ValueError, RuntimeError):
                    failures += 1
                    continue
                if result:
                    t, distance, speed = result
                    events.append(dict(asset_id=str(target), counterpart_id=str(key),
                        tca_utc=(start + timedelta(seconds=t)).isoformat(timespec="milliseconds"),
                        miss_distance_km=distance, relative_speed_km_s=speed, poc=None))
    return sorted(events, key=lambda e: e["tca_utc"]), dict(
        targets=list(targets), checked=checked, excluded=len(orbits)-checked,
        refinement_errors=failures, limit_km=LIMIT_KM, step_s=STEP,
        end_utc=(start + timedelta(seconds=WINDOW)).isoformat(),
        method="SGP4 TEME", pc_status="missing_covariance_and_radius")
