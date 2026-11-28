import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { runDailyBackup, loadCompany } from '../src/backup.mjs';
import { storeFromHtml } from '../src/engine.mjs';
import { makeGuard } from '../src/guard.mjs';
import { makeFakeGoogle } from '../src/fakeGoogle.mjs';
import { loadConfig } from '../src/config.mjs';

// the app under test (it carries the company builders inside /*SHEETS*/)
let html = fs.readFileSync(new URL('../../app/artifact/index.html', import.meta.url), 'utf8');
const base = storeFromHtml(html);
const cfg = loadConfig({ BACKUP_FOLDER_ID: 'FOLDER', DENY_SHEET_IDS: 'INVOICE' });
const quiet = { log: () => {}, sleep: async () => {} };
const mk = () => { const gapi = makeFakeGoogle({ folderId: 'FOLDER' }); return { gapi, guard: makeGuard({ cfg, gapi }) }; };
const seeded = () => {
  const s = JSON.parse(JSON.stringify(base));
  s.billing = { settings: {}, customers: [{ id: 'c1', name: 'Smith Family' }], invoices: [{ id: 'iv1', no: 'EC-0001', status: 'sent', customerId: 'c1', date: '2026-10-01', lines: [{ desc: 'Cabinets', qty: 2, rate: 1500 }], payments: [{ id: 'p', date: '2026-10-05', amt: 1000 }], hist: [] }] };
  s.coPays = [{ id: 'k1', date: '2026-10-03', vendor: 'Rona', cat: 'Tools', amt: 120.5, gst: 5.74 }];
  s.vendors = []; s.vendorAlias = {};
  return s;
};
const company = (res) => res.find((r) => r.id === 'company');

test('company builders are found in the app', () => {
  const co = loadCompany(html);
  assert.ok(co && typeof co.buildCompanySheets === 'function');
  assert.equal(co.coBackupInfo(base).has, false);
  assert.equal(co.coBackupInfo(seeded()).has, true);
});

test('daily backup: no company data -> company sheet skipped, nothing created', async () => {
  const { gapi, guard } = mk();
  const res = await runDailyBackup({ store: base, appHtml: html, gapi, guard, cfg, now: new Date('2026-11-27T05:37:00Z'), ...quiet });
  assert.equal(company(res).status, 'skipped');
  assert.ok(!Object.values(gapi.books).some((b) => b.name === 'Company – backup'));
});

test('daily backup: company sheet made in the Company folder, written in place, skipped when unchanged', async () => {
  const { gapi, guard } = mk();
  const s = seeded(), now = new Date('2026-11-27T05:37:00Z');
  const res = await runDailyBackup({ store: s, appHtml: html, gapi, guard, cfg, now, ...quiet });
  const c = company(res);
  assert.equal(c.status, 'backed up', JSON.stringify(res));
  assert.equal(res.filter((r) => r.status === 'failed').length, 0, JSON.stringify(res));
  const folder = Object.entries(gapi.books).find(([, b]) => b.name === 'Company');
  const sheet = Object.entries(gapi.books).find(([, b]) => b.name === 'Company – backup');
  assert.ok(folder && sheet);
  assert.deepEqual(folder[1].parents, ['FOLDER']);
  assert.deepEqual(sheet[1].parents, [folder[0]]);
  const b = sheet[1], titles = b.tabs.map((t) => t.title);
  for (const t of ['Read me', 'Customer invoices', 'Invoice lines', 'Customer payments', 'Customers', 'Company payments', 'Vendors', 'Payables', 'Backup log']) assert.ok(titles.includes(t), t);
  assert.deepEqual(b.cells.get('Customer invoices|2').slice(7, 12), [3000, 150, 3150, 1000, 2150]);
  assert.equal(b.log.length, 1);
  // same data again a day later -> skipped (store id remembered by the app normally; here found again by search)
  const s2 = { ...s, coSheet: sheet[0] };
  const r2 = await runDailyBackup({ store: s2, appHtml: html, gapi, guard, cfg, now: new Date(now.getTime() + 24 * 3600000), ...quiet });
  assert.equal(company(r2).status, 'skipped', JSON.stringify(company(r2)));
  // a change -> written again in place (no tab added or deleted)
  const n = b.tabs.length;
  s2.coPays = [...s2.coPays, { id: 'k2', date: '2026-11-02', vendor: 'Rona', cat: 'Tools', amt: 80, gst: 3.81 }];
  const r3 = await runDailyBackup({ store: s2, appHtml: html, gapi, guard, cfg, now: new Date(now.getTime() + 48 * 3600000), ...quiet });
  assert.equal(company(r3).status, 'backed up');
  assert.equal(b.tabs.length, n);
  assert.equal(b.log.length, 2);
  assert.equal(b.cells.get('Company payments|4')[3], 200.5);
});

test('guard: sheets in a backup sub-folder are writable; folders, snapshots and trash are tightly limited', async () => {
  const { gapi, guard } = mk();
  const sub = gapi.book('SUB'); sub.name = 'Daily snapshots'; sub.parents = ['FOLDER'];
  const co = gapi.book('COF'); co.name = 'Company'; co.parents = ['FOLDER'];
  const cs = gapi.book('CS'); cs.name = 'Company – backup'; cs.parents = ['COF']; cs.tabs.push({ sheetId: 201, title: 'Customer invoices' });
  const deep = gapi.book('DEEP'); deep.parents = ['CS'];
  const snap = gapi.book('SN1'); snap.name = 'planner-snapshot-2026-10-01-2237.json'; snap.parents = ['SUB'];
  const other = gapi.book('OT'); other.name = 'notes.json'; other.parents = ['SUB'];
  const denied = (p) => assert.rejects(p, (e) => e.code === 'denied');
  await guard.check('Google Sheets', 'update_values', { spreadsheetId: 'CS', range: "'Customer invoices'!A1:B2", values: [] });
  await denied(guard.check('Google Sheets', 'update_values', { spreadsheetId: 'DEEP', range: "'X'!A1:B2", values: [] }));
  await denied(guard.check('Google Sheets', 'update_spreadsheet', { spreadsheetId: 'CS', requests: [{ deleteSheet: { sheetId: 201 } }] }));
  await guard.check('Google Drive', 'create_file', { title: 'Company', contentMimeType: 'application/vnd.google-apps.folder', parentId: 'FOLDER' });
  await denied(guard.check('Google Drive', 'create_file', { title: 'x', contentMimeType: 'application/vnd.google-apps.folder', parentId: 'COF' }));
  await guard.check('Google Drive', 'create_file', { title: 'Company – backup', contentMimeType: 'application/vnd.google-apps.spreadsheet', parentId: 'COF' });
  await guard.check('Google Drive', 'create_file', { title: 'planner-snapshot-2026-11-28-2237.json', contentMimeType: 'application/json', parentId: 'SUB' });
  await denied(guard.check('Google Drive', 'create_file', { title: 'planner-snapshot-2026-11-28-2237.json', contentMimeType: 'application/json', parentId: 'COF' }));
  await denied(guard.check('Google Drive', 'create_file', { title: 'evil.json', contentMimeType: 'application/json', parentId: 'SUB' }));
  await denied(guard.check('Google Drive', 'create_file', { title: 'x.txt', contentMimeType: 'text/plain', parentId: 'FOLDER' }));
  await guard.check('Google Drive', 'trash_file', { fileId: 'SN1' });
  await denied(guard.check('Google Drive', 'trash_file', { fileId: 'OT' }));
  await denied(guard.check('Google Drive', 'trash_file', { fileId: 'CS' }));
  await denied(guard.check('Google Drive', 'trash_file', { fileId: 'NOPE' }));
  await denied(guard.check('Google Drive', 'update_file', { fileId: 'CS' }));
});
