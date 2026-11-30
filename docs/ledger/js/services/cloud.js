// Google 雲端備份：透過使用者自己的 Google Apps Script，把資料存到 Google 雲端硬碟。
// 需要在產生程式碼時勾選「每天自動備份」，並重新部署。
import * as db from '../storage/db.js';
import { getInbox, setInbox } from './inbox.js';
import { buildBackup, importJSON } from './backup.js';

// 自動備份需要開啟；還原只要連上收件匣就可以試（新手機上還不知道舊手機有沒有開備份）
async function endpoint(action, { requireBackup = true } = {}) {
  const inbox = await getInbox();
  if (!inbox.gmailUrl || !inbox.gmailKey || (requireBackup && !inbox.backupEnabled)) return null;
  return `${inbox.gmailUrl}?key=${encodeURIComponent(inbox.gmailKey)}&action=${action}`;
}

export async function cloudBackupEnabled() {
  return Boolean(await endpoint('backup'));
}

/** 連上了 Google 收件匣（可以嘗試從雲端還原） */
export async function cloudConnected() {
  return Boolean(await endpoint('backups', { requireBackup: false }));
}

export const getLastCloudBackupAt = async () => (await db.get('meta', 'lastCloudBackupAt'))?.value ?? null;

async function call(url, init, fetchImpl) {
  let res;
  try {
    res = await fetchImpl(url, { cache: 'no-store', redirect: 'follow', ...init });
  } catch {
    throw new Error('連不上 Google，請確認網路');
  }
  if (!res.ok) throw new Error(`Google 回應錯誤（${res.status}）`);
  let data;
  try {
    data = JSON.parse(await res.text());
  } catch {
    throw new Error('讀不到腳本的回應：請確認已經用「新版本」重新部署，而且誰可以存取選「所有人」');
  }
  if (!data.ok) {
    if (data.error === 'key') throw new Error('腳本的 KEY 和記帳本不一致');
    throw new Error('腳本沒有開啟雲端備份：請重新產生程式碼（勾選每天自動備份）並用新版本部署');
  }
  return data;
}

/**
 * 備份到 Google 雲端硬碟。沒有 force 時一天只備份一次。
 * 回傳 true（備份了）、false（今天已經備份過）或 null（沒有開啟雲端備份）。
 */
export async function cloudBackup({ force = false, fetchImpl = globalThis.fetch } = {}) {
  const url = await endpoint('backup');
  if (!url) return null;
  const last = await getLastCloudBackupAt();
  if (!force && last && new Date(last).toDateString() === new Date().toDateString()) return false;
  // 不帶自訂標頭（text/plain），瀏覽器才不會先送 OPTIONS 預檢
  await call(url, { method: 'POST', body: JSON.stringify(await buildBackup()) }, fetchImpl);
  const now = Date.now();
  await db.put('meta', { key: 'lastCloudBackupAt', value: now });
  await db.put('meta', { key: 'lastExportAt', value: now }); // 首頁的備份提醒也算數
  return true;
}

/** 雲端上的備份清單（新到舊） */
export async function listCloudBackups({ fetchImpl = globalThis.fetch } = {}) {
  const url = await endpoint('backups', { requireBackup: false });
  if (!url) return null;
  return (await call(url, {}, fetchImpl)).backups ?? [];
}

/** 用雲端的某一份備份「取代」目前全部資料 */
export async function restoreCloudBackup(id, { fetchImpl = globalThis.fetch } = {}) {
  const url = await endpoint('backup', { requireBackup: false });
  const data = await call(`${url}&id=${encodeURIComponent(id)}`, {}, fetchImpl);
  const result = await importJSON(JSON.stringify(data.data));
  // 能從雲端還原，代表腳本有開備份：這支手機之後也每天自動備份
  await setInbox({ backupEnabled: true });
  return result;
}

