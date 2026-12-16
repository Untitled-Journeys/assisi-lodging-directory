#!/usr/bin/env python3
"""Fetch up to 4 real photos per property from its official website only.

Source of the website: data/public/inventory.csv official_website (Umbria register WEB field).
Rules: og:image first, then <img>/srcset on the home page; width >= 800 px (read from the
file header); robots.txt respected; ~1 s between requests to the same site. No stock, no AI.
Writes assets/photos/<register_id>/NN.<ext> and data/public/photos.csv. Re-runs skip properties already done.
"""
import csv, concurrent.futures as cf, hashlib, html.parser, re, struct, sys, threading, time, urllib.parse, urllib.request, urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36 assisi-lodging-directory/0.1"
MIN_W, MAX_PHOTOS, MAX_CANDIDATES = 800, 4, 14
SKIP = re.compile(r"logo|icon|sprite|favicon|flag|badge|tripadvisor|booking|placeholder|blank|pixel|loader|map|payment|svg$|\.gif", re.I)


class P(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(); self.og, self.imgs = [], []

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag == "meta" and (a.get("property") in ("og:image", "og:image:url") or a.get("name") == "twitter:image") and a.get("content"):
            self.og.append(a["content"])
        if tag in ("img", "source"):
            for k in ("srcset", "data-srcset"):
                if a.get(k):
                    best = max(((int(m.group(2) or 0), m.group(1)) for m in re.finditer(r"(\S+)\s+(\d+)w", a[k])), default=None)
                    if best: self.imgs.append(best[1])
            for k in ("data-src", "data-lazy-src", "data-original", "src"):
                if a.get(k) and not a[k].startswith("data:"):
                    self.imgs.append(a[k]); break
        st = a.get("style") or ""
        for m in re.finditer(r"url\(['\"]?([^'\")]+\.(?:jpe?g|png|webp))", st, re.I):
            self.imgs.append(m.group(1))


def get(url, limit=None, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en,it;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.geturl(), r.headers.get("Content-Type", ""), r.read(limit) if limit else r.read()


def dims(b):
    try:
        if b[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", b[16:24])
        if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
            c = b[12:16]
            if c == b"VP8 ": return struct.unpack("<HH", b[26:30])[0] & 0x3FFF, struct.unpack("<HH", b[26:30])[1] & 0x3FFF
            if c == b"VP8L":
                v = int.from_bytes(b[21:25], "little"); return (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1
            if c == b"VP8X": return int.from_bytes(b[24:27], "little") + 1, int.from_bytes(b[27:30], "little") + 1
        if b[:2] == b"\xff\xd8":
            i = 2
            while i < len(b) - 9:
                if b[i] != 0xFF: i += 1; continue
                m = b[i + 1]
                if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h, w = struct.unpack(">HH", b[i + 5:i + 9]); return w, h
                i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
    except Exception:
        pass
    return None


def ext(b):
    return "png" if b[:4] == b"\x89PNG" else "webp" if b[8:12] == b"WEBP" else "jpg" if b[:2] == b"\xff\xd8" else None


def one(row, lock, rows_out, status):
    rid, site = row["register_id"], row["official_website"]
    d = ROOT / "assets" / "photos" / rid
    if d.exists() and any(d.iterdir()):
        status[rid] = "skipped: already fetched"; return
    try:
        rp = urllib.robotparser.RobotFileParser()
        base = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(site))
        try:
            _, _, rb = get(base + "/robots.txt", timeout=10); rp.parse(rb.decode("utf-8", "ignore").splitlines())
        except Exception:
            rp.parse([])
        if not rp.can_fetch(UA, site):
            status[rid] = "robots.txt disallows home page"; return
        time.sleep(1)
        page_url, ctype, body = get(site)
        if "html" not in ctype:
            status[rid] = f"home page not HTML ({ctype})"; return
        p = P(); p.feed(body.decode("utf-8", "ignore"))
        seen, cands = set(), []
        for u in p.og + p.imgs:
            u = urllib.parse.urljoin(page_url, u.strip())
            if u in seen or SKIP.search(u.split("?")[0]) or not u.startswith("http"): continue
            seen.add(u); cands.append(u)
        got, digests = 0, set()
        for u in cands[:MAX_CANDIDATES]:
            if got >= MAX_PHOTOS: break
            if not rp.can_fetch(UA, u): continue
            time.sleep(1)
            try:
                _, ct, b = get(u, limit=15_000_000)
            except Exception:
                continue
            e, wh = ext(b), dims(b)
            if not e or not wh or wh[0] < MIN_W or wh[1] < 400 or wh[0] / wh[1] > 2.5: continue  # drop banners/strips
            h = hashlib.sha256(b).hexdigest()
            if h in digests: continue
            digests.add(h); got += 1
            d.mkdir(parents=True, exist_ok=True)
            fn = d / f"{got:02d}.{e}"; fn.write_bytes(b)
            with lock:
                rows_out.append({"register_id": rid, "file": str(fn.relative_to(ROOT)), "page_url": page_url, "image_url": u,
                                 "width": wh[0], "height": wh[1], "sha256": h, "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
        status[rid] = f"ok {got}" if got else f"no image >= {MIN_W}px among {min(len(cands), MAX_CANDIDATES)} candidates"
    except Exception as ex:
        status[rid] = f"error: {type(ex).__name__}: {str(ex)[:120]}"


def main():
    inv = [r for r in csv.DictReader(open(ROOT / "data/public/inventory.csv")) if r["official_website"]]
    lock, rows_out, status = threading.Lock(), [], {}
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(lambda r: one(r, lock, rows_out, status), inv))
    pf = ROOT / "data/public/photos.csv"
    old = list(csv.DictReader(open(pf))) if pf.exists() else []
    allrows = sorted(old + rows_out, key=lambda r: (r["register_id"], r["file"]))
    with open(pf, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["register_id", "file", "page_url", "image_url", "width", "height", "sha256", "fetched_at"])
        w.writeheader(); w.writerows(allrows)
    with open(ROOT / "data/public/photos_status.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["register_id", "website", "status"])
        for r in inv: w.writerow([r["register_id"], r["official_website"], status.get(r["register_id"], "not run")])
    print(len(inv), "sites;", sum(1 for s in status.values() if s.startswith("ok")), "with photos;", len(rows_out), "new photos")


if __name__ == "__main__":
    main()
