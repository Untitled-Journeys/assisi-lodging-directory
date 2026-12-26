# CLAUDE.md — agent rules for this repo

Assisi wedding lodging directory: the data layer for Megan & Christian's wedding at Castello di Petrata, 28–30 May 2027.
The operator is MIKKOH Chen (Untitled Journeys). He makes every client-facing and publishing decision.

## Hard rules
1. **Never invent values.** A blank field always has its reason in the matching `*_source` / `*_note` column. No estimates are presented as facts. Drive minutes are labelled either straight-line estimate or OSRM.
2. **Provenance per field.** Every column comes from a named source with a date (see `docs/DATA_DICTIONARY.md`). New fields need a source column or a dictionary entry before they land.
3. **Privacy boundary.**
   - `data/public/` holds register-derived data only.
   - Fora IDs, perks, commission, portal text and the review queue live in `data/private/`, which is git-ignored.
   - `src/validate.py` fails the build if "Fora", "commission", "perk(s)" or "advisor portal" appear anywhere in `data/public/`.
   - Guest data (names, rooms, contacts) never enters this repo.
4. **Guest surfaces:**
   - Never mention Fora or commission.
   - Label benefits "Untitled Journeys perks".
   - The CTA is the Fora intake link with `utm_campaign=assisi-wedding-2027`.
   - Pages stay unlisted and noindex until MIKKOH releases them.
5. **No Fora writes.** `src/fora_refresh.js` is read-only. It never books, holds, quotes, messages, saves or edits. It never types or stores credentials. The session lives only in `profile/`. Do not run it unless MIKKOH has said "go" in the current session.
6. **Preview before publish.** No deploys, no public posting, no pushes to shared branches, and no changes to the website repo without MIKKOH's explicit OK in the current session.
7. **raw/ is read-only evidence.** Never edit it. Add new downloads as new dated files, and record their SHA-256 in `raw/SOURCES.csv`.
8. **Photos:**
   - Only from the property's own official website.
   - Each one has its page URL and image URL in `data/public/photos.csv`.
   - No stock or AI images.
   - Images stay internal until rights are cleared.

## Working here
- `make help` lists targets. Run `make validate test` before every commit.
- Commits follow Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `data:`).
- Manual Fora match decisions go in `data/private/review_decisions.csv`, one row per decision, with evidence. Then run `make fetch`.
- Throttling:
  - Nominatim: no more than 1 request per second.
  - OSRM demo server: batched, 2 s between requests.
  - Photo sites: about 1 s per request.
  - Fora portal: 2–4 s per page.

<!-- polylane:start -->
## Investigate production with Polylane

[Polylane](https://polylane.com/?ref=github.onboarding-pr) is an AI production engineer. It monitors deploys, telemetry, provider incidents, and your infrastructure. It records suspected problems as Issues. It investigates them and proposes fixes as pull requests. It connects to this repository and serves coding agents through the [Polylane MCP server](https://mcp.polylane.com/mcp).

- For a production question about an error, spike, deploy, or missing signal, query Polylane through its MCP tools before you inspect code.
- When debugging a failure, start from the Issue Polylane recorded. It carries the evidence from its investigation.
<!-- polylane:end -->
