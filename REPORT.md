# Assisi lodging directory: report (v1.0.0, 2026-12-16)

Venue: Castello di Petrata (43.1122273, 12.6193001). Wedding: 28–30 May 2027.
How it is built: see [README](README.md). Field definitions: see [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).

## Status
| Piece | Status |
|---|---|
| Register inventory, 442 Assisi properties | ✅ `data/public/inventory.csv` |
| OSRM routed drive times | ✅ 440/442 |
| Fora match | ✅ 47/49 listings. 2 still open |
| Photos | ✅ 557 photos on 165 properties |
| Validator, 8 unit tests, CI workflow | ✅ passing locally |
| Local git: main branch, conventional commits | ✅ |
| GitHub private repo + push | ⏸ waiting for MIKKOH's explicit OK |
| First Fora refresh | ⛔ needs MIKKOH's "go" and sign-in (`login_needed`) |
| launchd daily job | ⏸ staged, not installed |

## Coverage: before (first build) → after (v1.0.0)
| Metric | Before | After |
|---|---|---|
| Properties | 442 | 442 |
| Website (register) | 254 (57.5%) | 254 (57.5%) |
| Geocoded | 440 (99.5%) | 440 (99.5%) |
| Drive time | straight-line estimate only | **OSRM routed 440 (99.5%)** + estimate |
| Properties with ≥1 photo | 152 (34.4%). 540 photos, banners not yet filtered | **165 (37.3%)**, 557 photos after removing 73 banner-shaped images |
| Photo coverage of sites with a website | 59.8% | 65.0% |
| Tier A (hotel/B&B/agriturismo, with a website, ≤20 min drive) | — | 129; 84 with photos |
| Fora listings matched | 42/49 | **47/49** (5 manual decisions, each with evidence) |
| Open review items | 9 | **2** |
| Untitled Journeys perks recorded | 1 | 1 (Tenuta San Masseo, terms seen 2026-11-13) |

**Routed vs straight-line times.** OSRM drive times are typically about **1.9×** the straight-line estimate. Use `osrm_drive_min`.
| Property | OSRM drive | Straight-line estimate |
|---|---|---|
| Giotto | 17 min | 8 min |
| Fontebella | 17 min | 8 min |
| Case Brizi | 20 min | 8 min |
| Le Silve | 17 min | 8 min |

## Register breakdown (snapshot 2026-12-16)
**By type:**
| Type | Count |
|---|---|
| Affittacamere | 116 |
| Agriturismo | 84 |
| Albergo | 69 |
| B&B | 61 |
| Case/appartamenti vacanze | 56 |
| Casa religiosa | 23 |
| Country house | 13 |
| Ostello | 6 |
| Casa per ferie | 6 |
| Villaggio-albergo | 2 |
| Campeggio | 2 |
| Residenza d'epoca | 1 |
| Centro soggiorno studi | 1 |
| Albergo diffuso | 1 |
| Alloggio del pellegrino | 1 |

**Hotels by stars:** 5★L 1 · 5★ 1 · 4★ 10 · 3★ 37 · 2★ 21 · 1★ 4.
**Agriturismi by girasoli:** 5g 11 · 4g 23 · 3g 32 · 2g 13 · 1g 5.

There are also 318 Assisi tourist rentals (locazioni turistiche). They are counted only, because the open data gives no names or websites.

## Review decisions (`data/private/review_decisions.csv`)
**Matched (with evidence):**
| Fora listing | Register property | Evidence |
|---|---|---|
| ASSISI-005 Portica 10 | 20277 | Exact domain match. 20279 is the same operator's second licence |
| ASSISI-025 Tenuta Le Silve | 5045 | Name |
| ASSISI-026 Il Sagrato | 20558 | Street + number |
| ASSISI-027 and ASSISI-038, Le Silve | 4850 | No. 89 + lesilve.it |
| ASSISI-029 La Rocca | 6643 | Frazione Rocca Sant'Angelo. Website differs from the register |
| ASSISI-033 La Zuppa Inglese | 18544 | Street + number. 32264 is the same operator's second licence |

**Still open:**
- **ASSISI-037 Green Village:** one complex with two licences, the hotel (4929) and the campsite (4980). Picking one needs the Fora detail page.
- **ASSISI-049 Casa Fiorelli:** the register has no. 18 with no website; Fora has no. 20 with casafiorelli.it.

## Photo failures (89 sites without photos, of 254 with a website)
| Count | Reason | What happened |
|---|---|---|
| 25 | Domain does not resolve | skipped |
| 15 | SSL certificate error | skipped |
| 22 | No image ≥ 600/800 px after the browser retry | |
| 17 | Only banner-shaped images | rejected |
| 9 | Browser errors | timeout ×3, connection reset/refused ×4, HTTP failure ×1, redirect loop ×1 |
| 1 | robots.txt disallows | respected |

Per-site detail is in `data/public/photos_status.csv`. Rejected images are in `data/private/rejected_photos/`.

**Couple picks:** Giotto and Fontebella have photos. **Case Brizi has none**: its site has no image ≥ 600 px, so get photos from the owner.

**Rights:** photos are the hotels' own marketing images. Internal use only until rights are cleared.

## Open items
1. **Fora daily read:** needs MIKKOH's explicit "go" and a sign-in (`make fora-login`). Fora's terms forbid bots, so the account could be flagged.
2. **GitHub:** create the private repo and push. Waiting for MIKKOH's OK.
3. **docs/Spec.md:** acceptance criteria AC1–AC7 are pending. The v2.0.0 spec file was not readable on this Mac.
4. **Review:** 2 Fora listings still unresolved (above).
5. **Historic-centre flag:** a 0.85 km radius, not the walls. Check edge cases before guests see it.
6. **Manual photos:** 45 Tier A properties still have none, Case Brizi included.
