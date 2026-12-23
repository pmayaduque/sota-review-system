// Runs downloader/Code.gs in Node with small stand-ins for Google's services.
// Usage: node downloader_mock.js Code.gs SCENARIO.json  -> prints what ended up in "Drive".
const fs = require('fs'), vm = require('vm');
const sc = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
let clock = 1e12, ids = 0;
const all = {}, props = {}, calls = [], triggers = [];
const iter = a => { let i = 0; return { hasNext: () => i < a.length, next: () => a[i++] }; };
class File {
  constructor(name, bytes, parent) { this.id = 'f' + (++ids); this.name = name; this.bytes = bytes; this.parent = parent; all[this.id] = this; }
  getId() { return this.id; } getName() { return this.name; } setName(n) { this.name = n; }
  getSize() { return this.bytes.length; } getParents() { return iter([this.parent]); }
  getBlob() { return { getDataAsString: () => Buffer.from(this.bytes).toString(), getBytes: () => Array.from(this.bytes) }; }
  setContent(s) { this.bytes = Buffer.from(s); } moveTo(f) { this.parent = f; } setTrashed() { this.parent = null; }
}
class Folder {
  constructor(name, parent) { this.id = 'd' + (++ids); this.name = name; this.parent = parent; all[this.id] = this; }
  getId() { return this.id; } getParents() { return iter(this.parent ? [this.parent] : []); }
  kids(k) { return Object.values(all).filter(x => x instanceof k && x.parent === this); }
  getFiles() { return iter(this.kids(File)); } getFilesByName(n) { return iter(this.kids(File).filter(f => f.name === n)); }
  getFoldersByName(n) { return iter(this.kids(Folder).filter(f => f.name === n)); }
  createFolder(n) { return new Folder(n, this); }
  createFile(a, b) { return typeof a === 'string' ? new File(a, Buffer.from(b), this) : new File(a.name, a.bytes, this); }
}
const drive = new Folder('My Drive', null);
class Clock extends Date { constructor(...a) { super(...(a.length ? a : [clock])); } static now() { return clock; } }
const trig = h => { const t = { h, getHandlerFunction: () => h }; const b = { timeBased: () => b, everyMinutes: () => b, after: () => b, create: () => triggers.push(t) }; return b; };
const ctx = {
  console: { log() {} }, Date: Clock,
  DriveApp: { getRootFolder: () => drive, getFolderById: i => all[i], getFileById: i => all[i] },
  PropertiesService: { getScriptProperties: () => ({ getProperty: k => props[k] || null, setProperty: (k, v) => { props[k] = v; } }) },
  LockService: { getScriptLock: () => ({ tryLock: () => true, releaseLock() {} }) },
  ScriptApp: { getProjectTriggers: () => triggers.slice(), deleteTrigger: t => triggers.splice(triggers.indexOf(t), 1), newTrigger: trig },
  Utilities: { sleep: ms => { clock += ms; }, newBlob: (bytes, type, name) => ({ bytes: Buffer.from(bytes), name }) },
  UrlFetchApp: {
    fetch(url, opt) {
      clock += sc.fetch_ms || 1000;
      calls.push({ url, at: clock, agent: opt.headers['User-Agent'] });
      const key = Object.keys(sc.web).find(k => url.includes(k));
      let a = key ? sc.web[key] : { code: 404 };
      if (Array.isArray(a)) a = a.length > 1 ? a.shift() : a[0];
      if (a.error) throw new Error(a.error);
      let body = Buffer.from(a.json ? JSON.stringify(a.json) : a.text || '');
      if (a.pdf) body = Buffer.concat([Buffer.from('%PDF-1.7 '), Buffer.alloc(a.pdf, 65)]);
      return { getResponseCode: () => a.code || 200, getContent: () => body, getContentText: () => body.toString(),
               getHeaders: () => Object.assign({ 'Content-Type': a.pdf ? 'application/pdf' : 'text/html' }, a.headers) };
    },
  },
};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), ctx);
ctx.install();
const sub = (d, n) => { const i = d.getFoldersByName(n); return i.hasNext() ? i.next() : d.createFolder(n); };
const root = sub(drive, 'SOTA reviews'), study = sub(sc.outside ? drive : root, 'study'), inbox = sub(root, '_inbox');
(sc.inbox || []).forEach(f => new File(f.name, Buffer.alloc(f.size, 65), inbox));
const req = sc.request;
req.run_folder_id = study.id;
(req.moves || []).forEach(m => { m.file_id = Object.values(all).find(f => f.name === m.file_id).id; });
new File('r01.json', Buffer.from(JSON.stringify(req)), sub(sub(root, '_downloader'), 'requests'));
let ticks = 0;
do { ctx.tick(); ticks++; clock += 60000; } while (ticks < 40 && triggers.some(t => t.h === 'tickAgain'));
for (let i = 0; i < (sc.extra_ticks || 0); i++) ctx.tick();
const path = f => (f.parent && f.parent !== drive ? path(f.parent) + '/' : '') + f.name;
const files = Object.values(all).filter(f => f instanceof File && f.parent);
const result = files.find(f => path(f) === 'SOTA reviews/study/logs/downloader/r01.json');
console.log(JSON.stringify({ ticks, calls, timers: triggers.map(t => t.h),
  texts: Object.fromEntries(files.filter(f => /logs\/downloader/.test(path(f))).map(f => [path(f), Buffer.from(f.bytes).toString()])),
  files: files.map(f => ({ path: path(f), size: f.bytes.length })), result: result ? JSON.parse(result.getBlob().getDataAsString()) : null }));
