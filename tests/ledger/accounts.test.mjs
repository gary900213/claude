import { test } from 'node:test';
import assert from 'node:assert/strict';
import { accountBalances, netWorth } from '../../docs/ledger/js/domain/accounts.js';
import { validateAccount, validateBackup, validateTransaction } from '../../docs/ledger/js/domain/validate.js';
import { filterTransactions, monthlyTrend, summarize } from '../../docs/ledger/js/domain/stats.js';
import { buildCSV } from '../../docs/ledger/js/domain/csv.js';
import { DEFAULT_ACCOUNTS as accounts, DEFAULT_CATEGORIES as cats } from '../../docs/ledger/js/defaults.js';

const tx = (o) => ({ id: o.id ?? 't', date: '2026-12-01', note: '', createdAt: 1, ...o });
const txs = [
  tx({ id: 'a', type: 'income', amount: 50000, categoryId: 'salary', accountId: 'bank' }),
  tx({ id: 'b', type: 'expense', amount: 300, categoryId: 'food' }), // 舊紀錄：沒有帳戶 → 現金
  tx({ id: 'c', type: 'expense', amount: 1200, categoryId: 'transport', accountId: 'credit' }),
  tx({ id: 'd', type: 'transfer', amount: 2000, accountId: 'bank', toAccountId: 'cash', note: '提款' }),
  tx({ id: 'e', type: 'transfer', amount: 1200, accountId: 'bank', toAccountId: 'credit', note: '繳卡費' }),
];

test('accountBalances：收入、支出、轉帳，舊紀錄算現金', () => {
  const opened = accounts.map((a) => (a.id === 'cash' ? { ...a, opening: 500 } : a));
  const bal = accountBalances(opened, txs);
  assert.equal(bal.get('cash'), 500 - 300 + 2000);
  assert.equal(bal.get('bank'), 50000 - 2000 - 1200);
  assert.equal(bal.get('credit'), -1200 + 1200, '刷卡欠款，繳費後歸零');
  assert.equal(netWorth(bal), 500 + 50000 - 300 - 1200);
});

test('轉帳不算收入也不算支出', () => {
  assert.deepEqual(summarize(txs), { income: 50000, expense: 1500, balance: 48500 });
  const trend = monthlyTrend(txs, '2026-12', 1);
  assert.deepEqual([trend[0].income, trend[0].expense], [50000, 1500]);
});

test('依帳戶篩選：轉入、轉出都算', () => {
  assert.deepEqual(filterTransactions(txs, { accountId: 'cash' }).map((t) => t.id), ['b', 'd']);
  assert.deepEqual(filterTransactions(txs, { accountId: 'credit' }).map((t) => t.id), ['c', 'e']);
});

test('validateTransaction：轉帳', () => {
  const base = { type: 'transfer', amount: '1,200', accountId: 'bank', toAccountId: 'credit', date: '2026-12-01', note: '繳卡費' };
  const v = validateTransaction(base, cats, accounts);
  assert.deepEqual(v.value, { type: 'transfer', amount: 1200, accountId: 'bank', toAccountId: 'credit', date: '2026-12-01', note: '繳卡費' });
  assert.ok(validateTransaction({ ...base, toAccountId: 'bank' }, cats, accounts).errors.toAccountId, '同一個帳戶');
  assert.ok(validateTransaction({ ...base, toAccountId: 'nope' }, cats, accounts).errors.toAccountId);
  assert.ok(validateTransaction({ ...base, accountId: '' }, cats, accounts).errors.accountId);
  // 支出：帳戶可以省略，給了就要存在
  const exp = { type: 'expense', amount: 90, categoryId: 'food', date: '2026-12-01' };
  assert.equal(validateTransaction(exp, cats, accounts).value.accountId, undefined);
  assert.equal(validateTransaction({ ...exp, accountId: 'credit' }, cats, accounts).value.accountId, 'credit');
  assert.ok(validateTransaction({ ...exp, accountId: 'x' }, cats, accounts).errors.accountId);
});

test('validateAccount', () => {
  const ok = validateAccount({ name: '郵局', icon: '📮', kind: 'bank', opening: '-1,500' }, accounts);
  assert.deepEqual(ok.value, { name: '郵局', icon: '📮', kind: 'bank', opening: -1500 });
  assert.equal(validateAccount({ name: '郵局', icon: '📮', kind: 'bank', opening: '' }, accounts).value.opening, 0);
  assert.ok(validateAccount({ name: '現金', icon: '💵', kind: 'cash' }, accounts).errors.name, '同名');
  assert.ok(validateAccount({ name: '現金', icon: '💵', kind: 'cash' }, accounts, 'cash').ok, '改自己不算同名');
  assert.ok(validateAccount({ name: 'x', icon: '💵', kind: 'stock' }, accounts).errors.kind);
  assert.ok(validateAccount({ name: 'x', icon: '💵', kind: 'cash', opening: '1.5' }, accounts).errors.opening);
});

test('備份：v3 含帳戶；舊備份沒有帳戶也能匯入', () => {
  const backup = { app: 'ledger', version: 3, categories: cats, transactions: txs, accounts };
  const r = validateBackup(backup);
  assert.ok(r.ok, r.error);
  assert.equal(r.value.accounts.length, 3);
  assert.equal(r.value.transactions.find((t) => t.id === 'e').toAccountId, 'credit');
  assert.ok(!validateBackup({ ...backup, transactions: [tx({ id: 'z', type: 'expense', amount: 1, categoryId: 'food', accountId: 'gone' })] }).ok);
  const old = validateBackup({ app: 'ledger', version: 2, categories: cats, transactions: [tx({ id: 'o', type: 'expense', amount: 5, categoryId: 'food' })] });
  assert.ok(old.ok);
  assert.deepEqual(old.value.accounts, []);
});

test('CSV：帳戶欄位、轉帳', () => {
  const csv = buildCSV(txs, cats, accounts).slice(1).trim().split('\r\n');
  assert.equal(csv[0], '日期,類型,類別,帳戶,金額,備註');
  assert.ok(csv.includes('2026-12-01,轉帳,,銀行 → 信用卡,1200,繳卡費'));
  assert.ok(csv.includes('2026-12-01,支出,餐飲,現金,300,'));
});
