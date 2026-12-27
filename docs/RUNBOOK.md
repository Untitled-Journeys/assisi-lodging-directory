# Runbook

## Refresh the register
`dati.regione.umbria.it` times out from this Mac (checked 2026-12-16). It was reached through Firecrawl with an Italian proxy instead.

1. Download `https://dati.regione.umbria.it/dataset/fe851d0b-e735-482b-9828-de81c9818b4b/resource/062d7bd6-f9c6-424e-9003-0b7cb3744cab/download/dati_strutture_ricettive.csv`. Use the Firecrawl scrape tool with `formats:["file"]`, `location:{country:"IT"}`, or a browser on an Italian or EU connection.
2. Save it as `raw/dati_strutture_ricettive_YYYY-MM-DD.csv`. Never overwrite an older file.
3. Append its SHA-256 and the source URL to `raw/SOURCES.csv`.
4. Run `make enrich validate test report`.
5. Review the diff with `git diff --stat data/public`, then commit as `data: register snapshot YYYY-MM-DD`.

## Daily Fora refresh (once enabled)
**Not enabled.** It needs MIKKOH's explicit "go" and a one-time sign-in.

**First run:**
1. Run `make fora-login`. A headed Chrome window opens with the dedicated `profile/`, and MIKKOH signs in. The script waits up to 30 minutes.
2. Run `make fora-refresh`.
3. Check `data/private/snapshots/fora_<date>.json`:
   - The listing count is close to 49.
   - Names and programs are filled in.
   - Perk text is present where expected.
4. Fix the extraction if needed. The page structure has not been verified yet.

**Install the 06:00 ET job.** The system timezone is America/New_York.
```bash
cp launchd/com.untitledjourneys.assisi-fora-refresh.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.untitledjourneys.assisi-fora-refresh.plist
launchctl print gui/$(id -u)/com.untitledjourneys.assisi-fora-refresh | head
```

**Each day:** check `data/private/snapshots/status.json` (`ok`, `login_needed` or `error`) and `fora_<date>_diff.json` (added, removed, changed).

## Failure handling
| Symptom | Action |
|---|---|
| `status: login_needed` (exit 2) | Run `make fora-login` and have MIKKOH sign in again. Nothing else is touched. Then run `make fora-refresh` |
| `status: error` | Read `logs/fora_refresh.err.log`. If the portal markup changed, adjust the selectors in `src/fora_refresh.js` and run it once, headed (`node src/fora_refresh.js --headed`) |
| Listing count drops sharply | Treat it as an extraction fault, not a supply change. Compare with the previous snapshot before acting |
| Fora warning or account notice | Stop at once: `launchctl bootout gui/$(id -u)/com.untitledjourneys.assisi-fora-refresh`. Tell MIKKOH |

## Rollback
- **Daily job:** `launchctl bootout gui/$(id -u)/com.untitledjourneys.assisi-fora-refresh`, then `rm ~/Library/LaunchAgents/com.untitledjourneys.assisi-fora-refresh.plist`.
- **Data:** `git checkout <previous tag or commit> -- data/public`. Private snapshots are dated files; delete the bad day.
- **Photos:** `data/private/photos_v1_backup.csv` and `photos_status_v1_backup.csv` keep the manifest from before the 2026-12-16 browser retry.
- **Session:** delete `profile/` to drop the Fora session completely.

## Host the guest page (Cloudflare free plan)
Do this once, after the page is on `main`. Merging alone publishes nothing until this link exists.
1. Cloudflare dashboard: Workers & Pages, Create application, import a Git repository. Give the GitHub app access to this repository only.
2. Production branch `main`. Build command `make dist`. Deploy command `npx wrangler deploy`. Turn off builds for other branches.
3. The page appears at `assisi-wedding-stays.<your subdomain>.workers.dev`. Anyone with the link can open it. It asks search engines to stay away (`site/_headers` and the page's own tag).
After that, every commit to `main` rebuilds it. A failed check leaves the last good page up.
