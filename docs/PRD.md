# PRD — Assisi Lodging Directory data layer (v1.0.0)

## Problem
Wedding guests need somewhere to stay near Castello di Petrata. Until now the options were a hand-picked shortlist (11) and a Fora portal capture (49). Neither shows the full licensed supply, and neither keeps itself current.

## Users
| User | Need |
|---|---|
| Guests | A trustworthy list of real, licensed places near the venue, with photos, drive times and a way to book through Untitled Journeys |
| MIKKOH (operator) | One source of truth to filter, curate and quote from. Fora status and perks stay visible to him only |
| Couple | Their picks highlighted |

## Scope v1.0.0
- Inventory of every licensed Assisi lodging from the regional register: name, type, class, address, website, coordinates.
- Straight-line drive estimate, plus routed drive time (OSRM) to the venue.
- Private Fora layer: listing match, manual decisions with evidence, Untitled Journeys perks with verification date.
- Official-site photos with provenance.
- Priority tier to focus manual curation:
  - **A:** hotel, B&B or agriturismo with a website, within 20 minutes' drive.
  - **B:** everything else.
- Quality gates: validator, tests, CI workflow, privacy guard.
- Daily read-only Fora refresh (script and job staged; first run needs MIKKOH's sign-in).

## Out of scope
- The guest-facing page, its CTA and its noindex settings.
- Booking, quotes and availability.
- Publishing photos.
- The 318 tourist rentals (locazioni turistiche), which have no names or websites in the open data.

## Success metrics
- Geocoded at least 99%. Routed at least 99%.
- Every Fora listing either matched or queued with a reason.
- Tier A photo coverage tracked in REPORT.md, so manual work goes there first.
- No privacy-guard failures in `data/public/`.

## Risks
| Risk | Mitigation |
|---|---|
| Fora prohibits bots; account could be flagged | Read-only, throttled, runs only after MIKKOH's explicit "go" |
| Register websites are self-declared and may be stale | `website_source` column; dead domains logged in `photos_status.csv` |
| Photo copyright | Kept out of git and internal; rights to be cleared before publishing |
| OSRM demo server has no SLA | Results cached in `routes.csv` with a date; straight-line estimate kept alongside |
