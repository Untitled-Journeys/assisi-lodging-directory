# Changelog
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [SemVer](https://semver.org/).

## [Unreleased]
### Fixed
- 26 website links are hidden from guests: 25 dead domains and one that now shows casino articles (Colle San Francesco).
- Website corrected or added for Asisium Boutique Hotel, Borgo Antichi Orti, Case Brizi, Tenuta Le Silve and Casa Fiorelli.
- Castello di Petrata, the wedding venue, no longer offers "Ask us to book this".
- Page copy no longer says "every licensed place", "the couple loves" or "walkable to the Basilica", which the data does not support.
- Search and filter boxes sit on one row on wide screens; the menu no longer overlaps on phones.
### Added
- A photo-free layout with a dot map, used when the page is built with `UJ_PHOTO_BASE=none`.
- Notes for guests: booking is optional, privacy, and groups larger than eight.
- Checks for link overrides and for the built page.

## [1.0.0] — 2026-12-16
### Added
- Inventory of all 442 licensed Assisi lodgings from the Umbria register (snapshot 2026-12-16), keyed by `register_id`, with field-level provenance.
- OSRM routed drive km/min to Castello di Petrata, alongside the straight-line estimate.
- Priority tier A/B, same-site licence groups and couple picks.
- Private Fora layer: 47 of 49 listings matched (42 automatically, 5 by manual decision with evidence). 2 remain in the review queue.
- Official-site photos with a provenance manifest, plus a browser retry pass for failed sites.
- `src/validate.py`: schema, provenance and privacy checks, with unit tests and a CI workflow.
- Read-only Fora refresh script and a staged launchd job. Not run and not installed.
- Docs: README, CLAUDE.md, Spec (relayed requirements; AC text pending), PRD, data dictionary, runbook.
