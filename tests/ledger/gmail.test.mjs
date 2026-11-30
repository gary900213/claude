import { test } from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { buildAppsScript, buildQuery, isAppsScriptUrl } from '../../docs/ledger/js/domain/gmail.js';
import { parseInboxItem } from '../../docs/ledger/js/domain/inbox.js';

test('buildQuery', () => {
  assert.equal(buildQuery(''), 'subject:(刷卡 OR 消費 OR 交易 OR 授權) newer_than:30d -in:spam -in:trash');
  assert.equal(buildQuery('a@bank.com, b@bank.com'), 'from:(a@bank.com OR b@bank.com) newer_than:30d -in:spam -in:trash');
  assert.equal(buildQuery('bad"x'), buildQuery(''), '有引號的忽略，避免改到搜尋語法');
});

test('isAppsScriptUrl', () => {
  assert.ok(isAppsScriptUrl('https://script.google.com/macros/s/AKfycbx-abc_123/exec'));
  assert.ok(isAppsScriptUrl('https://script.google.com/a/example.com/macros/s/AKfy/exec'));
  assert.ok(!isAppsScriptUrl('https://script.google.com/macros/s/AKfy/dev'));
  assert.ok(!isAppsScriptUrl('https://evil.example.com/macros/s/AKfy/exec'));
});

// 用假的 GmailApp / ContentService 執行產生的程式碼
function runScript(code, messages, store = {}) {
  const ctx = {
    PropertiesService: {
      getScriptProperties: () => ({
        getProperties: () => ({ ...store }),
        getKeys: () => Object.keys(store),
        setProperty: (k, v) => { store[k] = v; },
        deleteProperty: (k) => { delete store[k]; },
      }),
    },
    LockService: { getScriptLock: () => ({ waitLock() {}, releaseLock() {} }) },
    GmailApp: {
      search: (q) => {
        ctx.lastQuery = q;
        return [{ getMessages: () => messages }];
      },
    },
    ContentService: {
      MimeType: { JSON: 'json' },
      createTextOutput: (text) => ({ text, setMimeType() { return this; } }),
    },
  };
  vm.createContext(ctx);
  vm.runInContext(code, ctx);
  return ctx;
}
const msg = (id, date, subject, body) => ({
  getId: () => id, getDate: () => new Date(date), getSubject: () => subject, getPlainBody: () => body,
});

test('Apps Script：要 KEY、依時間過濾、回傳信件開頭', () => {
  const code = buildAppsScript({ key: 'k123', query: buildQuery('notice@bank.com') });
  const messages = [
    msg('m2', '2026-11-17T06:00:00Z', '信用卡消費通知', '親愛的客戶您好：\n您的信用卡於11/17在 PCHOME 消費 NT$2,390。\n\n\n提醒您請勿洩漏密碼。' + '。'.repeat(2000)),
    msg('m1', '2026-11-10T06:00:00Z', '信用卡消費通知', '舊的'),
  ];
  const ctx = runScript(code, messages);
  assert.equal(JSON.parse(ctx.doGet({ parameter: { key: 'wrong' } }).text).ok, false);
  const since = Date.parse('2026-11-15T00:00:00Z');
  const out = JSON.parse(ctx.doGet({ parameter: { key: 'k123', since: String(since) } }).text);
  assert.equal(ctx.lastQuery, 'from:(notice@bank.com) newer_than:30d -in:spam -in:trash');
  assert.equal(out.ok, true);
  assert.deepEqual(out.items.map((i) => i.id), ['m2']);
  assert.ok(out.items[0].text.length <= 800);
  assert.ok(out.items[0].text.startsWith('信用卡消費通知\n親愛的客戶您好'));

  // 記帳本解析：底部的「請勿洩漏密碼」不會讓整封被略過
  const item = parseInboxItem(out.items[0].text, 'm2', '2026-11-17');
  assert.deepEqual(item, { key: 'm2', amount: 2390, merchant: 'PCHOME', date: '2026-11-17', via: 'notice' });
});

test('Apps Script：捷徑 POST 的交易會被記帳本讀到；不讀 Gmail 的版本不碰 Gmail', () => {
  const code = buildAppsScript({ key: 'k9', query: buildQuery(''), readGmail: false });
  assert.ok(!code.includes('GmailApp'), '沒有 Gmail 權限需求');
  const store = { q_old: JSON.stringify({ id: 'old', date: Date.now() - 40 * 86400e3, text: '{}' }) };
  const ctx = runScript(code, [], store);
  const post = (body, key = 'k9') => JSON.parse(ctx.doPost({ parameter: { key }, postData: { contents: body } }).text);
  assert.equal(post('{"amount":"NT$85.00","merchant":"全家"}', 'wrong').ok, false);
  assert.equal(post('{"amount":"NT$85.00","merchant":"全家"}').ok, true);
  assert.equal(post('您的信用卡於11/17在全聯消費NT$320').ok, true, '純文字（簡訊全文）也收');
  assert.equal(store.q_old, undefined, '超過 30 天的暫存會刪掉');
  const out = JSON.parse(ctx.doGet({ parameter: { key: 'k9', since: '0' } }).text);
  assert.equal(out.items.length, 2);
  const items = out.items.map((m) => parseInboxItem(m.text, `m${m.id}`, '2026-11-17'));
  assert.deepEqual(items.map((i) => [i.amount, i.merchant, i.via]), [[85, '全家', 'tap'], [320, '全聯', 'notice']]);
  const later = JSON.parse(ctx.doGet({ parameter: { key: 'k9', since: String(out.items[1].date) } }).text);
  assert.equal(later.items.length, 0, '已拿過的不再給');
});

test('Apps Script：雲端備份存到 Google 雲端硬碟、同一天覆蓋、只讀得到備份資料夾', () => {
  const code = buildAppsScript({ key: 'kb', query: buildQuery(''), readGmail: false, backup: true });
  assert.ok(code.includes('DriveApp'));
  assert.ok(!buildAppsScript({ key: 'kb', query: '', readGmail: false }).includes('DriveApp'), '沒勾備份就不要求雲端硬碟權限');
  // 假的雲端硬碟
  const files = new Map();
  let nextId = 1;
  const folder = {
    getId: () => 'F',
    getFiles: () => { const list = [...files.values()].filter((f) => !f.trashed); let i = 0; return { hasNext: () => i < list.length, next: () => list[i++] }; },
    getFilesByName: (n) => { const list = [...files.values()].filter((f) => !f.trashed && f.name === n); let i = 0; return { hasNext: () => i < list.length, next: () => list[i++] }; },
    createFile: (name, content) => {
      const id = `id${nextId++}`;
      const f = { id, name, content, trashed: false, getId: () => id, getName: () => f.name, getSize: () => f.content.length,
        getLastUpdated: () => new Date(0), setContent: (c) => { f.content = c; }, setTrashed: (t) => { f.trashed = t; },
        getParents: () => { let done = false; return { hasNext: () => !done, next: () => { done = true; return folder; } }; },
        getBlob: () => ({ getDataAsString: () => f.content }) };
      files.set(id, f);
      return f;
    },
  };
  let day = '2026-12-01';
  const ctx = {
    DriveApp: {
      getFoldersByName: () => { let done = false; return { hasNext: () => !done, next: () => { done = true; return folder; } }; },
      createFolder: () => folder,
      getFileById: (id) => files.get(id) ?? (() => { throw new Error('no'); })(),
    },
    Utilities: { formatDate: () => day },
    Session: { getScriptTimeZone: () => 'Asia/Taipei' },
    PropertiesService: { getScriptProperties: () => ({ getProperties: () => ({}), getKeys: () => [], setProperty() {}, deleteProperty() {} }) },
    LockService: { getScriptLock: () => ({ waitLock() {}, releaseLock() {} }) },
    ContentService: { MimeType: { JSON: 'json' }, createTextOutput: (text) => ({ text, setMimeType() { return this; } }) },
  };
  vm.createContext(ctx);
  vm.runInContext(code, ctx);
  const post = (body, key = 'kb') => JSON.parse(ctx.doPost({ parameter: { key, action: 'backup' }, postData: { contents: body } }).text);
  const get = (params) => JSON.parse(ctx.doGet({ parameter: { key: 'kb', ...params } }).text);
  assert.equal(post('{"app":"ledger","n":1}', 'bad').ok, false);
  assert.equal(post('not json').ok, false);
  assert.equal(post('{"app":"other"}').ok, false);
  assert.equal(post('{"app":"ledger","n":1}').ok, true);
  assert.equal(post('{"app":"ledger","n":2}').ok, true);
  assert.equal(get({ action: 'backups' }).backups.length, 1, '同一天覆蓋');
  day = '2026-12-02';
  post('{"app":"ledger","n":3}');
  const list = get({ action: 'backups' }).backups;
  assert.deepEqual(list.map((b) => b.name), ['ledger-2026-12-02.json', 'ledger-2026-12-01.json'], '新到舊');
  assert.equal(get({ action: 'backup', id: list[1].id }).data.n, 2);
  // 超過 30 份會丟到垃圾桶
  for (let i = 3; i <= 40; i++) { day = `2027-01-${String(i - 2).padStart(2, '0')}`; post('{"app":"ledger"}'); }
  assert.equal(get({ action: 'backups' }).backups.length, 30);
});
