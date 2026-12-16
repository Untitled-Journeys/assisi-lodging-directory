#!/usr/bin/env node
/*
 * Retry pass for photos with a real browser (installed Chrome, throwaway headless context, NOT profile/).
 * Targets: sites in data/public/photos_status.csv that failed for any reason except
 *   - SSL certificate errors   (kept skipped, logged)
 *   - DNS failures             (domain gone, logged)
 *   - robots.txt disallow      (respected)
 * Renders the home page, scrolls, and if fewer than 4 images qualify, opens ONE same-site gallery/photo page.
 * Min width: 600 px for Albergo / Bed & Breakfast, 800 px for every other type.
 * Images come only from the property's own site pages. Appends to data/public/photos.csv; rewrites photos_status.csv.
 */
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const PUB = path.join(ROOT, 'data/public');
const MAX = 4;
const SKIP = /logo|icon|sprite|favicon|flag|badge|tripadvisor|booking\.com|placeholder|blank|pixel|loader|payment|\.svg|\.gif/i;

function parseCsv(text) {
  const rows = []; let row = [], f = '', q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) { if (c === '"' && text[i + 1] === '"') { f += '"'; i++; } else if (c === '"') q = false; else f += c; }
    else if (c === '"') q = true; else if (c === ',') { row.push(f); f = ''; }
    else if (c === '\n') { row.push(f); rows.push(row); row = []; f = ''; } else if (c !== '\r') f += c;
  }
  if (f || row.length) { row.push(f); rows.push(row); }
  const [h, ...rest] = rows; return rest.filter(r => r.length === h.length).map(r => Object.fromEntries(h.map((k, i) => [k, r[i]])));
}
const esc = v => /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v);
const toCsv = (cols, rows) => [cols.join(','), ...rows.map(r => cols.map(c => esc(r[c] ?? '')).join(','))].join('\n') + '\n';
const ext = b => b[0] === 0x89 && b[1] === 0x50 ? 'png' : (b.slice(8, 12).toString() === 'WEBP' ? 'webp' : (b[0] === 0xff && b[1] === 0xd8 ? 'jpg' : null));

async function candidates(page, minW) {
  return page.evaluate(minW => {
    const out = [];
    const og = document.querySelector('meta[property="og:image"], meta[name="twitter:image"]');
    if (og && og.content) out.push({ url: new URL(og.content, location.href).href, w: 0, h: 0, og: true });
    for (const im of document.images) {
      const u = im.currentSrc || im.src;
      if (u && !u.startsWith('data:') && im.naturalWidth >= minW) out.push({ url: u, w: im.naturalWidth, h: im.naturalHeight });
    }
    for (const el of document.querySelectorAll('[style*="background"]')) {
      const m = (getComputedStyle(el).backgroundImage || '').match(/url\("?(.*?)"?\)/);
      if (m && /\.(jpe?g|png|webp)/i.test(m[1])) out.push({ url: new URL(m[1], location.href).href, w: 0, h: 0 });
    }
    const gal = [...document.querySelectorAll('a[href]')].map(a => a.href)
      .find(h => h.startsWith(location.origin) && /galler|foto|photo|immagini|images/i.test(h));
    return { imgs: out, gallery: gal || null };
  }, minW);
}

function dims(b) {
  try {
    if (b[0] === 0x89 && b[1] === 0x50) return [b.readUInt32BE(16), b.readUInt32BE(20)];
    if (b.slice(8, 12).toString() === 'WEBP') {
      const c = b.slice(12, 16).toString();
      if (c === 'VP8X') return [b.readUIntLE(24, 3) + 1, b.readUIntLE(27, 3) + 1];
      if (c === 'VP8 ') return [b.readUInt16LE(26) & 0x3fff, b.readUInt16LE(28) & 0x3fff];
      if (c === 'VP8L') { const v = b.readUInt32LE(21); return [(v & 0x3fff) + 1, ((v >> 14) & 0x3fff) + 1]; }
    }
    if (b[0] === 0xff && b[1] === 0xd8) {
      let i = 2;
      while (i < b.length - 9) {
        if (b[i] !== 0xff) { i++; continue; }
        const m = b[i + 1];
        if ([0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf].includes(m)) return [b.readUInt16BE(i + 7), b.readUInt16BE(i + 5)];
        i += 2 + b.readUInt16BE(i + 2);
      }
    }
  } catch { }
  return null;
}

(async () => {
  const inv = Object.fromEntries(parseCsv(fs.readFileSync(path.join(PUB, 'inventory.csv'), 'utf8')).map(r => [r.register_id, r]));
  const status = parseCsv(fs.readFileSync(path.join(PUB, 'photos_status.csv'), 'utf8'));
  const photos = parseCsv(fs.readFileSync(path.join(PUB, 'photos.csv'), 'utf8'));
  const todo = status.filter(s => !s.status.startsWith('ok') && !/CERTIFICATE|nodename nor servname|robots/i.test(s.status));
  console.log(`retrying ${todo.length} of ${status.length} sites`);
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'it-IT', ignoreHTTPSErrors: false });
  for (const s of todo) {
    const rid = s.register_id, type = (inv[rid] || {}).type || '';
    const minW = /^(Albergo|Bed & Breakfast)$/.test(type) ? 600 : 800;
    const page = await ctx.newPage();
    const got = []; const hashes = new Set();
    try {
      await page.goto(s.website, { waitUntil: 'domcontentloaded', timeout: 45000 });
      await page.waitForTimeout(3000);
      for (let k = 0; k < 6; k++) { await page.mouse.wheel(0, 1500); await page.waitForTimeout(500); }
      let pageUrl = page.url();
      let { imgs, gallery } = await candidates(page, minW);
      const tryList = async (list, from) => {
        for (const c of list) {
          if (got.length >= MAX) break;
          if (SKIP.test(c.url.split('?')[0])) continue;
          try {
            const res = await ctx.request.get(c.url, { timeout: 30000, headers: { Referer: from } });
            if (!res.ok()) continue;
            const b = await res.body(); const e = ext(b); const wh = dims(b);
            if (!e || !wh || wh[0] < minW || wh[1] < 400 || wh[0] / wh[1] > 2.5) continue; // drop banners/strips
            const h = crypto.createHash('sha256').update(b).digest('hex');
            if (hashes.has(h)) continue; hashes.add(h);
            got.push({ b, e, wh, h, url: c.url, from });
          } catch { }
          await page.waitForTimeout(1000);
        }
      };
      await tryList(imgs, pageUrl);
      if (got.length < MAX && gallery) {
        await page.waitForTimeout(2000);
        await page.goto(gallery, { waitUntil: 'domcontentloaded', timeout: 45000 });
        await page.waitForTimeout(3000);
        for (let k = 0; k < 6; k++) { await page.mouse.wheel(0, 1500); await page.waitForTimeout(500); }
        ({ imgs } = await candidates(page, minW));
        await tryList(imgs, page.url());
      }
      const dir = path.join(ROOT, 'assets/photos', rid);
      if (got.length) fs.mkdirSync(dir, { recursive: true });
      const existing = fs.existsSync(dir) ? fs.readdirSync(dir).length : 0;
      got.forEach((g, i) => {
        const fn = path.join(dir, `${String(existing + i + 1).padStart(2, '0')}.${g.e}`);
        fs.writeFileSync(fn, g.b);
        photos.push({ register_id: rid, file: path.relative(ROOT, fn), page_url: g.from, image_url: g.url, width: g.wh[0], height: g.wh[1], sha256: g.h, fetched_at: new Date().toISOString().replace(/\.\d+Z$/, 'Z') });
      });
      s.status = got.length ? `ok ${got.length} (browser retry, min ${minW}px)` : `browser retry: no image >= ${minW}px (home${gallery ? ' + gallery' : ''})`;
    } catch (e) {
      s.status = `browser retry error: ${String(e.message || e).split('\n')[0].slice(0, 120)}`;
    }
    await page.close();
    console.log(rid, s.status);
  }
  await browser.close();
  for (const s of status) {
    if (/CERTIFICATE/.test(s.status) && !s.status.includes('skipped')) s.status = 'skipped: SSL certificate error (' + s.status.slice(0, 60) + ')';
    if (/nodename nor servname/.test(s.status) && !s.status.includes('skipped')) s.status = 'skipped: domain does not resolve';
  }
  photos.sort((a, b) => (+a.register_id - +b.register_id) || a.file.localeCompare(b.file));
  fs.writeFileSync(path.join(PUB, 'photos.csv'), toCsv(['register_id', 'file', 'page_url', 'image_url', 'width', 'height', 'sha256', 'fetched_at'], photos));
  fs.writeFileSync(path.join(PUB, 'photos_status.csv'), toCsv(['register_id', 'website', 'status'], status));
})();
