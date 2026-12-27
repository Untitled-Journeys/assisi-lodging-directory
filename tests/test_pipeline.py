"""Run: python3 -I -m unittest discover -s tests -v   (from the project root)"""
import csv, json, os, re, shutil, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import build_inventory as b  # noqa: E402
import build_site as site  # noqa: E402
import validate as v  # noqa: E402


class Helpers(unittest.TestCase):
    def test_domain(self):
        self.assertEqual(b.domain("www.hotelgiottoassisi.it"), "hotelgiottoassisi.it")
        self.assertEqual(b.domain("https://www.fontebella.com/en"), "fontebella.com")
        self.assertEqual(b.domain(" - "), "")

    def test_street(self):
        st, no = b.street("Via  Fontebella,41")
        self.assertIn("fontebella", st)
        self.assertEqual(no, "41")

    def test_haversine_venue_to_centre(self):
        km = b.hav(b.VENUE, b.CENTRE)
        self.assertTrue(4.0 < km < 5.5, km)

    def test_fnum_decimal_comma(self):
        self.assertEqual(b.fnum("12,6193"), 12.6193)
        self.assertIsNone(b.fnum(" "))


class PublicData(unittest.TestCase):
    def test_current_public_data_is_valid(self):
        self.assertEqual(v.validate(ROOT), [])

    def test_privacy_guard_catches_fora_string(self):
        with tempfile.TemporaryDirectory() as t:
            shutil.copytree(ROOT / "data/public", Path(t) / "data/public")
            p = Path(t) / "data/public/inventory.csv"
            rows = list(csv.DictReader(open(p)))
            rows[0]["name"] = rows[0]["name"] + " Fora perks"
            with open(p, "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
            errs = v.validate(t)
            self.assertTrue(any(e.startswith("privacy:") for e in errs), errs)

    def test_duplicate_id_detected(self):
        with tempfile.TemporaryDirectory() as t:
            shutil.copytree(ROOT / "data/public", Path(t) / "data/public")
            p = Path(t) / "data/public/inventory.csv"
            lines = open(p).read().splitlines()
            open(p, "w").write("\n".join(lines + [lines[1]]) + "\n")
            self.assertTrue(any("duplicate register_id" in e for e in v.validate(t)))

    def test_inventory_denominator_is_register(self):
        rows = list(csv.DictReader(open(ROOT / "data/public/inventory.csv")))
        self.assertGreater(len(rows), 400)  # Assisi register size; 442 on 2026-12-16
        self.assertTrue(all(r["register_snapshot"] for r in rows))


class GuestPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["UJ_PHOTO_BASE"] = "none"
        site.main()
        cls.html = open(site.OUT, encoding="utf-8").read()
        cls.data = json.loads(re.search(r"const D=(\[.*?\]), METHOD=", cls.html, re.S).group(1))
        cls.by_id = {x["id"]: x for x in cls.data}

    def test_no_supplier_words_outside_the_booking_link(self):
        rest = self.html.replace(site.html.escape(site.INTAKE_URL, quote=True), "")
        self.assertIsNone(re.search(r"\bfora\b|foratravel|commission|advisor portal", rest, re.I))

    def test_hidden_links_are_not_on_the_page(self):
        for o in csv.DictReader(open(ROOT / "data/public/link_overrides.csv", encoding="utf-8")):
            if o["register_id"] in self.by_id:
                self.assertEqual(self.by_id[o["register_id"]]["w"], o["url"] if site.SHOW_DIRECT else "")

    def test_only_the_venue_is_marked_as_venue(self):
        self.assertEqual([x["n"] for x in self.data if x["v"]], ["Castello di Petrata"])

    def test_every_place_can_be_found_by_type_and_area(self):
        self.assertEqual(set(site.TYPE.values()), set(site.GROUP))
        src = {r["register_id"]: r for r in csv.DictReader(open(ROOT / "data/public/inventory.csv", encoding="utf-8"))}
        for x in self.data:
            row = src[x["id"]]
            self.assertTrue(x["g"] and x["f"], x["n"])
            self.assertEqual((x["u"], x["k"]), (row["units"], row["beds"]))
            self.assertEqual(x["f"] == "In or near the historic centre", row["historic_centre"] == "Y")

    def test_supplier_links_never_reach_the_page(self):
        p = ROOT / "data/private/supplier_links.csv"
        self.assertNotIn("/partners/hotels", self.html)
        if p.exists():
            for r in csv.DictReader(open(p, encoding="utf-8")):
                self.assertNotIn(r["supplier_profile"].rsplit("/", 1)[1], self.html)

    def test_prices_a_later_check_could_not_find_are_dropped(self):
        for x in self.data:
            self.assertFalse([r for r in x["r"] if r["n"] == 2 and r["d"] < x["z"]], x["n"])
            self.assertLessEqual(len({r["d"] for r in x["r"]}), 1, x["n"])
            self.assertTrue(x["r"] or not x["q"], x["n"])

    def test_no_way_to_book_direct(self):
        if not site.SHOW_DIRECT:
            for x in self.data:
                self.assertEqual((x["w"], x["tel"]), ("", ""), x["n"])
                self.assertTrue(all(r["h"] == "us" for r in x["r"]), x["n"])

    def test_only_bookable_places_are_listed(self):
        ids = {r["register_id"] for r in csv.DictReader(open(ROOT / "data/public/inventory.csv", encoding="utf-8"))}
        allowed = {r["register_id"] for r in site.content("bookable.csv", site.BOOKABLE_COLS, ids)}
        self.assertEqual({x["id"] for x in self.data if not x["v"]}, allowed - {site.VENUE_ID})

    def test_page_stays_out_of_search(self):
        self.assertIn('content="noindex, nofollow"', self.html)
        self.assertNotRegex(self.html, r"__[A-Z_]+__")

    def test_commission_cannot_reach_the_page(self):
        site.guard(self.html)
        for bad in ("Commission", "Est. net after payout", "ask your advisor", "Fora", "8.06-11.23%", "IATA 123", "View booking instructions"):
            with self.assertRaises(SystemExit, msg=bad):
                site.guard(self.html.replace("</main>", f"<p>{bad}</p></main>"))

    def test_content_files_refuse_extra_columns(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "content"
            p.mkdir(parents=True)
            row = dict.fromkeys(site.RATE_COLS, "x") | {"register_id": "1", "checked_on": "2026-11-26"}
            old, site.ROOT = site.ROOT, d
            try:
                for cols, ok in ((site.RATE_COLS, True), (site.RATE_COLS + ["commission"], False)):
                    with open(p / "rates.csv", "w", encoding="utf-8", newline="") as f:
                        w = csv.DictWriter(f, cols, restval="9")
                        w.writeheader()
                        w.writerow(row)
                    if ok:
                        self.assertEqual(len(site.content("rates.csv", site.RATE_COLS, {"1"})), 1)
                    else:
                        with self.assertRaises(SystemExit):
                            site.content("rates.csv", site.RATE_COLS, {"1"})
            finally:
                site.ROOT = old

    def test_aliases_need_a_source_and_a_known_place(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "content"
            p.mkdir(parents=True)
            old, site.ROOT = site.ROOT, d
            try:
                for rid, src, ok in (("1", "seen", True), ("2", "seen", False), ("1", "", False)):
                    (p / "aliases.csv").write_text(f"register_id,place,alias,checked_on,source\n{rid},Name,Other name,2026-11-13,{src}\n", encoding="utf-8")
                    if ok:
                        self.assertEqual(site.content("aliases.csv", site.ALIAS_COLS, {"1"})[0]["alias"], "Other name")
                    else:
                        with self.assertRaises(SystemExit):
                            site.content("aliases.csv", site.ALIAS_COLS, {"1"})
            finally:
                site.ROOT = old

    def test_room_sizes_and_times_have_a_source_and_reach_the_page(self):
        self.assertEqual(site.room_size("15"), "15 m² (161 sq ft)")
        self.assertEqual(site.room_size("20 to 40"), "20 to 40 m² (215 to 431 sq ft)")
        self.assertEqual(site.room_size(""), "")
        with self.assertRaises(SystemExit):
            site.room_size("about 15")
        with open(ROOT / "content/rooms.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                self.assertTrue(r["source"].startswith("https://"), r)
                self.assertIn(r["room"], self.html)
        with open(ROOT / "content/stays.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                self.assertEqual(r["source"].startswith("https://"), r["basis"] == "hotel", r)

    def test_every_place_has_a_score_and_one_rank(self):
        rules = site.scoring()
        self.assertEqual(sum(int(r["points"]) for r in rules), 100)
        places = [x for x in self.data if not x["v"]]
        self.assertEqual(sorted(x["rk"] for x in places), list(range(1, len(places) + 1)))
        for x in places:
            self.assertEqual(sum(x["sp"]), x["sc"], x["n"])
            self.assertTrue(all(0 <= p <= int(r["points"]) for p, r in zip(x["sp"], rules)), x["n"])
        best = sorted(places, key=lambda x: x["rk"])
        self.assertEqual([x["sc"] for x in best], sorted((x["sc"] for x in places), reverse=True))
        venue = next(x for x in self.data if x["v"])
        self.assertNotIn("rk", venue)

    def test_wrong_points_stop_the_build(self):
        good = (ROOT / "content/scoring.csv").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "content").mkdir()
            old, site.ROOT = site.ROOT, d
            try:
                (Path(d) / "content/scoring.csv").write_text(good.replace(",25,", ",26,"), encoding="utf-8")
                with self.assertRaises(SystemExit):
                    site.scoring()
                for text, ok in (("# note\n", ""), ("1AbCdEfGhIjKlMn\n", "1AbCdEfGhIjKlMn")):
                    (Path(d) / "content/google_map.txt").write_text(text, encoding="utf-8")
                    self.assertEqual(site.google_map(), ok)
                (Path(d) / "content/google_map.txt").write_text('x" onload="alert(1)\n', encoding="utf-8")
                with self.assertRaises(SystemExit):
                    site.google_map()
            finally:
                site.ROOT = old

    def test_wording_edits_reach_the_page_and_cannot_break_it(self):
        words = site.wording()
        tpl = (ROOT / "site/template.html").read_text(encoding="utf-8")
        out = site.fill(tpl, words | {"button_book": "It's `new` $x <b> \\\\"})
        self.assertIn("It&#x27;s &#96;new&#96; &#36;x &lt;b&gt; &#92;", out)
        for bad in (words | {"extra": "x"}, {k: t for k, t in words.items() if k != "heading"}, words | {"heading": "{date}"}):
            with self.assertRaises(SystemExit):
                site.fill(tpl, bad)

    def test_saving_is_against_the_other_site(self):
        self.assertEqual(site.saving(489.06, 533.34), 8.3)
        self.assertEqual(site.saving(469.16, 421.32), -11.4)


if __name__ == "__main__":
    unittest.main()
