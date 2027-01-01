#!/usr/bin/env python3
"""Build the Assisi lodging inventory from the Umbria register, with a private Fora layer on top.

Inputs (raw/ is read-only, never modified):
  raw/dati_strutture_ricettive_<date>.csv                Umbria licensed-lodging register (denominator)
  raw/fora_portal_capture_2026-11-13_Catalogue_Private.csv  49 Fora portal listings (private)
  data/private/review_decisions.csv                      manual match decisions with evidence (private)
  data/public/routes.csv                                 OSRM routed drive times (optional)
  data/public/photos.csv                                 photo manifest (optional)
  data/public/nominatim_cache.json                       geocode cache

Outputs:
  data/public/inventory.csv     register-derived fields only. No Fora data, perks or commission.
  data/private/fora_layer.csv   Fora listing IDs, match method, perks, keyed by register_id
  data/private/review_queue.csv Fora listings still unresolved

Rule: never invent a value. A blank carries its reason in the matching *_note / *_source column.
"""
import csv, json, math, re, sys, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW, PUB, PRIV = ROOT / "raw", ROOT / "data/public", ROOT / "data/private"
VENUE = (43.106638, 12.627128)  # Castello di Petrata: register COORDX/COORDY, same spot Google Maps shows (checked 2026-12-27)
CENTRE = (43.0715, 12.6125)               # approx. middle of the walled town
CENTRE_RADIUS_KM = 0.85                   # approximation, see docs/DATA_DICTIONARY.md
ROAD_FACTOR, AVG_KMH = 1.35, 45.0         # straight-line drive estimate
TIER_A_TYPES = {"Albergo", "Albergo diffuso", "Bed & Breakfast", "Agriturismo"}
TIER_A_MAX_MIN = 20
# Couple's picks resolved by name on 2026-12-16. 9163 GIOTTO LUXURY COUNTRY HOUSE is a different property.
COUPLE_PICK_IDS = {"4808": "Giotto Hotel & Spa", "4807": "Hotel Fontebella", "15718": "Case Brizi B&B"}
ALIAS_GROUPS = {"IDENTITY_LE_SILVE": "Le Silve x3", "IDENTITY_GIOTTO": "Giotto x2", "IDENTITY_VALLE": "Valle x2"}
STOP = set("hotel albergo assisi di del della dei delle la le il lo i gli b b&b bb and e & agriturismo relais residenza "
           "country house spa resort boutique casa case srl snc sas s r l camere affittacamere".split())

PUBLIC_COLS = ["register_id", "cir", "name", "type", "stars", "address", "frazione", "phone", "official_website", "website_source",
               "lat", "lng", "geo_source", "km_to_venue_straight", "est_drive_min_straight", "osrm_drive_km", "osrm_drive_min",
               "route_source", "historic_centre", "priority_tier", "same_site_group", "couple_pick", "photo_count",
               "beds", "units", "register_snapshot"]
PRIVATE_COLS = ["register_id", "name", "fora_listing_ids", "fora_portal_ids", "fora_match_method", "uj_perks",
                "uj_perks_verified_on", "uj_perks_note", "fora_capture_date"]


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s).strip()


def tokens(s):
    return {t for t in norm(s).split() if t not in STOP and len(t) > 1}


def domain(u):
    u = (u or "").strip()
    if not u or u in {"-", "."}:
        return ""
    if not re.match(r"^https?://", u):
        u = "http://" + u
    d = urllib.parse.urlparse(u).netloc.lower()
    return d[4:] if d.startswith("www.") else d


def street(addr):
    a = norm(addr)
    m = re.search(r"\b(via|viale|vle|v le|piazza|p za|piazzetta|vicolo|corso|largo|vocabolo|voc|localita|loc|strada|frazione)\s+([a-z ]+?)\s*(\d+)?\b", a)
    if not m:
        return set(), ""
    return {t for t in m.group(2).split() if t not in STOP and len(t) > 2}, (m.group(3) or "")


def hav(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(x))


def fnum(s):
    try:
        return float((s or "").replace(",", ".").strip())
    except ValueError:
        return None


def nominatim(q, cache):
    if q in cache:
        return cache[q]
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "json", "limit": 1, "countrycodes": "it"})
    req = urllib.request.Request(url, headers={"User-Agent": "assisi-lodging-directory/1.0 (internal research script)"})
    time.sleep(1.1)  # Nominatim policy: <= 1 request/second
    try:
        res = json.load(urllib.request.urlopen(req, timeout=30))
        cache[q] = [float(res[0]["lat"]), float(res[0]["lon"])] if res else None
    except Exception as e:
        cache[q] = None
        print("nominatim error", q, e, file=sys.stderr)
    return cache[q]


def read_csv(p, **kw):
    enc = kw.pop("encoding", "utf-8-sig")
    return list(csv.DictReader(open(p, encoding=enc), **kw)) if Path(p).exists() else []


def write_csv(p, cols, rows):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)


def auto_match(fora, R):
    matches, review = {}, []
    for f in fora:
        ft, fd = tokens(f["name"]), domain(f["website_claim"])
        fst, fno = street(f["portal_address_claim"])
        cands = []
        for rid, r in R.items():
            ns = len(ft & r["_tok"]) / max(1, len(ft | r["_tok"])) if ft else 0.0
            dm = bool(fd and r["_dom"] and (fd == r["_dom"] or fd.split(".")[0] == r["_dom"].split(".")[0]))
            sm = bool(fst and (fst & r["_st"]))
            nm = bool(sm and fno and fno == r["_no"])
            score = ns + (1.0 if dm else 0) + (0.4 if sm else 0) + (0.2 if nm else 0)
            if score >= 0.5:
                cands.append((round(score, 3), rid, ns, dm, sm, nm))
        cands.sort(reverse=True)
        top, second = (cands[0] if cands else None), (cands[1] if len(cands) > 1 else None)
        strong = top and (top[3] or (top[2] >= 0.5 and top[4]) or top[2] >= 0.99)
        clear = top and (not second or top[0] - second[0] >= 0.3)
        if strong and clear:
            matches[f["id"]] = (top[1], "auto:domain" if top[3] else "auto:name+street" if top[4] else "auto:name")
        else:
            review.append({"fora_id": f["id"], "fora_name": f["name"], "fora_address": f["portal_address_claim"],
                           "fora_website": f["website_claim"], "alias_group": ALIAS_GROUPS.get(f["identity_review_group"], ""),
                           "reason": "no register candidate" if not top else ("ambiguous: top candidates within 0.3" if not clear else "weak evidence"),
                           "candidates": "; ".join(f"{c[1]}={R[c[1]]['DENOMINAZIONE']} ({R[c[1]]['INDIRIZZO'].strip()}) s={c[0]}" for c in cands[:3])})
    return matches, review


def main():
    reg_file = sorted(RAW.glob("dati_strutture_ricettive_*.csv"))[-1]
    reg_date = reg_file.stem.rsplit("_", 1)[-1]
    reg = [r for r in read_csv(reg_file, encoding="latin-1", delimiter=";") if r["COMUNE"].strip().upper() == "ASSISI"]
    fora_file = RAW / "fora_portal_capture_2026-11-13_Catalogue_Private.csv"
    fora = read_csv(fora_file)
    decisions = {d["fora_id"]: d for d in read_csv(PRIV / "review_decisions.csv")}
    routes = {r["register_id"]: r for r in read_csv(PUB / "routes.csv")}
    photos = {}
    for p in read_csv(PUB / "photos.csv"):
        photos[p["register_id"]] = photos.get(p["register_id"], 0) + 1
    cache_f = PUB / "nominatim_cache.json"
    cache = json.loads(cache_f.read_text()) if cache_f.exists() else {}

    R = {}
    for r in reg:
        rid = r["ID"].strip()
        if rid in R:
            sys.exit(f"duplicate register ID {rid}")
        R[rid] = r
        r["_tok"], r["_dom"] = tokens(r["DENOMINAZIONE"]), domain(r["WEB"])
        r["_st"], r["_no"] = street(r["INDIRIZZO"])

    matches, review = auto_match(fora, R)
    # manual decisions override auto-matching; open decisions stay in the queue with their evidence
    for fid, d in decisions.items():
        if d["decision"] == "matched":
            if d["register_id"] not in R:
                sys.exit(f"review_decisions: {fid} -> unknown register_id {d['register_id']}")
            matches[fid] = (d["register_id"], "manual")
    review = [q for q in review if q["fora_id"] not in matches]
    for q in review:
        if q["fora_id"] in decisions:
            q["reason"] = "open after review: " + decisions[q["fora_id"]]["evidence"]
    by_reg = {}
    for fid, (rid, how) in matches.items():
        by_reg.setdefault(rid, []).append((fid, how))

    # same-site groups: separate licences at the same street+number with the same phone (not deleted: each is a legal unit)
    site = {}
    for rid, r in R.items():
        st, no = r["_st"], r["_no"]
        ph = re.sub(r"\D", "", r["TELEFONO"])
        if st and no and ph:
            site.setdefault((" ".join(sorted(st)), no, ph), []).append(rid)
    site_of = {}
    for k, ids in site.items():
        if len(ids) > 1:
            g = "SITE-" + min(ids, key=int)
            for i in ids:
                site_of[i] = g

    fmap = {f["id"]: f for f in fora}
    pub, priv = [], []
    for rid, r in R.items():
        row = {"register_id": rid, "cir": r["CIR"].strip(), "name": r["DENOMINAZIONE"].strip(), "type": r["TIPOLOGIA"].strip(),
               "stars": r["CATEGORIA"].strip(), "frazione": r["FRAZIONE"].strip(), "phone": r["TELEFONO"].strip()}
        row["address"] = ", ".join(x for x in [r["INDIRIZZO"].strip(), r["FRAZIONE"].strip(), r["CAP"].strip() + " Assisi (PG)"] if x)
        w = r["WEB"].strip()
        row["official_website"] = ("https://" + w if not w.startswith("http") else w) if w not in {"", "-", "."} else ""
        row["website_source"] = "register WEB (operator-declared)" if row["official_website"] else "none: register WEB empty"
        lat, lng, src = fnum(r["COORDY"]), fnum(r["COORDX"]), "register COORDX/COORDY"
        if lat is None or lng is None or hav((lat, lng), CENTRE) > 20:
            g = nominatim(f"{r['INDIRIZZO']}, {r['CAP']} Assisi, Italy", cache)
            lat, lng, src = (g[0], g[1], "nominatim") if g else (None, None, "none: register coords blank/out of range; Nominatim no result")
        row["lat"], row["lng"], row["geo_source"] = (f"{lat:.6f}", f"{lng:.6f}", src) if lat is not None else ("", "", src)
        if lat is not None:
            km = hav((lat, lng), VENUE)
            row["km_to_venue_straight"] = f"{km:.1f}"
            row["est_drive_min_straight"] = str(round(km * ROAD_FACTOR / AVG_KMH * 60))
            row["historic_centre"] = "Y" if hav((lat, lng), CENTRE) <= CENTRE_RADIUS_KM and not r["FRAZIONE"].strip() else "N"
        rt = routes.get(rid, {})
        row["osrm_drive_km"], row["osrm_drive_min"] = rt.get("osrm_drive_km", ""), rt.get("osrm_drive_min", "")
        row["route_source"] = (f"OSRM demo {rt['routed_at'][:10]}" if row["osrm_drive_min"] else
                               (rt.get("route_note") or "none: not routed") if lat is not None else "none: no coordinates")
        mins = row["osrm_drive_min"] or row.get("est_drive_min_straight", "")
        row["priority_tier"] = "A" if (row["type"] in TIER_A_TYPES and row["official_website"] and mins and int(mins) <= TIER_A_MAX_MIN) else "B"
        row["same_site_group"] = site_of.get(rid, "")
        row["couple_pick"] = "Y" if rid in COUPLE_PICK_IDS else ""
        row["photo_count"] = str(photos.get(rid, 0))
        row["beds"], row["units"], row["register_snapshot"] = r["TOTALE_LETTI"].strip(), r["TOTALE_UNITA"].strip(), reg_date
        pub.append(row)

        fl = by_reg.get(rid, [])
        if fl:
            perks, ver = [], []
            for fid, _ in fl:
                f = fmap[fid]
                if f["benefit_status"] != "none_verified" and f["benefits"].strip():
                    perks.append(f"{fid}: {f['benefits'].strip()} [{f['benefit_status']}]"); ver.append(f["checked_date"])
            priv.append({"register_id": rid, "name": row["name"],
                         "fora_listing_ids": ";".join(sorted(x[0] for x in fl)),
                         "fora_portal_ids": ";".join(sorted(fmap[x[0]]["portal_id"] for x in fl)),
                         "fora_match_method": ";".join(sorted({x[1] for x in fl})),
                         "uj_perks": " | ".join(perks), "uj_perks_verified_on": ";".join(sorted(set(ver))),
                         "uj_perks_note": "" if perks else "capture shows none verified",
                         "fora_capture_date": ";".join(sorted({fmap[x[0]]["checked_date"] for x in fl}))})

    pub.sort(key=lambda x: (x["osrm_drive_min"] == "" and x.get("km_to_venue_straight", "") == "",
                            float(x["osrm_drive_min"] or 0) if x["osrm_drive_min"] else float(x.get("km_to_venue_straight") or 999), x["register_id"]))
    write_csv(PUB / "inventory.csv", PUBLIC_COLS, pub)
    write_csv(PRIV / "fora_layer.csv", PRIVATE_COLS, sorted(priv, key=lambda x: int(x["register_id"])))
    write_csv(PRIV / "review_queue.csv", ["fora_id", "fora_name", "fora_address", "fora_website", "alias_group", "reason", "candidates"],
              sorted(review, key=lambda x: x["fora_id"]))
    cache_f.write_text(json.dumps(cache, indent=1, sort_keys=True))
    print(json.dumps({"rows": len(pub), "fora_listings_matched": len(matches), "fora_listings": len(fora),
                      "properties_with_fora": len(priv), "review_open": len(review),
                      "tier_A": sum(1 for p in pub if p["priority_tier"] == "A"),
                      "same_site_groups": len(set(site_of.values())), "couple_picks": sum(1 for p in pub if p["couple_pick"])}, indent=1))


if __name__ == "__main__":
    main()
