"""Build a smaller browser catalog and a cheap update indicator."""
import json


def publish(report, folder):
    def write(name, data):
        (folder / name).write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False,
                                               allow_nan=False), encoding="utf-8")

    fields = ("asset_id", "name", "category", "group", "is_prc", "status", "line1", "line2")
    rows = []
    buckets = [dict(details={}, asset_pricing=[], generated_at=report["generated_at"]) for _ in range(16)]

    def bucket(asset_id):
        return buckets[sum(map(ord, str(asset_id))) % len(buckets)]

    for o in report["orbits"]:
        row = {k: o[k] for k in fields if k in o}
        if not row.get("line1"):
            row.update({k: o.get(k) for k in ("lat", "lng", "alt")})
        rows.append(row)
        bucket(o["asset_id"])["details"][o["asset_id"]] = {k: o[k] for k in (
            "orbit_risk", "pc_after", "claim_int", "premium_rate", "reserve") if k in o}
    stamp = report["generated_at"]
    write("catalog.json", dict(generated_at=stamp, orbits=rows,
          screening=report["hud_data"].get("screening"), high_risk_events=report["high_risk_events"]))
    for price in report["asset_pricing"]:
        bucket(price["asset_id"])["asset_pricing"].append(price)
    (folder / "pricing").mkdir(exist_ok=True)
    for i, data in enumerate(buckets):
        write(f"pricing/{i}.json", data)
    write("version.json", dict(generated_at=stamp))
