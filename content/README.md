# Edit the Assisi guest page
Change a file here, commit to `main`, and the page rebuilds. A commit that breaks a rule fails its check, and the last good page stays up.

| To change | Edit |
|---|---|
| Any heading, button, note or VIP service text | `wording.md` |
| A price, or what it includes | `rates.csv` |
| Perks | `perks.csv` |
| Which places are listed | `bookable.csv` |
| Check-in and check-out times | `stays.csv` |
| Room types, sizes, beds and views | `rooms.csv` |
| Comparisons with other sites | `comparisons.csv` |
| Other names a place is found by | `aliases.csv` |
| "We found no price" dates | `no_rates.csv` |

- `place` is there to help you read the file. The page goes by `register_id`.
- Leave `nightly` empty and the page works it out from `total` and `nights`.
- Set `checked_on` to the day you checked, as `2026-12-27`. The page shows only a place's latest check.
- Everything here can appear on the page. Supplier links, supplier names and what we earn stay out; the check stops them.
