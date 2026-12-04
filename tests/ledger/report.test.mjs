import { test } from 'node:test';
import assert from 'node:assert/strict';
import { yearReport } from '../../docs/ledger/js/domain/stats.js';
import { creditReminders } from '../../docs/ledger/js/domain/accounts.js';
import { validateAccount } from '../../docs/ledger/js/domain/validate.js';
import { DEFAULT_ACCOUNTS as accounts, DEFAULT_CATEGORIES as cats } from '../../docs/ledger/js/defaults.js';

const tx = (date, type, amount, categoryId, note = '') => ({ date, type, amount, categoryId, note, createdAt: 1 });

test('yearReport：全年合計、12 個月、類別、平均、最大支出；轉帳與其他年份不算', () => {
  const txs = [
    tx('2026-01-05', 'income', 50000, 'salary'),
    tx('2026-01-10', 'expense', 15000, 'housing', '房租'),
    tx('2026-03-02', 'expense', 3000, 'food', '聚餐'),
    tx('2026-03-20', 'expense', 900, 'transport'),
    { date: '2026-03-21', type: 'transfer', amount: 9999, accountId: 'bank', toAccountId: 'cash' },
    tx('2025-12-31', 'expense', 88888, 'food'),
  ];
  const r = yearReport(txs, cats, 2026, '2026-04-15', 2);
  assert.deepEqual([r.income, r.expense, r.balance], [50000, 18900, 31100]);
  assert.equal(r.months.length, 12);
  assert.equal(r.months[0].month, '2026-01');
  assert.equal(r.months[2].expense, 3900);
  assert.equal(r.months[11].expense, 0);
  assert.deepEqual(r.categories.map((c) => c.categoryId), ['housing', 'food', 'transport']);
  assert.equal(r.avgExpense, Math.round(18900 / 4), '今年過了 4 個月');
  assert.deepEqual(r.top.map((t) => t.note), ['房租', '聚餐']);
  assert.equal(yearReport(txs, cats, 2025, '2026-04-15').avgExpense, Math.round(88888 / 12), '去年算 12 個月');
});

test('creditReminders：有欠款、5 天內到期才提醒', () => {
  const card = { ...accounts[2], dueDay: 15 };
  const list = [accounts[0], accounts[1], card];
  const owe = (n) => new Map([['cash', 0], ['bank', 0], ['credit', -n]]);
  assert.deepEqual(creditReminders(list, owe(8420), '2026-12-10').map((r) => [r.dueDate, r.daysLeft, r.amount]), [['2026-12-15', 5, 8420]]);
  assert.equal(creditReminders(list, owe(8420), '2026-12-09').length, 0, '還有 6 天');
  assert.equal(creditReminders(list, owe(8420), '2026-12-15')[0].daysLeft, 0, '當天');
  assert.equal(creditReminders(list, owe(8420), '2026-12-16').length, 0, '過了就看下個月（還很久）');
  assert.equal(creditReminders(list, owe(0), '2026-12-14').length, 0, '沒欠款不提醒');
  // 跨月：12/31 看 1/3 到期
  const early = [{ ...card, dueDay: 3 }];
  assert.deepEqual(creditReminders(early, owe(100), '2026-12-31').map((r) => [r.dueDate, r.daysLeft]), [['2027-01-03', 3]]);
  // 沒設繳款日、或隱藏的不提醒
  assert.equal(creditReminders([accounts[2]], owe(100), '2026-12-14').length, 0);
  assert.equal(creditReminders([{ ...card, hidden: true }], owe(100), '2026-12-14').length, 0);
});

test('validateAccount：信用卡繳款日', () => {
  const base = { name: '玉山卡', icon: '💳', kind: 'credit', opening: 0 };
  assert.equal(validateAccount({ ...base, dueDay: '15' }, accounts).value.dueDay, 15);
  assert.equal(validateAccount({ ...base, dueDay: '' }, accounts).value.dueDay, undefined);
  assert.ok(validateAccount({ ...base, dueDay: '32' }, accounts).errors.dueDay);
  assert.equal(validateAccount({ ...base, kind: 'bank', dueDay: '15' }, accounts).value.dueDay, undefined, '只有信用卡有繳款日');
});
