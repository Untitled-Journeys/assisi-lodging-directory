# Spec — Assisi Wedding Lodging Directory

> **Source status.** The canonical spec is `JRN-Assisi-Directory-Spec-v2_0_0.md` in the project library. It was **not readable from this Mac** on 2026-12-16.
> This page contains only the requirements relayed from it on 2026-12-16. Acceptance criteria AC1–AC7 are listed by ID only; their text has not been copied here.
> To finish this page, paste the v2.0.0 text in, or replace this file with it. Nothing below is invented.

## Event
- Couple: Megan & Christian
- Venue: Castello di Petrata, 43.1122273, 12.6193001
- Dates: 28–30 May 2027

## Requirements relayed from v2.0.0
| # | Requirement | Where implemented |
|---|---|---|
| R1 | The official Umbria licensed-lodging register is the inventory denominator | `src/build_inventory.py` → `data/public/inventory.csv` (all Assisi rows) |
| R2 | The Fora layer sits on top of the register, never replaces it | `data/private/fora_layer.csv`, keyed by `register_id` |
| R3 | Guest surfaces never mention Fora or commission | `src/validate.py` privacy guard on `data/public/` |
| R4 | Benefits shown to guests are labelled "Untitled Journeys perks" | `uj_perks*` columns (private) → render label on page |
| R5 | CTA = Fora intake link with `utm_campaign=assisi-wedding-2027` | page layer (not in this repo) |
| R6 | Directory page stays unlisted + `noindex` until MIKKOH releases it | page layer (not in this repo) |
| R7 | Never invent hotel/property values; flag uncertainty | `*_source` / `*_note` columns, `CLAUDE.md` rule 1 |
| R8 | Daily read-only Fora refresh, no portal writes | `src/fora_refresh.js`, `launchd/` (not installed) |

## Acceptance criteria
AC1–AC7 are defined in v2.0.0. Their text is not available here, so I have not reconstructed it.
