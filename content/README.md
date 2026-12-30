# Edit the Assisi guest page
Change a file here, commit to `main`, and the page rebuilds. A commit that breaks a rule fails its check, and the last good page stays up.

| To change | Edit |
|---|---|
| Any heading, button, note or VIP service text | `wording.md` |
| A price, or what it includes | `rates.csv` |
| Perks | `perks.csv` |
| Which places are listed | `bookable.csv` |
| Photos, their order and their descriptions | `photos.csv` |
| Places the couple recommend that we can't confirm booking for yet | `couple_only.csv` |
| How places are scored, and how many points each measure is worth | `scoring.csv` |
| Every place as a pin on the map | `google_map.txt` |
| Comparisons with other sites | `comparisons.csv` |
| Other names a place is found by | `aliases.csv` |
| "We found no price" dates | `no_rates.csv` |

- Points in `scoring.csv` must add up to 100. Change a number and every score and rank updates. If you change what earns the points, the rule itself is in `shares()` in `src/build_site.py`.
- The map is Google Maps and shows one place at a time with its route. To show every place as a pin: in Google My Maps, import `site/map_import.csv`, share the map with anyone who has the link, then paste its ID (the part after `mid=` in its link) into `google_map.txt`.
- `place` is there to help you read the file. The page goes by `register_id`.
- Leave `nightly` empty and the page works it out from `total` and `nights`.
- Set `checked_on` to the day you checked, as `2026-12-27`. The page shows only a place's latest check.
- Everything here can appear on the page. Supplier links, supplier names and what we earn stay out; the check stops them.
- The first photo listed for a place leads its card. Photo files sit in `site/photos/`. They are in git because Mikkoh chose to put the page online with photos (2026-12-30). Photos come only from our booking platform, saved by Mikkoh.
