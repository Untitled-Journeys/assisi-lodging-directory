#!/usr/bin/env python3
"""Print coverage numbers for REPORT.md (public data; Fora-layer counts only if data/private exists)."""
import collections, csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    inv = list(csv.DictReader(open(ROOT / "data/public/inventory.csv")))
    n = len(inv)
    pct = lambda k: f"{k} ({k / n:.1%})"
    has = lambda f: sum(1 for r in inv if r[f])
    photos = sum(1 for r in inv if int(r["photo_count"]) > 0)
    web = has("official_website")
    print(f"properties: {n}")
    print(f"website: {pct(web)}")
    print(f"geocoded: {pct(has('lat'))}")
    print(f"osrm routed: {pct(has('osrm_drive_min'))}")
    print(f"photo >=1: {pct(photos)} | of sites with website: {photos / max(1, web):.1%} | photos total: "
          f"{sum(int(r['photo_count']) for r in inv)}")
    a = [r for r in inv if r["priority_tier"] == "A"]
    print(f"tier A: {len(a)} | tier A with photo: {sum(1 for r in a if int(r['photo_count']) > 0)}")
    print(f"historic_centre Y: {sum(1 for r in inv if r['historic_centre'] == 'Y')}")
    print(f"same_site_groups: {len({r['same_site_group'] for r in inv if r['same_site_group']})}")
    st = list(csv.DictReader(open(ROOT / "data/public/photos_status.csv")))
    print("photo status:", collections.Counter(s["status"].split(" (")[0].split(":")[0] if not s["status"].startswith("ok") else "ok" for s in st).most_common())
    priv = ROOT / "data/private/fora_layer.csv"
    if priv.exists():
        f = list(csv.DictReader(open(priv)))
        q = list(csv.DictReader(open(ROOT / "data/private/review_queue.csv")))
        listings = sum(len(r["fora_listing_ids"].split(";")) for r in f)
        print(f"fora: {listings}/49 listings matched on {len(f)} properties; open review: {len(q)}; "
              f"perks: {sum(1 for r in f if r['uj_perks'])}")


if __name__ == "__main__":
    main()
