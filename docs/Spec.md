# Spec — Assisi Wedding Lodging Directory

> **Source:** `JRN-Assisi-Directory-Spec-v2_0_0.md` (project library). The v2.0.0 file was not readable on this Mac. The text below was relayed from it on 2026-12-16 and is quoted as relayed.

## Event
| | |
|---|---|
| Couple | Megan & Christian |
| Venue | Castello di Petrata, 43.106638, 12.627128 (register; corrected 2026-12-27 from a point 0.9 km away) |
| Dates | 28–30 May 2027 |

## Fixed decisions
| Topic | Decision |
|---|---|
| Inventory denominator | The official Umbria licensed-lodging register, Comune di Assisi |
| Fora | The Fora layer sits on top of the register and never replaces it |
| Refresh | Daily at 06:00 ET |
| Guest label for benefits | "Untitled Journeys perks" |
| CTA | Fora intake link: `https://secure.foratravel.com/intake/untitled-journeys/6dkJXjZoEC?utm_campaign=assisi-wedding-2027` |
| Visibility | Unlisted and `noindex` until MIKKOH releases it |
| Filters at launch | Megan's picks, type, stars, drive time (≤10 / ≤20 / ≤30 min), historic centre, has perks |
| Amenity filters | Only once an amenity field is ≥ 80% filled |

## Acceptance criteria (v2.0.0)
| ID | Criterion | Data-layer status (v1.0.0) |
|---|---|---|
| AC1 | Property count equals the register count for Comune di Assisi on the build date | ✅ 442 = 442 (register snapshot 2026-12-16); `tests/test_pipeline.py` |
| AC2 | 100% of cards show a real photo with a stored source URL, or a labelled placeholder | ⚠️ 165/442 have photos with source URLs (`photos.csv`); the other 277 need the page's labelled placeholder |
| AC3 | Zero mentions of Fora or commission anywhere in the public build (automated grep) | ✅ for `data/public` (`src/validate.py`); the page build needs the same grep. **Conflict:** the CTA URL contains `foratravel.com`, see note 1 |
| AC4 | "Updated" timestamp ≤ 26 h old on any given morning | ⛔ depends on the daily refresh, which is not enabled (waiting for MIKKOH's "go") |
| AC5 | Every perk shows its conditions and verified date, none older than the refresh cadence | ⛔ the one recorded perk (Tenuta San Masseo) was verified 2026-11-13; it needs the daily Fora read |
| AC6 | Megan's 3 picks pinned and matching her wording (see below) | ✅ pinned (`couple_pick` on 4808, 4807, 15718); the wording is for the page layer |
| AC7 | Rendered desktop and mobile preview approved by MIKKOH before any URL is shared | ⏸ page layer, not built here |

### AC6 wording (verbatim)
Source: Megan's guest site (christian-and-megan.replit.app/guest), as copied into Asana task 1220321463049355. The page uses these strings exactly; `src/build_site.py` `MEGAN` holds them.

| Pick (guest name) | Register | Wording |
|---|---|---|
| Giotto Hotel & Spa | 4808 | "Giotto is located 600 feet from the Basilica of St. Francis of Assisi, with a pool, spa, and wellness center plus a restaurant on site with views of Assisi's rooftops." |
| Hotel Fontebella | 4807 | "Hotel Fontebella is an iconic structure built into Assisi's hills inside a centuries-old palace with a rose garden, rooftop restaurant, and views over the Umbrian Valley." |
| Case Brizi B&B | 15718 | "Case Brizi is a charming B&B with self-catering apartments in the medieval heart of Assisi, just off the main square, a short walk up the road from Giotto and Fontebella." |

## Notes
1. **AC3 vs the CTA.** The intake URL's domain contains "foratravel". A literal grep of the rendered page will flag it. MIKKOH should choose one of:
   - Scope the AC3 grep to visible text, and allow-list the CTA `href`.
   - Route the CTA through an Untitled Journeys redirect.
2. **Drive-time filters** use `osrm_drive_min`. Fall back to `est_drive_min_straight` only where there is no route, and label it as an estimate.
3. **"Has perks"** comes from `data/private/fora_layer.csv`. The page build has to join it at render time, so it never lands in `data/public`.
