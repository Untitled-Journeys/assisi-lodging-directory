#!/usr/bin/env python3
"""Routed drive distance/time from each property to Castello di Petrata (OSRM).

Uses the public OSRM demo server's table service (one request per batch of 80 origins,
2 s between requests). Writes data/public/routes.csv. Re-running refreshes every row.
The demo server is best-effort with no SLA. Its times are free-flow car times, so they
do not include traffic or parking.
"""
import csv, json, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENUE = (43.106638, 12.627128)  # Castello di Petrata: register COORDX/COORDY, same spot Google Maps shows (checked 2026-12-27)
OSRM = "https://router.project-osrm.org/table/v1/driving/"
BATCH = 80
UA = "assisi-lodging-directory/1.0 (internal research script)"


def main():
    inv = [r for r in csv.DictReader(open(ROOT / "data/public/inventory.csv")) if r["lat"] and r["lng"]]
    out, now = [], datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for i in range(0, len(inv), BATCH):
        chunk = inv[i:i + BATCH]
        coords = [f"{VENUE[1]},{VENUE[0]}"] + [f"{float(r['lng']):.6f},{float(r['lat']):.6f}" for r in chunk]
        url = (OSRM + ";".join(coords) + "?sources=" + ";".join(str(k) for k in range(1, len(coords)))
               + "&destinations=0&annotations=duration,distance")
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        for attempt in range(3):
            try:
                d = json.load(urllib.request.urlopen(req, timeout=60)); break
            except Exception as e:
                print("retry", i, e, file=sys.stderr); time.sleep(5 * (attempt + 1)); d = None
        for k, r in enumerate(chunk):
            dur = d and d.get("code") == "Ok" and d["durations"][k][0]
            dist = d and d.get("code") == "Ok" and d["distances"][k][0]
            snap = d and d.get("code") == "Ok" and d["sources"][k].get("distance")
            out.append({"register_id": r["register_id"],
                        "osrm_drive_km": f"{dist / 1000:.1f}" if dist else "",
                        "osrm_drive_min": str(round(dur / 60)) if dur else "",
                        "osrm_snap_m": f"{snap:.0f}" if snap else "",
                        "route_note": "" if dur else "OSRM returned no route",
                        "routed_at": now})
        time.sleep(2)
    with open(ROOT / "data/public/routes.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
    print(len(out), "routes;", sum(1 for o in out if o["osrm_drive_min"]), "with time")


if __name__ == "__main__":
    main()
