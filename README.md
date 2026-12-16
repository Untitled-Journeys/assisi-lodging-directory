# Assisi Lodging Directory

The data layer for the Megan & Christian wedding lodging directory: Castello di Petrata, Assisi, 28–30 May 2027.

- **Denominator:** every licensed lodging in the Comune di Assisi, from the official Umbria regional register (442 properties on 2026-12-16).
- **On top of that:** a private Fora layer (portal listing IDs, Untitled Journeys perks) and official-site photos.
- **Outputs:** CSV files that a guest-facing page can render. This repo publishes nothing.

> Agent rules and privacy boundaries: see [CLAUDE.md](CLAUDE.md). Spec: [docs/Spec.md](docs/Spec.md). PRD: [docs/PRD.md](docs/PRD.md).

## Folder map
| Path | What | In git |
|---|---|---|
| `src/` | pipeline scripts (Python stdlib, Node + Playwright) | ✅ |
| `data/public/` | `inventory.csv`, `routes.csv`, `photos.csv`, `photos_status.csv`, geocode cache. Register-derived only | ✅ |
| `data/private/` | `fora_layer.csv`, `review_queue.csv`, `review_decisions.csv`, Fora snapshots, backups | ❌ |
| `raw/` | read-only source downloads + `SOURCES.csv` (SHA-256) | ❌ |
| `assets/photos/<register_id>/` | official-site photos (rights not cleared) | ❌ |
| `docs/` | Spec, PRD, data dictionary, runbook | ✅ |
| `launchd/` | staged daily-refresh job (not installed) | ✅ |
| `tests/` | unit tests incl. privacy guard | ✅ |
| `profile/` | dedicated Chrome profile for the Fora session | ❌ |
| `logs/` | run logs | ❌ |

## Run
```bash
make help          # list targets
make fetch         # raw register -> data/public/inventory.csv (+ private Fora layer)
make enrich        # + OSRM routed drive times to the venue
make photos        # official-site photos, HTTP pass
make photos-retry  # browser retry for sites the HTTP pass missed
make validate test # schema, provenance, privacy guard, unit tests
make report        # coverage numbers
make fora-login    # only after MIKKOH says "go": he signs in once in profile/
make fora-refresh  # read-only Fora snapshot + diff -> data/private/snapshots/
```
To download a fresh register, follow [docs/RUNBOOK.md](docs/RUNBOOK.md#refresh-the-register). The Umbria open-data host is not reachable directly from this Mac.

## Requirements
- Python ≥ 3.11, standard library only.
- Node ≥ 20, with `npm ci` (Playwright 1.66.0 pinned).
- Google Chrome installed. Playwright drives it with `channel: 'chrome'`.
