// 帳戶：現金、銀行、信用卡…的新增、修改、隱藏、排序，以及目前餘額。
import * as db from '../storage/db.js';
import { DEFAULT_ACCOUNTS } from '../defaults.js';
import { validateAccount, ValidationError } from '../domain/validate.js';
import { accountBalances } from '../domain/accounts.js';

const byOrder = (a, b) => a.order - b.order;

/** 沒有任何帳戶時（舊資料升級、匯入舊備份、清空資料）補上預設帳戶 */
export const ensureAccounts = () =>
  db.run('accounts', 'readwrite', (t) => {
    const s = t.objectStore('accounts');
    const req = s.count();
    req.onsuccess = () => {
      if (req.result === 0) for (const a of DEFAULT_ACCOUNTS) s.put(a);
    };
  });

export async function listAccounts({ includeHidden = false } = {}) {
  const all = (await db.getAll('accounts')).sort(byOrder);
  return includeHidden ? all : all.filter((a) => !a.hidden);
}

export async function addAccount(input) {
  const all = await db.getAll('accounts');
  const v = validateAccount(input, all);
  if (!v.ok) throw new ValidationError(v.errors);
  const order = all.reduce((m, a) => Math.max(m, a.order), -1) + 1;
  const acc = { id: db.uid(), ...v.value, order, hidden: false };
  await db.put('accounts', acc);
  return acc;
}

export async function updateAccount(id, input) {
  const all = await db.getAll('accounts');
  const cur = all.find((a) => a.id === id);
  if (!cur) throw new Error('找不到這個帳戶');
  const v = validateAccount(input, all, id);
  if (!v.ok) throw new ValidationError(v.errors);
  const acc = { ...cur, ...v.value };
  await db.put('accounts', acc);
  return acc;
}

export async function setAccountHidden(id, hidden) {
  const all = await db.getAll('accounts');
  const cur = all.find((a) => a.id === id);
  if (!cur) throw new Error('找不到這個帳戶');
  if (hidden && all.filter((a) => !a.hidden).length <= 1) throw new Error('至少要留一個帳戶');
  await db.put('accounts', { ...cur, hidden });
}

/** 目前每個帳戶的餘額（含隱藏的帳戶） */
export async function currentBalances() {
  const [accounts, txs] = await Promise.all([listAccounts({ includeHidden: true }), db.getAll('transactions')]);
  return { accounts, balances: accountBalances(accounts, txs) };
}
