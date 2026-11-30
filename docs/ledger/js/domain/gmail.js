// Gmail 刷卡通知：產生使用者貼到 Google Apps Script 的程式碼。純函式。
//
// 運作方式：使用者把這段程式部署成「網頁應用程式」（以自己的身分執行），
// 記帳本開啟時呼叫它的網址，它從 Gmail 找出刷卡通知信，回傳信件開頭的文字。
// 搜尋條件寫死在程式裡（不從網址傳入），就算網址外流也只能讀到刷卡通知，讀不到其他信。

export const MAX_CHARS = 800;
export const SEARCH_DAYS = 30;
const DEFAULT_SUBJECT = '(刷卡 OR 消費 OR 交易 OR 授權)';

/** 從使用者輸入的寄件人（逗號或空白分隔）組出 Gmail 搜尋條件 */
export function buildQuery(senders = '') {
  const list = String(senders)
    .split(/[\s,，;；]+/)
    .map((s) => s.trim())
    .filter((s) => /^[^\s"()]+$/.test(s));
  const from = list.length ? `from:(${list.join(' OR ')}) ` : `subject:${DEFAULT_SUBJECT} `;
  return `${from}newer_than:${SEARCH_DAYS}d -in:spam -in:trash`;
}

/** 網址看起來是 Apps Script 網頁應用程式（.../macros/s/<id>/exec） */
export const isAppsScriptUrl = (url) =>
  /^https:\/\/script\.google\.com\/(a\/[^/]+\/)?macros\/s\/[\w-]+\/exec$/.test(String(url ?? '').trim());

export const KEEP_DAYS = 30;

/**
 * 產生貼到 Apps Script 的完整程式碼。
 * - doPost：iPhone 捷徑在 Apple Pay 感應付款時送來的交易，暫存在腳本屬性（最多留 30 天）
 * - doGet：記帳本來拿新交易（暫存的交易，加上 readGmail 時 Gmail 裡的刷卡通知）
 * readGmail 為 false 時，程式碼完全不碰 Gmail，Google 也不會要求 Gmail 權限。
 */
export const KEEP_BACKUPS = 30;
export const BACKUP_FOLDER = '記帳本備份';

export function buildAppsScript({ key, query, readGmail = true, backup = false }) {
  const gmail = readGmail
    ? `
  GmailApp.search(QUERY, 0, 100).forEach(function (thread) {
    thread.getMessages().forEach(function (m) {
      const date = m.getDate().getTime();
      if (date <= since) return;
      const text = (m.getSubject() + '\\n' + m.getPlainBody())
        .replace(/[ \\t]+/g, ' ')
        .replace(/\\s*\\n\\s*/g, '\\n')
        .slice(0, MAX_CHARS);
      items.push({ id: m.getId(), date: date, text: text });
    });
  });`
    : '';
  return `// 記帳本的收件匣：${readGmail ? '讀取 Gmail 裡的刷卡通知，並' : ''}接收 iPhone 捷徑送來的 Apple Pay 交易${backup ? '；每天把記帳資料備份到你的 Google 雲端硬碟' : ''}。
// 要有正確的 KEY 才能讀寫。${readGmail ? `只會回傳符合 QUERY 的信件開頭 ${MAX_CHARS} 個字。` : ''}
// 這段程式是記帳本自動產生的，請不要把網址或 KEY 給別人。
const KEY = ${JSON.stringify(key)};
${readGmail ? `const QUERY = ${JSON.stringify(query)};\nconst MAX_CHARS = ${MAX_CHARS};\n` : ''}const KEEP_DAYS = ${KEEP_DAYS};

// 記帳本來拿新交易
function doGet(e) {
  const p = (e && e.parameter) || {};
  if (p.key !== KEY) return reply({ ok: false, error: 'key' });
${backup ? `  if (p.action === 'backups') return reply({ ok: true, backups: listBackups() });
  if (p.action === 'backup') return reply({ ok: true, data: readBackup(p.id) });
` : ''}  const since = Number(p.since) || 0;
  const items = [];${gmail}
  const saved = PropertiesService.getScriptProperties().getProperties();
  Object.keys(saved).forEach(function (k) {
    if (k.indexOf('q_') !== 0) return;
    const item = JSON.parse(saved[k]);
    if (item.date > since) items.push(item);
  });
  items.sort(function (a, b) { return a.date - b.date; });
  return reply({ ok: true, items: items });
}

// iPhone 捷徑送來一筆交易：要求本文是 JSON，例如 {"amount":"NT$85","merchant":"全家"}
function doPost(e) {
  const p = (e && e.parameter) || {};
  if (p.key !== KEY) return reply({ ok: false, error: 'key' });
  const raw = (e.postData && e.postData.contents) || '';
${backup ? `  if (p.action === 'backup') return reply(saveBackup(raw));
` : ''}  let data;
  try {
    data = JSON.parse(raw);
  } catch (err) {
    data = { text: raw };
  }
  const now = Date.now();
  const id = 'p' + now + Math.random().toString(36).slice(2, 6);
  const text = data.text
    ? JSON.stringify({ text: String(data.text).slice(0, 800) })
    : JSON.stringify({ amount: String(data.amount || ''), merchant: String(data.merchant || '').slice(0, 100), time: data.time || '' });
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const props = PropertiesService.getScriptProperties();
    props.setProperty('q_' + id, JSON.stringify({ id: id, date: now, text: text }));
    // 刪掉超過 ${KEEP_DAYS} 天的，記帳本早就拿走了
    const all = props.getProperties();
    Object.keys(all).forEach(function (k) {
      if (k.indexOf('q_') === 0 && now - JSON.parse(all[k]).date > KEEP_DAYS * 86400000) props.deleteProperty(k);
    });
  } finally {
    lock.releaseLock();
  }
  return reply({ ok: true });
}

${backup ? `// ---------- 雲端備份：存在你自己的 Google 雲端硬碟「${BACKUP_FOLDER}」資料夾 ----------
const FOLDER = ${JSON.stringify(BACKUP_FOLDER)};
const KEEP_BACKUPS = ${KEEP_BACKUPS};

function backupFolder() {
  const found = DriveApp.getFoldersByName(FOLDER);
  return found.hasNext() ? found.next() : DriveApp.createFolder(FOLDER);
}

function backupFiles(folder) {
  const files = [];
  const it = folder.getFiles();
  while (it.hasNext()) files.push(it.next());
  files.sort(function (a, b) { return b.getName() < a.getName() ? -1 : 1; });
  return files;
}

// 同一天只留一份（覆蓋），總共保留最近 KEEP_BACKUPS 份
function saveBackup(raw) {
  let data;
  try {
    data = JSON.parse(raw);
  } catch (err) {
    return { ok: false, error: 'format' };
  }
  if (!data || data.app !== 'ledger') return { ok: false, error: 'format' };
  const folder = backupFolder();
  const name = 'ledger-' + Utilities.formatDate(new Date(), Session.getScriptTimeZone(), 'yyyy-MM-dd') + '.json';
  const same = folder.getFilesByName(name);
  if (same.hasNext()) same.next().setContent(raw);
  else folder.createFile(name, raw, 'application/json');
  backupFiles(folder).slice(KEEP_BACKUPS).forEach(function (f) { f.setTrashed(true); });
  return { ok: true, name: name };
}

function listBackups() {
  return backupFiles(backupFolder()).map(function (f) {
    return { id: f.getId(), name: f.getName(), size: f.getSize(), updated: f.getLastUpdated().getTime() };
  });
}

// 只讀得到備份資料夾裡的檔案
function readBackup(id) {
  const folder = backupFolder();
  const file = DriveApp.getFileById(String(id));
  const parents = file.getParents();
  while (parents.hasNext()) {
    if (parents.next().getId() === folder.getId()) return JSON.parse(file.getBlob().getDataAsString());
  }
  throw new Error('not a backup');
}

` : ''}function reply(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

// 第一次部署前先執行這個函式一次，讓 Google 詢問需要的權限
function authorize() {
  ${readGmail ? 'GmailApp.search(QUERY, 0, 1);\n  ' : ''}${backup ? 'backupFolder();\n  ' : ''}PropertiesService.getScriptProperties().getKeys();
}
`;
}
