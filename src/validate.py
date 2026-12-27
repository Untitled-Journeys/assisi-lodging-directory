#!/usr/bin/env python3
"""Validate data/public. Exit 1 on any error.

Checks: schema, required fields, unique IDs, value domains, provenance columns,
photo manifest (source URLs present; files exist when assets/photos is present),
and the privacy boundary (no Fora/commission/advisor strings anywhere in data/public).

Usage: python3 -I src/validate.py [project_root]
"""
import csv, re, sys
from pathlib import Path

PUBLIC_COLS = ["register_id", "cir", "name", "type", "stars", "address", "frazione", "phone", "official_website", "website_source",
               "lat", "lng", "geo_source", "km_to_venue_straight", "est_drive_min_straight", "osrm_drive_km", "osrm_drive_min",
               "route_source", "historic_centre", "priority_tier", "same_site_group", "couple_pick", "photo_count",
               "beds", "units", "register_snapshot"]
PHOTO_COLS = ["register_id", "file", "page_url", "image_url", "width", "height", "sha256", "fetched_at"]
FORBIDDEN = re.compile(r"\bfora\b|fora\.travel|commission|advisor portal|\bperks?\b", re.I)
PRIVATE = re.compile(r"\bfora\b|fora\.travel|commission|pay-?out|\badvisor|\bvia portal|net rate", re.I)
BBOX = (42.95, 43.25, 12.45, 12.80)  # generous box around Comune di Assisi


def validate(root):
    root = Path(root)
    pub = root / "data/public"
    errs = []
    e = errs.append

    inv_p = pub / "inventory.csv"
    rows = list(csv.DictReader(open(inv_p, encoding="utf-8")))
    cols = list(rows[0].keys()) if rows else []
    if cols != PUBLIC_COLS:
        e(f"inventory.csv columns differ from schema: {set(cols) ^ set(PUBLIC_COLS)}")
    ids = [r["register_id"] for r in rows]
    if len(ids) != len(set(ids)):
        e("inventory.csv: duplicate register_id")
    for r in rows:
        rid = r.get("register_id", "?")
        if not re.fullmatch(r"\d+", rid or ""):
            e(f"{rid}: register_id not numeric")
        for k in ("name", "type", "address", "register_snapshot", "website_source", "geo_source", "route_source"):
            if not (r.get(k) or "").strip():
                e(f"{rid}: required field {k} empty")
        if r.get("official_website"):
            if not r["official_website"].startswith("http"):
                e(f"{rid}: official_website not a URL")
        elif not r.get("website_source", "").startswith("none"):
            e(f"{rid}: blank website without 'none:' reason")
        if r.get("lat"):
            lat, lng = float(r["lat"]), float(r["lng"])
            if not (BBOX[0] <= lat <= BBOX[1] and BBOX[2] <= lng <= BBOX[3]):
                e(f"{rid}: coordinates outside Assisi box")
        elif not r.get("geo_source", "").startswith("none"):
            e(f"{rid}: blank coordinates without 'none:' reason")
        if r.get("osrm_drive_min") and not r["osrm_drive_min"].isdigit():
            e(f"{rid}: osrm_drive_min not an integer")
        if not r.get("osrm_drive_min") and not r.get("route_source", "").startswith(("none", "OSRM returned")):
            e(f"{rid}: blank route without reason")
        if r.get("priority_tier") not in ("A", "B"):
            e(f"{rid}: priority_tier must be A or B")
        if r.get("historic_centre") not in ("Y", "N", ""):
            e(f"{rid}: historic_centre must be Y/N/blank")
        if r.get("couple_pick") not in ("Y", ""):
            e(f"{rid}: couple_pick must be Y/blank")
    if sum(1 for r in rows if r.get("couple_pick") == "Y") != 3:
        e("expected exactly 3 couple picks")

    photos_p = pub / "photos.csv"
    if photos_p.exists():
        prow = list(csv.DictReader(open(photos_p, encoding="utf-8")))
        if prow and list(prow[0].keys()) != PHOTO_COLS:
            e("photos.csv columns differ from schema")
        assets = (root / "assets/photos").exists()
        idset = set(ids)
        counts = {}
        for p in prow:
            counts[p["register_id"]] = counts.get(p["register_id"], 0) + 1
            if p["register_id"] not in idset:
                e(f"photo {p['file']}: unknown register_id")
            for k in ("page_url", "image_url"):
                if not p.get(k, "").startswith("http"):
                    e(f"photo {p['file']}: missing {k}")
            if not p.get("width", "").isdigit() or int(p["width"]) < 600:
                e(f"photo {p['file']}: width < 600")
            if assets and not (root / p["file"]).exists():
                e(f"photo {p['file']}: file missing")
        for r in rows:
            if int(r.get("photo_count") or 0) != counts.get(r["register_id"], 0):
                e(f"{r['register_id']}: photo_count {r.get('photo_count')} != manifest {counts.get(r['register_id'], 0)}")

    cover_p = pub / "photo_cover.csv"
    if cover_p.exists() and photos_p.exists():
        files = {(p["register_id"], p["file"]) for p in csv.DictReader(open(photos_p, encoding="utf-8"))}
        for c in csv.DictReader(open(cover_p, encoding="utf-8")):
            if (c["register_id"], c["file"]) not in files:
                e(f"photo_cover: {c['register_id']} {c['file']} not in photos.csv")
            if not (c.get("reason") or "").strip():
                e(f"photo_cover: {c['register_id']} has no reason")

    links_p = pub / "link_overrides.csv"
    if links_p.exists():
        seen = set()
        for o in csv.DictReader(open(links_p, encoding="utf-8")):
            rid = o["register_id"]
            if rid not in ids or rid in seen:
                e(f"link_overrides: {rid} unknown or repeated")
            seen.add(rid)
            if o["action"] not in ("hide", "replace") or (o["action"] == "replace") != o["url"].startswith("https://"):
                e(f"link_overrides: {rid} needs action hide (no url) or replace (https url)")
            if not o["reason"].strip() or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", o["checked_on"]):
                e(f"link_overrides: {rid} needs a reason and a date")

    for f in sorted(pub.rglob("*")):
        if f.is_file() and f.suffix in (".csv", ".json", ".md", ".txt"):
            for n, line in enumerate(open(f, encoding="utf-8", errors="ignore"), 1):
                m = FORBIDDEN.search(line)
                if m:
                    e(f"privacy: '{m.group(0)}' in {f.relative_to(root)}:{n}")
                    break
    # content/ is on a page guests open. It may say "perks", never the supplier network, its links or our pay.
    for f in sorted((root / "content").glob("*")):
        for n, line in enumerate(open(f, encoding="utf-8", errors="ignore"), 1):
            m = PRIVATE.search(line)
            if m:
                e(f"privacy: '{m.group(0)}' in {f.relative_to(root)}:{n}")
    return errs


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    errs = validate(root)
    for x in errs[:50]:
        print("ERROR", x)
    print(f"{len(errs)} error(s)" if errs else "OK: data/public and content valid")
    sys.exit(1 if errs else 0)
