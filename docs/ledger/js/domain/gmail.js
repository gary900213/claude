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
export function buildAppsScript({ key, query, readGmail = true }) {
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
  return `// 記帳本的收件匣：${readGmail ? '讀取 Gmail 裡的刷卡通知，並' : ''}接收 iPhone 捷徑送來的 Apple Pay 交易。
// 要有正確的 KEY 才能讀寫。${readGmail ? `只會回傳符合 QUERY 的信件開頭 ${MAX_CHARS} 個字。` : ''}
// 這段程式是記帳本自動產生的，請不要把網址或 KEY 給別人。
const KEY = ${JSON.stringify(key)};
${readGmail ? `const QUERY = ${JSON.stringify(query)};\nconst MAX_CHARS = ${MAX_CHARS};\n` : ''}const KEEP_DAYS = ${KEEP_DAYS};

// 記帳本來拿新交易
function doGet(e) {
  const p = (e && e.parameter) || {};
  if (p.key !== KEY) return reply({ ok: false, error: 'key' });
  const since = Number(p.since) || 0;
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
  let data;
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

function reply(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

// 第一次部署前先執行這個函式一次，讓 Google 詢問需要的權限
function authorize() {
  ${readGmail ? 'GmailApp.search(QUERY, 0, 1);\n  ' : ''}PropertiesService.getScriptProperties().getKeys();
}
`;
}
