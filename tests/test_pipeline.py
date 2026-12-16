"""Run: python3 -I -m unittest discover -s tests -v   (from the project root)"""
import csv, shutil, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import build_inventory as b  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
