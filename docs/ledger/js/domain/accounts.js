// 帳戶餘額。純函式。
// 餘額 = 期初餘額 + 收入 − 支出 − 轉出 + 轉入。舊紀錄沒有帳戶時算在「現金」。
import { DEFAULT_ACCOUNT_ID } from '../defaults.js';
import { addMonths, monthOf } from './format.js';
import { occurrenceDate } from './recurring.js';

export const accountOf = (t) => t.accountId || DEFAULT_ACCOUNT_ID;

/** 每個帳戶目前的餘額：Map(帳戶 id → 金額) */
export function accountBalances(accounts, txs) {
  const bal = new Map(accounts.map((a) => [a.id, a.opening ?? 0]));
  const add = (id, n) => {
    if (bal.has(id)) bal.set(id, bal.get(id) + n);
  };
  for (const t of txs) {
    if (t.type === 'income') add(accountOf(t), t.amount);
    else if (t.type === 'expense') add(accountOf(t), -t.amount);
    else if (t.type === 'transfer') {
      add(accountOf(t), -t.amount);
      add(t.toAccountId, t.amount);
    }
  }
  return bal;
}

/** 所有帳戶加起來（信用卡欠款是負的，會扣掉） */
export const netWorth = (balances) => [...balances.values()].reduce((s, n) => s + n, 0);

export const KIND_LABEL = { cash: '現金', bank: '銀行', credit: '信用卡' };

/**
 * 信用卡繳費提醒：有設繳款日、目前有欠款、離繳款日 5 天內（含當天）的信用卡。
 * 回傳 [{ account, amount, dueDate, daysLeft }]，最急的在前面。
 */
export function creditReminders(accounts, balances, today, withinDays = 5) {
  const out = [];
  for (const a of accounts) {
    if (a.kind !== 'credit' || !a.dueDay || a.hidden) continue;
    const owed = -(balances.get(a.id) ?? 0);
    if (owed <= 0) continue;
    let month = monthOf(today);
    let due = occurrenceDate(month, a.dueDay);
    if (due < today) {
      month = addMonths(month, 1);
      due = occurrenceDate(month, a.dueDay);
    }
    const daysLeft = Math.round((Date.parse(`${due}T00:00:00`) - Date.parse(`${today}T00:00:00`)) / 86400000);
    if (daysLeft <= withinDays) out.push({ account: a, amount: owed, dueDate: due, daysLeft });
  }
  return out.sort((x, y) => x.daysLeft - y.daysLeft);
}
