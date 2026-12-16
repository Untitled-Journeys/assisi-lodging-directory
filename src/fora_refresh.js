#!/usr/bin/env node
/*
 * Fora Advisor Portal — daily READ-ONLY refresh for Assisi, Italy.
 *
 *   node scripts/fora_refresh.js --login     open headed Chrome on the login page (dedicated profile/), wait for sign-in
 *   node scripts/fora_refresh.js             headless refresh -> snapshots/fora_YYYY-MM-DD.json + diff
 *   node scripts/fora_refresh.js --headed    same, visible window
 *
 * Hard rules (enforced in code):
 *  - Never books, holds, quotes, messages, saves or edits anything. Clicks are limited to elements whose
 *    text matches SAFE_CLICK (perks/benefits/details disclosure) and never DENY_CLICK.
 *  - No credentials are read, typed or stored. The session lives only in the dedicated Chrome profile in profile/.
 *  - If the session is logged out, writes snapshots/status.json {status:"login_needed"} and exits 2.
 *  - 2–4 s random pause between page loads.
 */
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const PROFILE = path.join(ROOT, 'profile');
const SNAP = path.join(ROOT, 'data/private/snapshots');
const PORTAL = 'https://advisor.fora.travel';
const CHECK_IN = process.env.FORA_CHECK_IN || '2027-05-28';
const CHECK_OUT = process.env.FORA_CHECK_OUT || '2027-05-30';
const QS = `currency=USD&check_in=${CHECK_IN}&check_out=${CHECK_OUT}&adults=1&rooms=1`;
// list view of the same search the 2026-11-13 capture used (map view URL seen in prior captures)
const SEARCH_URL = `${PORTAL}/partners/hotels?${QS}&location=${encodeURIComponent('Assisi, Umbria, Italy')}`;
const PROMO_HINT = /promotion|deal|offer|special/i;
const SAFE_CLICK = /^(perks|view perks|see perks|benefits|view benefits|see benefits|amenities|\+\s?\d+ more|show more|read more|details|view details)$/i;
const DENY_CLICK = /book|reserve|hold|quote|request|message|contact|send|save|add to|share|submit|confirm|checkout|pay|delete|remove|edit|favorite|wishlist|invite/i;
const UUID = /\/partners\/hotels\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/i;

const args = new Set(process.argv.slice(2));
const today = new Date().toLocaleDateString('en-CA', { timeZone: 'America/New_York' });
const pause = () => new Promise(r => setTimeout(r, 2000 + Math.random() * 2000));
const log = (...a) => console.log(new Date().toISOString(), ...a);

function writeStatus(obj) {
  fs.mkdirSync(SNAP, { recursive: true });
  fs.writeFileSync(path.join(SNAP, 'status.json'), JSON.stringify({ date: today, at: new Date().toISOString(), ...obj }, null, 2));
}

async function loggedOut(page) {
  const u = page.url();
  if (/login|sign[-_]?in|auth|okta|accounts\.google/i.test(u) || !u.startsWith(PORTAL)) return true;
  const pw = await page.locator('input[type="password"]').count();
  return pw > 0;
}

async function safeClicks(page, scope) {
  // open read-only disclosures (perks modal, "show more") and return their text
  const out = [];
  const els = await page.locator(`${scope} button, ${scope} [role="button"], ${scope} a`).all();
  for (const el of els.slice(0, 60)) {
    let t = '';
    try { t = ((await el.innerText({ timeout: 500 })) || '').trim().replace(/\s+/g, ' '); } catch { continue; }
    if (!t || t.length > 40 || DENY_CLICK.test(t) || !SAFE_CLICK.test(t)) continue;
    const href = await el.getAttribute('href').catch(() => null);
    if (href && !href.startsWith('#')) continue; // never navigate via clicks
    try {
      await el.click({ timeout: 3000 });
      await page.waitForTimeout(1200);
      const dlg = page.locator('[role="dialog"], [aria-modal="true"]');
      if (await dlg.count()) {
        out.push({ trigger: t, text: (await dlg.first().innerText()).trim() });
        await page.keyboard.press('Escape');
        await page.waitForTimeout(500);
      }
    } catch { /* ignore non-interactive */ }
  }
  return out;
}

async function collectSearch(page) {
  await page.goto(SEARCH_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(8000);
  if (await loggedOut(page)) return null;
  const ids = new Map();
  let stable = 0, last = -1;
  for (let i = 0; i < 60 && stable < 3; i++) {
    const found = await page.$$eval('a[href*="/partners/hotels/"]', as => as.map(a => ({ href: a.href, text: (a.innerText || '').trim().slice(0, 400) })));
    for (const f of found) {
      const m = f.href.match(/\/partners\/hotels\/([0-9a-f-]{36})/i);
      if (m && !ids.has(m[1])) ids.set(m[1], { portal_id: m[1], card_text: f.text });
      else if (m && f.text.length > (ids.get(m[1]).card_text || '').length) ids.get(m[1]).card_text = f.text;
    }
    // pagination: a "next" / "load more" control, read-only
    const more = page.getByRole('button', { name: /load more|show more|next/i });
    if (await more.count()) { try { await more.first().click({ timeout: 3000 }); await pause(); } catch { } }
    await page.mouse.wheel(0, 4000);
    await page.evaluate(() => document.querySelectorAll('[class*="scroll"], main, [role="feed"], [role="list"]').forEach(e => e.scrollBy(0, 4000)));
    await page.waitForTimeout(1500);
    stable = ids.size === last ? stable + 1 : 0; last = ids.size;
  }
  const countText = await page.locator('text=/\\d+\\s+(hotels|results|properties)/i').first().innerText().catch(() => '');
  return { ids: [...ids.values()], reported_count_text: countText };
}

async function readDetail(page, id) {
  const url = `${PORTAL}/partners/hotels/${id}?${QS}`;
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(6000);
  if (await loggedOut(page)) return { portal_id: id, error: 'login_needed' };
  const rec = await page.evaluate(() => {
    const txt = e => (e ? (e.innerText || '').trim().replace(/\n{3,}/g, '\n\n') : '');
    const h1 = document.querySelector('h1');
    const programs = [...document.querySelectorAll('a[href*="program="], [role="tab"]')]
      .map(a => ({ label: txt(a).slice(0, 120), href: a.href || null, selected: a.getAttribute('aria-selected') === 'true' || a.getAttribute('aria-current') === 'page' }))
      .filter(p => p.label);
    const badges = [...document.querySelectorAll('[class*="badge" i], [class*="chip" i], [class*="tag" i], [class*="pill" i]')]
      .map(txt).filter(t => t && t.length < 60);
    const blocks = [...document.querySelectorAll('section, article, [class*="card" i], li')]
      .map(txt).filter(t => /perk|benefit|credit|upgrade|breakfast|amenit|promotion|offer|% off|valid|book by|stay by|blackout|minimum stay/i.test(t) && t.length < 1500);
    return {
      name: txt(h1),
      address: txt(document.querySelector('address, [class*="address" i]')).slice(0, 300),
      programs, badges: [...new Set(badges)],
      perk_promo_blocks: [...new Set(blocks)].slice(0, 40),
      page_text: txt(document.querySelector('main') || document.body).slice(0, 20000),
    };
  });
  rec.disclosures = await safeClicks(page, 'main');
  // each program tab: read the perks for that program (navigation by URL, not by clicking)
  rec.program_views = [];
  const seen = new Set();
  for (const p of rec.programs) {
    if (!p.href || !/program=/.test(p.href) || seen.has(p.href)) continue;
    seen.add(p.href);
    await pause();
    await page.goto(p.href, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(5000);
    const view = await page.evaluate(() => [...document.querySelectorAll('section, article, [class*="card" i], li')]
      .map(e => (e.innerText || '').trim()).filter(t => /perk|benefit|credit|upgrade|breakfast|promotion|offer|% off|valid|book by|stay by/i.test(t) && t.length < 1500));
    rec.program_views.push({ program: p.label, url: p.href, blocks: [...new Set(view)].slice(0, 30), disclosures: await safeClicks(page, 'main') });
  }
  return { portal_id: id, url, fetched_at: new Date().toISOString(), ...rec };
}

async function readPromotions(page) {
  // Discover the supplier promotions/deals feed from portal navigation instead of guessing a path.
  await page.goto(`${PORTAL}/partners`, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(5000);
  if (await loggedOut(page)) return { error: 'login_needed' };
  const links = await page.$$eval('a[href]', as => as.map(a => ({ href: a.href, text: (a.innerText || '').trim() })));
  const feeds = [...new Map(links.filter(l => l.href.startsWith('https://advisor.fora.travel') && /promotion|deal|offer/i.test(l.text + ' ' + l.href)).map(l => [l.href, l])).values()].slice(0, 5);
  const out = { discovered_feeds: feeds, items: [] };
  for (const f of feeds) {
    await pause();
    await page.goto(f.href, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(6000);
    const items = await page.evaluate(() => [...document.querySelectorAll('article, li, [class*="card" i]')]
      .map(e => (e.innerText || '').trim()).filter(t => t.length > 20 && t.length < 3000));
    for (const t of new Set(items)) if (/assisi|umbria|perugia|italy|italia/i.test(t)) out.items.push({ feed: f.href, text: t });
  }
  if (!feeds.length) out.note = 'no promotions/deals link found in portal navigation; set FORA_PROMO_URL to the feed URL';
  if (process.env.FORA_PROMO_URL) {
    await pause();
    await page.goto(process.env.FORA_PROMO_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(6000);
    const items = await page.evaluate(() => [...document.querySelectorAll('article, li, [class*="card" i]')].map(e => (e.innerText || '').trim()));
    for (const t of new Set(items)) if (/assisi|umbria/i.test(t)) out.items.push({ feed: process.env.FORA_PROMO_URL, text: t });
  }
  return out;
}

function diff(prev, cur) {
  const key = r => r.portal_id;
  const P = new Map((prev?.listings || []).map(r => [key(r), r]));
  const C = new Map(cur.listings.map(r => [key(r), r]));
  const sig = r => JSON.stringify({ n: r.name, b: r.badges, p: (r.programs || []).map(x => x.label), k: r.perk_promo_blocks, v: (r.program_views || []).map(v => v.blocks), d: (r.disclosures || []).map(d => d.text) });
  const changed = [];
  for (const [id, r] of C) if (P.has(id) && sig(P.get(id)) !== sig(r)) changed.push({ portal_id: id, name: r.name });
  return {
    previous: prev?.date || null, current: cur.date,
    added: [...C.keys()].filter(k => !P.has(k)).map(k => ({ portal_id: k, name: C.get(k).name })),
    removed: [...P.keys()].filter(k => !C.has(k)).map(k => ({ portal_id: k, name: P.get(k).name })),
    changed,
    promotions_changed: JSON.stringify(prev?.promotions?.items || []) !== JSON.stringify(cur.promotions?.items || []),
  };
}

(async () => {
  fs.mkdirSync(PROFILE, { recursive: true });
  const headless = !(args.has('--login') || args.has('--headed'));
  const ctx = await chromium.launchPersistentContext(PROFILE, { channel: 'chrome', headless, viewport: { width: 1400, height: 1000 } });
  const page = ctx.pages()[0] || await ctx.newPage();
  try {
    if (args.has('--login')) {
      await page.goto(`${PORTAL}/partners/hotels`, { waitUntil: 'domcontentloaded' });
      log('Sign in to the Fora Advisor Portal in the opened window. Waiting up to 30 minutes…');
      writeStatus({ status: 'waiting_for_login' });
      const until = Date.now() + 30 * 60 * 1000;
      let ok = false;
      while (Date.now() < until) {
        try { await page.waitForTimeout(5000); } catch { break; } // window closed by the user
        if (!(await loggedOut(page)) && /\/partners/.test(page.url())) { ok = true; }
        if (ok) { log('Logged in.'); writeStatus({ status: 'logged_in' }); break; }
      }
      if (!ok) { writeStatus({ status: 'login_needed', note: 'login window closed or timed out without sign-in' }); log('LOGIN NEEDED'); }
      await ctx.close().catch(() => { }); return;
    }
    log('search', SEARCH_URL);
    const s = await collectSearch(page);
    if (!s) { writeStatus({ status: 'login_needed' }); log('LOGIN NEEDED'); await ctx.close(); process.exit(2); }
    log(`found ${s.ids.length} listings (${s.reported_count_text || 'no count text'})`);
    const listings = [];
    for (const item of s.ids) {
      await pause();
      const d = await readDetail(page, item.portal_id);
      if (d.error === 'login_needed') { writeStatus({ status: 'login_needed', partial: listings.length }); await ctx.close(); process.exit(2); }
      listings.push({ ...d, card_text: item.card_text });
      log('read', item.portal_id, d.name);
    }
    await pause();
    const promotions = await readPromotions(page);
    const snap = { date: today, search_url: SEARCH_URL, reported_count_text: s.reported_count_text, listing_count: listings.length, listings, promotions };
    fs.mkdirSync(SNAP, { recursive: true });
    const prevFile = fs.readdirSync(SNAP).filter(f => /^fora_\d{4}-\d{2}-\d{2}\.json$/.test(f) && f !== `fora_${today}.json`).sort().pop();
    const prev = prevFile ? JSON.parse(fs.readFileSync(path.join(SNAP, prevFile))) : null;
    fs.writeFileSync(path.join(SNAP, `fora_${today}.json`), JSON.stringify(snap, null, 2));
    const d = diff(prev, snap);
    fs.writeFileSync(path.join(SNAP, `fora_${today}_diff.json`), JSON.stringify(d, null, 2));
    writeStatus({ status: 'ok', listings: listings.length, added: d.added.length, removed: d.removed.length, changed: d.changed.length });
    log('done', JSON.stringify({ listings: listings.length, added: d.added.length, removed: d.removed.length, changed: d.changed.length }));
  } catch (e) {
    writeStatus({ status: 'error', error: String(e).slice(0, 500) });
    log('ERROR', e); process.exitCode = 1;
  } finally {
    await ctx.close().catch(() => { });
  }
})();
