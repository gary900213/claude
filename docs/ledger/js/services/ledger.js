// 收支紀錄的新增、修改、刪除、查詢。
import * as db from '../storage/db.js';
import { validateTransaction, ValidationError } from '../domain/validate.js';
import { monthRange } from '../domain/format.js';
import { sortTransactions } from '../domain/stats.js';

/** extra.source = 'applepay'：從 Apple Pay 收件匣補記的紀錄 */
// 不是使用者輸入、但要跟著紀錄保留的欄位（固定收支、自動記帳的標記）
const KEEP = ['recurringId', 'source', 'via', 'paired'];

export async function addTransaction(input, extra = {}) {
  const v = validateTransaction(input, await db.getAll('categories'), await db.getAll('accounts'));
  if (!v.ok) throw new ValidationError(v.errors);
  const now = Date.now();
  const source = extra.source === 'applepay' ? { source: 'applepay' } : {};
  const tx = { id: db.uid(), ...v.value, ...source, createdAt: now, updatedAt: now };
  await db.put('transactions', tx);
  return tx;
}

export async function updateTransaction(id, input) {
  const cur = await db.get('transactions', id);
  if (!cur) throw new Error('找不到這筆紀錄，可能已經被刪除');
  const v = validateTransaction(input, await db.getAll('categories'), await db.getAll('accounts'));
  if (!v.ok) throw new ValidationError(v.errors);
  // 重新組一次：例如轉帳改成支出時，舊的轉入帳戶欄位不能留著
  const kept = Object.fromEntries(KEEP.filter((k) => cur[k] !== undefined).map((k) => [k, cur[k]]));
  const tx = { id: cur.id, ...v.value, ...kept, createdAt: cur.createdAt, updatedAt: Date.now() };
  await db.put('transactions', tx);
  return tx;
}

export const getTransaction = (id) => db.get('transactions', id);

export const deleteTransaction = (id) => db.remove('transactions', id);

/** 復原剛刪掉的紀錄（原封不動放回去） */
export const restoreTransaction = (tx) => db.put('transactions', tx);

export const getAllTransactions = () => db.getAll('transactions');

/** fromMonth 到 toMonth（含）之間的全部紀錄 */
export function listMonths(fromMonth, toMonth) {
  return db.getByRange('transactions', 'date', monthRange(fromMonth)[0], monthRange(toMonth)[1]);
}

export const listByMonth = (month) => listMonths(month, month);

export async function listRecent(limit = 20) {
  return sortTransactions(await db.getAll('transactions')).slice(0, limit);
}

export const countTransactions = () =>
  db.run('transactions', 'readonly', (t) => t.objectStore('transactions').count());
