/**
 * SOTA downloader (AQ-18, AQ-20, AQ-26 to AQ-28). Google Apps Script, installed once by the researcher.
 *
 * A timer runs `tick` every 10 minutes on Google's servers. It looks for requests that the
 * coordinator leaves in  SOTA reviews/_downloader/requests , fetches the legal open copies, and
 * writes the files and a result into the study's folder. Nothing has to be started for a study.
 *
 *   SOTA reviews/_downloader/requests/<request>.json   written by the coordinator
 *   SOTA reviews/_downloader/done/                     requests already finished
 *   SOTA reviews/_downloader/status.json               last time the downloader ran
 *   <study>/documents/_incoming/<record_id>.pdf        a file obtained (plus .partNNofMM if large)
 *   <study>/logs/downloader/<request>.json             progress and result, one entry per record
 *   SOTA reviews/_inbox/_parts/                        parts of large files the researcher sent
 *
 * It asks for no password, signs in nowhere, says who it is in every request, and never works
 * around a block: a blocked request is made once more, at least 60 seconds later, and no more.
 * It only downloads; the coordinator checks that each file is the right document.
 */
const VERSION = '1.0';
const ROOT_NAME = 'SOTA reviews';
const BUDGET_MS = 4.2 * 60 * 1000;   // Google stops a run at 6 minutes
const PAUSE_MS = 3000;               // between two requests for files
const RETRY_WAIT_MS = 60 * 1000;     // before the second attempt after a block
const WHOLE_LIMIT = 9 * 1024 * 1024; // the storage connector takes files up to 10 MB
const PART_BYTES = 8 * 1024 * 1024;
const MAX_FILE = 48 * 1024 * 1024;   // Google's limit for one file in a script is 50 MB
const MAX_LINKS = 8;                 // links tried in one route
const ROUTES = [5, 1, 2, 3, 4];      // links found by the search agent first: they need no lookup
const BLOCK_STATUS = [401, 403, 429, 503];
const BLOCK_TEXT = /just a moment|captcha-delivery|are you a robot|verify you are (a )?human|unusual traffic/i;
const OPEN_PAGE = /creativecommons\.org\/(licenses|publicdomain)\/|citation_fulltext_world_readable|["']isAccessibleForFree["']\s*:\s*["']?true/i;

/* ------------------------------------------------------------------ installation */

/** Run this once. It creates the folders and the timer. Running it again is safe. */
function install() {
  const root = rootFolder_();
  const base = folder_(root, '_downloader');
  folder_(base, 'requests');
  folder_(base, 'done');
  folder_(root, '_inbox');
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('tick').timeBased().everyMinutes(10).create();
  status_(base, 'installed');
  console.log('Listo: el descargador quedó instalado y revisa la carpeta cada 10 minutos.');
}

/** Run this to stop the downloader. The files stay. */
function uninstall() {
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  console.log('El descargador quedó detenido.');
}

/* ------------------------------------------------------------------ timer */

function tick() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) return;
  try {
    const deadline = Date.now() + BUDGET_MS;
    const root = rootFolder_();
    const base = folder_(root, '_downloader');
    status_(base, 'running');
    splitInbox_(root, deadline);
    const more = work_(root, base, deadline);
    status_(base, more ? 'working' : 'idle');
    continueSoon_(more);
  } finally {
    lock.releaseLock();
  }
}

/** With work left, run again in a minute instead of waiting for the 10-minute timer. */
function continueSoon_(more) {
  ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === 'tickAgain').forEach(t => ScriptApp.deleteTrigger(t));
  if (more) ScriptApp.newTrigger('tickAgain').timeBased().after(60 * 1000).create();
}

function tickAgain() { tick(); }

function work_(root, base, deadline) {
  const done = folder_(base, 'done');
  const files = [];
  const it = folder_(base, 'requests').getFiles();
  while (it.hasNext()) files.push(it.next());
  files.sort((a, b) => a.getName() < b.getName() ? -1 : 1);
  for (const f of files) {
    if (!/\.json$/.test(f.getName())) continue;
    if (Date.now() > deadline) return true;
    let finished = true;
    try {
      finished = request_(root, f.getName(), JSON.parse(f.getBlob().getDataAsString()), deadline);
    } catch (e) { // a passing Drive error is tried again; the third time the request is refused
      const props = PropertiesService.getScriptProperties(), key = 'failed_' + f.getId();
      const n = Number(props.getProperty(key) || 0) + 1;
      props.setProperty(key, String(n));
      if (n < 3) continue;
      done.createFile(f.getName() + '.error.txt', String(e.message || e), 'text/plain');
    }
    if (!finished) return true;
    f.moveTo(done);
  }
  return false;
}

/** Work on one request until it is finished (true) or the time is up (false). */
function request_(root, name, req, deadline) {
  const run = DriveApp.getFolderById(req.run_folder_id);
  if (!childOf_(run, root)) throw new Error('the study folder is not inside ' + ROOT_NAME);
  const out = resultFile_(folder_(folder_(run, 'logs'), 'downloader'), name);
  const st = out.state || {
    request: name, run_id: req.run_id, state: 'running', sites: { first: {}, stopped: [] }, moves: [],
    items: (req.items || []).map(q => ({
      record_id: q.record_id, status: 'pending', starts: 0, routes: [], listed: false,
      tried: (q.skip_urls || []).slice(), attempts: [], blocked: [], errors: [], file: null,
    })),
  };
  const save = () => { st.updated_at = new Date().toISOString(); out.file.setContent(JSON.stringify(st)); };
  if (!st.moved) { st.moves = moves_(root, run, req.moves || []); st.moved = true; save(); }
  const asked = {};
  (req.items || []).forEach(q => { asked[q.record_id] = q; });
  const ctx = { sites: st.sites, email: req.email, deadline: deadline, run: run };

  for (const item of st.items.filter(i => i.status === 'pending')) {
    if (Date.now() > deadline) { save(); return false; }
    item.starts += 1;
    if (item.starts > 4) { item.status = 'not_obtained'; item.errors.push('stopped: it took too long'); save(); continue; }
    save();
    if (!firstPass_(item, asked[item.record_id], ctx)) { save(); return false; }
    save();
  }
  // Second and last attempt of each blocked request (AQ-20)
  for (const item of st.items.filter(i => i.status === 'blocked')) {
    while (item.blocked.length && item.status === 'blocked') {
      const b = item.blocked[0];
      const wait = RETRY_WAIT_MS - (Date.now() - b.at);
      if (Date.now() + Math.max(wait, 0) > deadline) { save(); return false; }
      if (wait > 0) Utilities.sleep(wait);
      item.blocked.shift();
      const got = tryLinks_(item, [b.url], b.route, 2, ctx);
      if (got) keep_(item, got, ctx);
      save();
    }
    if (item.status === 'blocked') { item.status = 'not_obtained'; save(); }
  }
  st.state = 'done';
  save();
  return true;
}

/* ------------------------------------------------------------------ one document */

/** Routes of AQ-28 in turn. False when the time is up: it goes on from there next time. */
function firstPass_(item, q, ctx) {
  const doi = q.doi || '';
  const finders = q.public_file ? { 0: () => [q.url] } : {
    5: () => q.oa_links || [],
    1: () => doi ? openIndexes_(doi, ctx.email, item.errors) : [],
    2: () => q.url ? [q.url] : (doi ? ['https://doi.org/' + doi] : []),
    3: () => doi ? crossref_(doi, item.errors) : [],
    4: () => titleSearch_(q.title || '', item.errors),
  };
  for (const route of (q.public_file ? [0] : ROUTES)) {
    if (item.routes.indexOf(route) >= 0) continue;
    if (Date.now() > ctx.deadline) return false;
    const links = unique_(finders[route]()).filter(u => /^https?:\/\//i.test(u));
    if (links.length && route !== 2) item.listed = true; // the publisher's page alone is not a free copy
    const got = links.length ? tryLinks_(item, links, route, 1, ctx) : null;
    if (ctx.timeUp) return false;
    item.routes.push(route);
    if (got) { keep_(item, got, ctx); return true; }
  }
  item.status = item.blocked.length ? 'blocked' : 'not_obtained';
  return true;
}

/** Try links and the PDF links their pages declare. Every attempt is recorded. */
function tryLinks_(item, links, route, n, ctx) {
  const queue = links.slice();
  let count = 0;
  while (queue.length && count < MAX_LINKS) {
    if (Date.now() > ctx.deadline) { ctx.timeUp = true; return null; }
    const url = queue.shift();
    if (n === 1 && item.tried.indexOf(url) >= 0) continue;
    if (n === 1 || item.tried.indexOf(url) < 0) item.tried.push(url);
    count += 1;
    const r = get_(url, ctx);
    item.attempts.push({ n: n, route: route, url: url, result: r.message, at: new Date().toISOString() });
    if (r.kind === 'pdf') return { bytes: r.bytes, url: url, route: route };
    if (r.kind === 'page' && (route !== 2 || OPEN_PAGE.test(r.text))) {
      queue.unshift.apply(queue, pdfLinks_(r.text, r.url).filter(u => item.tried.indexOf(u) < 0));
    }
    if (r.kind === 'block' && n === 1) item.blocked.push({ url: url, route: route, at: Date.now() });
    Utilities.sleep(PAUSE_MS);
  }
  return null;
}

/** One request for a file or page. kind: pdf, page, other, error, block, stopped. */
function get_(url, ctx) {
  const site = site_(url);
  if (ctx.sites.stopped.indexOf(site) >= 0) return { kind: 'stopped', message: 'not tried: site stopped after a second block' };
  let r, at = url;
  try {
    for (let hop = 0; ; hop++) { // follow redirects here, to know the address of the final page
      r = UrlFetchApp.fetch(at, { muteHttpExceptions: true, followRedirects: hop >= 8, headers: agent_(ctx.email) });
      const loc = header_(r, 'location');
      if (hop >= 8 || r.getResponseCode() < 300 || r.getResponseCode() > 399 || !loc) break;
      at = resolve_(loc, at);
    }
  } catch (e) {
    return { kind: 'error', message: 'no answer: ' + String(e.message || e).slice(0, 120) };
  }
  const code = r.getResponseCode();
  const bytes = r.getContent();
  if (bytes.length > 4 && bytes[0] === 0x25 && bytes[1] === 0x50 && bytes[2] === 0x44 && bytes[3] === 0x46) {
    delete ctx.sites.first[site];
    return { kind: 'pdf', message: 'PDF', bytes: bytes };
  }
  const text = r.getContentText();
  if (BLOCK_STATUS.indexOf(code) >= 0 || BLOCK_TEXT.test(text.slice(0, 3000))) {
    const first = ctx.sites.first[site];
    if (first && Date.now() - first >= RETRY_WAIT_MS) ctx.sites.stopped.push(site);
    if (!first) ctx.sites.first[site] = Date.now();
    return { kind: 'block', message: 'HTTP ' + code + ', block or bot check' };
  }
  delete ctx.sites.first[site];
  const page = code === 200 && /html/i.test(header_(r, 'content-type'));
  return { kind: page ? 'page' : 'other', message: 'HTTP ' + code + ', not a PDF', text: text, url: at };
}

function keep_(item, got, ctx) {
  const dir = folder_(folder_(ctx.run, 'documents'), '_incoming');
  const name = item.record_id.replace(/[^\w.-]/g, '_') + '.pdf';
  const old = dir.getFilesByName(name);
  while (old.hasNext()) old.next().setTrashed(true); // an earlier copy this script saved
  const f = dir.createFile(Utilities.newBlob(got.bytes, 'application/pdf', name));
  item.file = { id: f.getId(), name: name, size: got.bytes.length, parts: parts_(dir, name, got.bytes) };
  item.status = 'downloaded';
  item.url = got.url;
  item.route = got.route;
  item.blocked = [];
}

/* ------------------------------------------------------------------ large files (AQ-26) */

function parts_(dir, name, bytes) {
  if (bytes.length <= WHOLE_LIMIT) return [];
  const total = Math.ceil(bytes.length / PART_BYTES);
  const two = n => ('0' + n).slice(-2);
  const out = [];
  for (let i = 0; i < total; i++) {
    const part = name + '.part' + two(i + 1) + 'of' + two(total);
    const old = dir.getFilesByName(part);
    while (old.hasNext()) old.next().setTrashed(true);
    const f = dir.createFile(Utilities.newBlob(bytes.slice(i * PART_BYTES, (i + 1) * PART_BYTES), 'application/octet-stream', part));
    out.push({ id: f.getId(), name: part });
  }
  return out;
}

/** Files over 10 MB that the researcher put in _inbox: leave them there and add their parts. */
function splitInbox_(root, deadline) {
  const inbox = folder_(root, '_inbox');
  const props = PropertiesService.getScriptProperties();
  const it = inbox.getFiles();
  while (it.hasNext() && Date.now() < deadline) {
    const f = it.next();
    const key = 'split_' + f.getId();
    if (!/\.pdf$/i.test(f.getName()) || f.getSize() <= WHOLE_LIMIT || props.getProperty(key)) continue;
    if (f.getSize() > MAX_FILE) { props.setProperty(key, 'too large'); continue; }
    parts_(folder_(inbox, '_parts'), f.getName(), f.getBlob().getBytes());
    props.setProperty(key, 'done');
  }
}

/* ------------------------------------------------------------------ filing, asked by the coordinator */

/** Rename and file documents already checked. Only files of _inbox or of this study's _incoming. */
function moves_(root, run, moves) {
  const docs = folder_(run, 'documents');
  const from = [folder_(root, '_inbox').getId(), folder_(docs, '_incoming').getId()];
  return moves.map(m => {
    try {
      const f = DriveApp.getFileById(m.file_id);
      const parents = f.getParents();
      if (!parents.hasNext() || from.indexOf(parents.next().getId()) < 0) throw new Error('not an inbox or incoming file');
      if (m.to === 'already_in_study') f.moveTo(folder_(folder_(root, '_inbox'), 'already_in_study'));
      else { f.setName(m.name); f.moveTo(docs); }
      return { file_id: m.file_id, ok: true };
    } catch (e) {
      return { file_id: m.file_id, ok: false, error: e.message };
    }
  });
}

/* ------------------------------------------------------------------ where copies are listed (AQ-28) */

function openIndexes_(doi, email, errors) { // route 1
  const pdfs = [], pages = [];
  const u = json_('https://api.unpaywall.org/v2/' + encodeURIComponent(doi) + '?email=' + encodeURIComponent(email), errors);
  [u.best_oa_location].concat(u.oa_locations || []).filter(Boolean).forEach(l => {
    if (l.url_for_pdf) pdfs.push(l.url_for_pdf);
    if (l.url_for_landing_page) pages.push(l.url_for_landing_page);
  });
  const o = json_('https://api.openalex.org/works/doi:' + encodeURIComponent(doi) + '?mailto=' + encodeURIComponent(email), errors);
  [o.best_oa_location].concat(o.locations || []).filter(l => l && l.is_oa).forEach(l => {
    if (l.pdf_url) pdfs.push(l.pdf_url);
    if (l.landing_page_url) pages.push(l.landing_page_url);
  });
  return pdfs.concat(pages);
}

function crossref_(doi, errors) { // route 3: only under a Creative Commons licence
  const m = json_('https://api.crossref.org/works/' + encodeURIComponent(doi), errors).message || {};
  if (!(m.license || []).some(x => /creativecommons\.org/.test(x.URL || ''))) return [];
  return (m.link || []).filter(x => x.URL && !/xml|plain/.test(x['content-type'] || '')).map(x => x.URL);
}

function titleSearch_(title, errors) { // route 4
  if (words_(title).split(' ').length < 3) return [];
  const out = [], phrase = '"' + title.replace(/"/g, ' ') + '"', enc = encodeURIComponent;
  const same = t => sameTitle_(t, title);
  let j = json_('https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=core&pageSize=5&query=' + enc('TITLE:' + phrase), errors);
  ((j.resultList || {}).result || []).filter(h => same(h.title)).forEach(h =>
    ((h.fullTextUrlList || {}).fullTextUrl || []).filter(x => /^(OA|F)$/.test(x.availabilityCode) && /^(pdf|html)$/.test(x.documentStyle))
      .forEach(x => out.push(x.url)));
  j = json_('https://api.semanticscholar.org/graph/v1/paper/search/match?fields=title,openAccessPdf&query=' + enc(title), errors);
  (j.data || []).filter(h => same(h.title) && h.openAccessPdf && h.openAccessPdf.url).forEach(h => out.push(h.openAccessPdf.url));
  j = json_('https://zenodo.org/api/records?size=5&q=' + enc('title:' + phrase), errors);
  ((j.hits || {}).hits || []).filter(h => same((h.metadata || {}).title)).forEach(h =>
    (h.files || []).filter(x => /\.pdf$/i.test(x.key || '') && x.links && x.links.self).forEach(x => out.push(x.links.self)));
  j = json_('https://doaj.org/api/search/articles/' + enc('bibjson.title:' + phrase), errors);
  (j.results || []).filter(h => same((h.bibjson || {}).title)).forEach(h =>
    (h.bibjson.link || []).filter(x => x.type === 'fulltext' && x.url).forEach(x => out.push(x.url)));
  j = json_('https://api.osf.io/v2/preprints/?' + enc('filter[title]') + '=' + enc(title), errors);
  (j.data || []).filter(h => h.id && same((h.attributes || {}).title)).forEach(h => out.push('https://osf.io/' + h.id + '/download'));
  const x = text_('https://export.arxiv.org/api/query?max_results=5&search_query=' + enc('ti:' + phrase), errors);
  (x.match(/<entry>[\s\S]*?<\/entry>/g) || []).forEach(e => {
    const t = (e.match(/<title>([\s\S]*?)<\/title>/) || [])[1], id = (e.match(/arxiv\.org\/abs\/([^<\s]+)/) || [])[1];
    if (id && same(t)) out.push('https://arxiv.org/pdf/' + id);
  });
  return out;
}

/** An index that does not answer is recorded: it is not the same as "no copy". */
function text_(url, errors) {
  const host = (url.match(/^https?:\/\/([^\/]+)/) || [])[1];
  try {
    const r = UrlFetchApp.fetch(url, { muteHttpExceptions: true, headers: agent_('') });
    if (r.getResponseCode() === 404) return '';
    if (r.getResponseCode() !== 200) throw new Error('HTTP ' + r.getResponseCode());
    return r.getContentText();
  } catch (e) {
    errors.push(host + ': ' + String(e.message || e).slice(0, 80));
    return '';
  }
}

function json_(url, errors) {
  const t = text_(url, errors);
  try { return (t && JSON.parse(t)) || {}; } catch (e) { errors.push(url.split('/')[2] + ': not JSON'); return {}; }
}

/* ------------------------------------------------------------------ small helpers */

function pdfLinks_(html, base) {
  const found = [];
  (html.match(/<meta[^>]+>/gi) || []).filter(m => /name=["']citation_pdf_url["']/i.test(m)).forEach(m => {
    const c = m.match(/content=["']([^"']+)["']/i);
    if (c) found.push(c[1]);
  });
  const re = /href=["']([^"']+?(?:\.pdf|\/bitstream\/[^"']+|\/download\/[^"']+))["']/gi;
  let m;
  while ((m = re.exec(html))) found.push(m[1]);
  return unique_(found.map(u => resolve_(u.replace(/&amp;/g, '&'), base))).slice(0, 5);
}

function resolve_(link, base) {
  if (/^https?:\/\//i.test(link)) return link;
  const b = base.match(/^(https?:)\/\/([^\/?#]+)([^?#]*)/i);
  if (link.indexOf('//') === 0) return b[1] + link;
  if (link[0] === '/') return b[1] + '//' + b[2] + link;
  if (link[0] === '?') return b[1] + '//' + b[2] + b[3] + link;
  const path = (b[3] || '/').replace(/[^\/]*$/, '').split('/').slice(1, -1);
  link.split('/').forEach(s => { if (s === '..') path.pop(); else if (s !== '.') path.push(s); });
  return b[1] + '//' + b[2] + '/' + path.join('/');
}

/** A DOI link leads to its publisher, so the DOI prefix stands for the publisher. */
function site_(url) {
  const m = url.match(/^https?:\/\/([^\/?#]+)\/?([^\/?#]*)/i);
  const host = m[1].toLowerCase();
  return /(^|\.)doi\.org$/.test(host) ? host + '/' + m[2] : host;
}

function words_(t) {
  return String(t || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
}

function sameTitle_(a, b) {
  a = words_(a); b = words_(b);
  if (!a || !b) return false;
  if (a === b) return true;
  if (Math.abs(a.length - b.length) > 0.06 * Math.max(a.length, b.length)) return false;
  let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const row = [i];
    for (let j = 1; j <= b.length; j++) {
      row[j] = Math.min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    prev = row;
  }
  return 1 - prev[b.length] / Math.max(a.length, b.length) >= 0.94;
}

function agent_(email) {
  return { 'User-Agent': 'sota-review-system/4 (research use' + (email ? '; mailto:' + email : '') + ')' };
}

function header_(r, name) {
  const h = r.getHeaders();
  const k = Object.keys(h).filter(x => x.toLowerCase() === name)[0];
  return k ? String(Array.isArray(h[k]) ? h[k][0] : h[k]) : '';
}

function unique_(list) { return list.filter((x, i) => x && list.indexOf(x) === i); }

function rootFolder_() {
  const props = PropertiesService.getScriptProperties();
  const id = props.getProperty('root');
  if (id) return DriveApp.getFolderById(id);
  const it = DriveApp.getRootFolder().getFoldersByName(ROOT_NAME);
  const f = it.hasNext() ? it.next() : DriveApp.getRootFolder().createFolder(ROOT_NAME);
  props.setProperty('root', f.getId());
  return f;
}

function folder_(parent, name) {
  const it = parent.getFoldersByName(name);
  return it.hasNext() ? it.next() : parent.createFolder(name);
}

function childOf_(folder, parent) {
  const it = folder.getParents();
  while (it.hasNext()) if (it.next().getId() === parent.getId()) return true;
  return false;
}

function resultFile_(dir, name) {
  const it = dir.getFilesByName(name);
  if (it.hasNext()) {
    const f = it.next();
    const st = JSON.parse(f.getBlob().getDataAsString());
    return { file: f, state: st.items ? st : null };
  }
  return { file: dir.createFile(name, '{}', 'application/json'), state: null };
}

function status_(base, state, detail) {
  const body = JSON.stringify({ version: VERSION, state: state, detail: detail || '', last_seen: new Date().toISOString() });
  const it = base.getFilesByName('status.json');
  if (it.hasNext()) it.next().setContent(body); else base.createFile('status.json', body, 'application/json');
}
