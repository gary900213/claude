// 帳戶餘額。純函式。
// 餘額 = 期初餘額 + 收入 − 支出 − 轉出 + 轉入。舊紀錄沒有帳戶時算在「現金」。
import { DEFAULT_ACCOUNT_ID } from '../defaults.js';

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
