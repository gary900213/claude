// 產生 CSV（Excel 可直接開啟）。純函式。
import { sortTransactions } from './stats.js';

function cell(v) {
  let s = String(v ?? '');
  // 避免 Excel 把 =、+、-、@ 開頭的文字當成公式執行
  if (typeof v === 'string' && /^[=+\-@\t\r]/.test(s)) s = `'${s}`;
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

const TYPE_LABEL = { expense: '支出', income: '收入', transfer: '轉帳' };

export function buildCSV(transactions, categories, accounts = []) {
  const catMap = new Map(categories.map((c) => [c.id, c]));
  const accName = (id) => accounts.find((a) => a.id === id)?.name ?? (accounts.length ? '（未知帳戶）' : '');
  const rows = [['日期', '類型', '類別', '帳戶', '金額', '備註']];
  for (const t of sortTransactions(transactions).reverse()) {
    const transfer = t.type === 'transfer';
    rows.push([
      t.date,
      TYPE_LABEL[t.type] ?? t.type,
      transfer ? '' : catMap.get(t.categoryId)?.name ?? '（未知類別）',
      transfer ? `${accName(t.accountId)} → ${accName(t.toAccountId)}` : accName(t.accountId || 'cash'),
      t.amount,
      t.note,
    ]);
  }
  // 開頭加 BOM，Excel 才會用 UTF-8 讀取中文
  return `﻿${rows.map((r) => r.map(cell).join(',')).join('\r\n')}\r\n`;
}
