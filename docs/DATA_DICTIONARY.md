# Data dictionary

Freshness:
- **register:** `register_snapshot` date (the date the raw file was downloaded).
- **OSRM:** `routed_at`.
- **Photos:** `fetched_at`.
- **Fora:** `fora_capture_date` / `uj_perks_verified_on`.

## data/public/inventory.csv (one row per licensed property, key `register_id`)
| Column | Source | Notes |
|---|---|---|
| register_id | register `ID` | primary key, unique, numeric |
| cir | register `CIR` | regional identification code |
| name | register `DENOMINAZIONE` | as registered (often includes the operator's name) |
| type | register `TIPOLOGIA` | Albergo, Bed & Breakfast, Agriturismo, … |
| stars | register `CATEGORIA` | stelle (hotels), girasoli (agriturismi), or the type name |
| address | register `INDIRIZZO`+`FRAZIONE`+`CAP` | |
| frazione | register `FRAZIONE` | hamlet; blank = main town |
| phone | register `TELEFONO` | business line declared to the region |
| official_website | register `WEB` | normalised to https://; operator-declared, not re-verified |
| website_source | derived | `register WEB (operator-declared)` or `none: …` reason |
| lat, lng | register `COORDY`/`COORDX`; Nominatim fallback | |
| geo_source | derived | `register COORDX/COORDY`, `nominatim`, or `none: …` |
| km_to_venue_straight | computed | haversine km to the venue |
| est_drive_min_straight | computed | km × 1.35 ÷ 45 km/h. Underestimates: median OSRM/estimate ratio is 1.9 |
| osrm_drive_km, osrm_drive_min | `routes.csv` (OSRM demo server) | free-flow car route to the venue; no traffic or parking. Rows routed before 2026-12-27 end 0.9 km from the venue and need `src/route_times.py` run again |
| route_source | derived | `OSRM demo <date>` or `none: …` |
| historic_centre | computed | Y if ≤ 0.85 km from 43.0715, 12.6125 and no frazione. A radius, not the walls; check edge cases |
| priority_tier | computed | A = Albergo / Albergo diffuso / B&B / Agriturismo, with a website, routed (else estimated) drive ≤ 20 min; B = rest |
| same_site_group | computed | `SITE-<min id>` when several licences share street+number+phone. Rows are kept, because each is a separate legal unit |
| couple_pick | curated (2026-12-16) | Y for 4808 Giotto Hotel & Spa, 4807 Hotel Fontebella, 15718 Case Brizi B&B |
| photo_count | `photos.csv` | |
| beds, units | register `TOTALE_LETTI`, `TOTALE_UNITA` | |
| register_snapshot | raw filename date | |

## data/public/routes.csv
`register_id, osrm_drive_km, osrm_drive_min, osrm_snap_m (metres from the point to the nearest road), route_note, routed_at`

## data/public/photos.csv
**Not used by the guest page since 2026-12-30**, with `photo_cover.csv` and `photos_status.csv`: these are hotel-website photos. The page reads `content/photos.csv`.

`register_id, file (assets/photos/…), page_url (official page it came from), image_url, width, height, sha256, fetched_at`

Only images at least 800 px wide are kept. The browser retry accepts 600 px or more, for hotels and B&Bs only.

## data/public/photo_cover.csv
`register_id, file, reason, chosen_on`. A manual choice of which manifest photo leads a property's card (default: manifest order). `file` must exist in `photos.csv` (checked by `validate.py`). Source: visual review by Untitled Journeys of the property's own photos.

## data/public/photos_status.csv
`register_id, website, status`. The status is one of:
- ok
- no image
- skipped: SSL certificate error
- skipped: domain does not resolve
- robots.txt disallows
- an error message

## content/ (committed, shown to guests)
`wording.md` holds the page text: a `## label` line, then the text. See `content/README.md`.

| File | Columns / content |
|---|---|
| rates.csv | register_id, place (for reading only), channel (`us`, or the name of the other site), room, nights (2 = 28 to 30 May, 4 = 27 to 31 May), currency, nightly, total, tax_basis (`total_incl`: nightly before taxes, total with taxes and fees; `all_incl`: nightly is the total divided by nights; `not_stated`; `local_extra`), refundable (Y/N/blank = not stated), package (Y = transport must be part of the trip), includes (meals or WiFi in the rate; these are not perks), checked_on, source |
| no_rates.csv | register_id, place (for reading only), nights, checked_on, source. A check that found no price. It takes older prices for the same stay off the page |
| comparisons.csv | register_id, place (for reading only), room, nights, our_total, platform, their_total, refundable, package, note, checked_on, source. Same room, dates and cancellation terms only. The page works out the percentage |
| bookable.csv | register_id, place (for reading only), checked_on, source. **The page lists only these places** (Mikkoh, 2026-12-27). Without the file the page lists nothing. `inventory.csv` keeps the full register for matching |
| scoring.csv | key (fixed: drive, price, rating, centre, perks, breakfast, couple), label, points (whole numbers, add up to 100), how (what guests read). Source: Claude's proposal, 2026-12-27, for Mikkoh to adjust. Rank, score and points per measure are worked out in `src/build_site.py` from `m`, `rates.csv`, the register rating, the centre flag, `perks.csv` and the couple's picks; nothing is entered by hand |
| google_map.txt | Optional ID of a shared Google My Maps map. Blank means the map shows the venue, then one place and its route |
| aliases.csv | register_id, place (for reading only), alias, checked_on, source. Another name the same place is listed under, matched by address or website. Searchable, and shown as "Also listed as" |
| couple_only.csv | register_id, place (for reading only), checked_on, source. Places on the couple's site that we can't confirm booking for. Listed with "Ask us about it" (Mikkoh, 2026-12-29: no lodging option is left out) |
| photos.csv | register_id, place (for reading only), file (in `site/photos/`), alt, checked_on, source. Row order is gallery order; the first row leads the card. Booking platform photos only (Mikkoh, 2026-12-26). `<id>-cover.jpg` is a smaller copy of the first photo |
| perks.csv | register_id, place (for reading only), perk, conditions, checked_on, source |

## data/private/ (git-ignored)
| File | Columns / content |
|---|---|
| fora_layer.csv | register_id, name, fora_listing_ids (ASSISI-NNN), fora_portal_ids (portal UUIDs), fora_match_method (`auto:domain`, `auto:name+street`, `auto:name`, `manual`), uj_perks, uj_perks_verified_on, uj_perks_note, fora_capture_date |
| supplier_links.csv | Supplier profile links for Mikkoh only. Never read by the build, never on the page |
| review_decisions.csv | fora_id, decision (matched/open), register_id, related_register_ids, decided_on, evidence |
| review_queue.csv | Fora listings still unresolved, with reason and candidates |
| snapshots/fora_YYYY-MM-DD.json, `_diff.json`, status.json | daily read-only portal snapshots (once enabled) |

## raw/ (git-ignored, read-only)
`SOURCES.csv` lists every file with its SHA-256 and source path or URL. That covers:
- the Umbria register (`;`-separated, decimal comma)
- the tourist-rental list (counted only)
- the 2026-11-13 Fora capture
- Fora_Wedding_Notion_v3
- the 11-property shortlist

## data/public/link_overrides.csv
`register_id, action, url, reason, checked_on`. Corrections to the website a guest sees. `hide` removes the link (dead domain, hijacked site, placeholder); `replace` shows `url` instead. The register's own value in `inventory.csv` is left unchanged. The 25 "did not resolve" rows come from the 2026-12-16 photo pass (`photos_status.csv`); the others were read by hand on the date shown.

### No direct booking on the page
`SHOW_DIRECT = False` in `src/build_site.py` keeps property websites, phone numbers and prices on a hotel's own site off the page. The data stays in the files; set it to `True` to bring them back.

### Commission never reaches the page
`rates.csv` and `comparisons.csv` accept only the columns above, so a commission or payout column stops the build. `guard()` in `src/build_site.py` then checks the finished page for commission, payout, percentage ranges and Fora's name, and stops the build if it finds one. Do not use the "USD / night (est.)" column of the lodging sheet for our own rates: it is worked out after payout.
