// 統計：每月（類別分佈、近 6 個月趨勢）或每年（#stats-2026：全年合計、12 個月、類別、最大支出）。
import { listMonths } from '../services/ledger.js';
import { listCategories } from '../services/categories.js';
import { addMonths, formatAmount, formatSigned, isMonthStr, monthOf, monthRange, todayStr } from '../domain/format.js';
import {
  changeRatio, daysElapsed, expenseThroughDay, groupByCategory, monthlyTrend, summarize, yearReport,
} from '../domain/stats.js';
import { replaceRoute } from '../router.js';
import { setListFilter } from './list.js';
import { categoryColors, emptyState, esc, monthSwitcher, summaryCards } from './components.js';
import { animateChart, drawBars, drawDonut } from './charts.js';

const TREND_MONTHS = 6;

const periodToggle = (mode, year, month) => `
  <div class="segmented small period" role="tablist" aria-label="統計期間">
    <a role="tab" href="#stats-${month}" aria-selected="${mode === 'month'}">每月</a>
    <a role="tab" href="#stats-${year}" aria-selected="${mode === 'year'}">每年</a>
  </div>`;

export async function render(el, ctx) {
  if (/^\d{4}$/.test(ctx.param ?? '')) return renderYear(el, Number(ctx.param));
  const month = isMonthStr(ctx.param) ? ctx.param : monthOf(todayStr());
  const [trendTxs, cats] = await Promise.all([
    listMonths(addMonths(month, -(TREND_MONTHS - 1)), month),
    listCategories({ includeHidden: true }),
  ]);
  const monthTxs = trendTxs.filter((t) => monthOf(t.date) === month);
  const summary = summarize(monthTxs);
  const groups = groupByCategory(monthTxs, cats, 'expense');
  const trend = monthlyTrend(trendTxs, month, TREND_MONTHS).map((r) => ({
    ...r,
    label: `${Number(r.month.slice(5))}月`,
  }));
  const colors = categoryColors(cats);
  const today = todayStr();
  const elapsed = daysElapsed(month, today);
  const prev = trend.at(-2);
  // 本月還沒結束時，和上個月「同期」（1 號到今天的日期）比，才不會永遠顯示比較少
  const ongoing = month === monthOf(today);
  const prevDays = Number(monthRange(prev.month)[1].slice(8));
  const prevDay = Math.min(elapsed, prevDays);
  const prevExpense = ongoing ? expenseThroughDay(trendTxs, prev.month, prevDay) : prev.expense;
  const change = changeRatio(summary.expense, prevExpense);
  const prevName = ongoing ? `${prev.label}同期` : prev.label;
  const prevRange = ongoing
    ? `${Number(prev.month.slice(5))}/1–${Number(prev.month.slice(5))}/${prevDay}`
    : prev.label;
  const insights = [
    elapsed ? `<span class="pill">平均每天支出 <b>${formatAmount(Math.round(summary.expense / elapsed))}</b></span>` : '',
    change === null
      ? ''
      : `<span class="pill ${change > 0 ? 'up' : 'down'}">支出比${prevName}${change > 0 ? '多' : '少'} <b>${Math.abs(Math.round(change * 100))}%</b>
           <small>（${prevRange} ${formatAmount(prevExpense)}）</small></span>`,
  ].join('');
  const colorOf = (id) => colors.get(id) ?? '#94a3b8';

  el.innerHTML = `
    <header class="page-head">${monthSwitcher(month)}</header>
    ${periodToggle('month', month.slice(0, 4), month)}
    ${summaryCards(summary)}
    ${insights ? `<div class="insights">${insights}</div>` : ''}

    <section class="card">
      <div class="section-head"><h2>支出分佈</h2></div>
      ${
        groups.length
          ? `<canvas class="chart" data-chart="donut" role="img" aria-label="本月各類別支出佔比"></canvas>
             <ul class="rank">
               ${groups
                 .map(
                   (g) => `
                 <li class="rank-link" data-drill="${esc(g.categoryId)}" role="link" tabindex="0" aria-label="看${esc(g.category?.name ?? '')}的明細">
                   <span class="rank-dot" style="background:${colorOf(g.categoryId)}"></span>
                   <span class="rank-name">${esc(g.category?.icon ?? '❔')} ${esc(g.category?.name ?? '未知類別')}
                     <small>${g.count} 筆</small></span>
                   <span class="rank-pct">${(g.ratio * 100).toFixed(1)}%</span>
                   <span class="rank-amt">${formatAmount(g.total)}</span>
                   <span class="rank-bar"><i style="width:${(g.ratio * 100).toFixed(1)}%;background:${colorOf(g.categoryId)}"></i></span>
                 </li>`,
                 )
                 .join('')}
             </ul>`
          : emptyState('這個月還沒有支出')
      }
    </section>

    <section class="card">
      <div class="section-head">
        <h2>近 ${TREND_MONTHS} 個月收支</h2>
        <span class="legend"><i class="income-bg"></i>收入 <i class="expense-bg"></i>支出</span>
      </div>
      <canvas class="chart" data-chart="bars" role="img" aria-label="近 ${TREND_MONTHS} 個月收入與支出長條圖"></canvas>
      <table class="trend-table">
        <thead><tr><th>月份</th><th>收入</th><th>支出</th><th>結餘</th></tr></thead>
        <tbody>
          ${trend
            .slice()
            .reverse()
            .map(
              (r) => `
            <tr>
              <td>${r.label}</td>
              <td class="income">${formatAmount(r.income)}</td>
              <td class="expense">${formatAmount(r.expense)}</td>
              <td class="${r.balance < 0 ? 'expense' : ''}">${formatSigned(r.balance)}</td>
            </tr>`,
            )
            .join('')}
        </tbody>
      </table>
    </section>`;

  el.addEventListener('click', (e) => {
    const nav = e.target.closest('[data-month-nav]');
    if (nav) replaceRoute(`#stats-${addMonths(month, Number(nav.dataset.monthNav))}`);
    const drill = e.target.closest('[data-drill]');
    if (drill) openDrill(drill.dataset.drill);
  });
  el.addEventListener('keydown', (e) => {
    const drill = e.target.closest?.('[data-drill]');
    if (drill && (e.key === 'Enter' || e.key === ' ')) {
      e.preventDefault();
      openDrill(drill.dataset.drill);
    }
  });
  // 點類別：看這個月這個類別的明細
  const openDrill = (categoryId) => {
    setListFilter({ categoryId, keyword: '', allMonths: false });
    location.hash = `#list-${month}`;
  };

  // 圖表要等元素放進畫面、量得到寬度之後才畫
  return () => {
    const draw = (progress = 1) => {
      if (!el.isConnected) return;
      const donut = el.querySelector('[data-chart="donut"]');
      if (donut) {
        drawDonut(donut, groups.map((g) => ({ value: g.total, color: colorOf(g.categoryId) })), summary.expense, progress);
      }
      drawBars(el.querySelector('[data-chart="bars"]'), trend, progress);
    };
    // 第一次畫的時候播進場動畫；之後縮放視窗、切換深色模式直接重畫
    animateChart(draw);
    const redraw = () => (el.isConnected ? draw(1) : cleanup());
    const scheme = matchMedia('(prefers-color-scheme: dark)');
    const cleanup = () => {
      window.removeEventListener('resize', redraw);
      scheme.removeEventListener('change', redraw);
    };
    window.addEventListener('resize', redraw);
    scheme.addEventListener('change', redraw);
  };
}

// ---------- 年度報表 ----------

async function renderYear(el, year) {
  const today = todayStr();
  const [txs, cats] = await Promise.all([
    listMonths(`${year}-01`, `${year}-12`),
    listCategories({ includeHidden: true }),
  ]);
  const r = yearReport(txs, cats, year, today);
  const map = new Map(cats.map((c) => [c.id, c]));
  const colors = categoryColors(cats);
  const colorOf = (id) => colors.get(id) ?? '#94a3b8';
  const bars = r.months.map((m) => ({ ...m, label: `${Number(m.month.slice(5))}` }));
  const backMonth = year === Number(today.slice(0, 4)) ? monthOf(today) : `${year}-12`;

  el.innerHTML = `
    <header class="page-head">
      <div class="month-switcher">
        <button class="icon-btn" type="button" data-year-nav="-1" aria-label="前一年">‹</button>
        <h1>${year} 年</h1>
        <button class="icon-btn" type="button" data-year-nav="1" aria-label="後一年">›</button>
      </div>
    </header>
    ${periodToggle('year', year, backMonth)}
    ${summaryCards(r)}
    ${r.avgExpense ? `<div class="insights"><span class="pill">平均每月支出 <b>${formatAmount(r.avgExpense)}</b></span></div>` : ''}

    <section class="card">
      <div class="section-head">
        <h2>每月收支</h2>
        <span class="legend"><i class="income-bg"></i>收入 <i class="expense-bg"></i>支出</span>
      </div>
      <canvas class="chart" data-chart="bars" role="img" aria-label="${year} 年每月收入與支出長條圖"></canvas>
    </section>

    <section class="card">
      <div class="section-head"><h2>全年支出分佈</h2></div>
      ${
        r.categories.length
          ? `<ul class="rank">${r.categories
              .map(
                (g) => `
              <li class="rank-link" data-drill="${esc(g.categoryId)}" role="link" tabindex="0">
                <span class="rank-dot" style="background:${colorOf(g.categoryId)}"></span>
                <span class="rank-name">${esc(g.category?.icon ?? '❔')} ${esc(g.category?.name ?? '未知類別')}<small>${g.count} 筆</small></span>
                <span class="rank-pct">${(g.ratio * 100).toFixed(1)}%</span>
                <span class="rank-amt">${formatAmount(g.total)}</span>
                <span class="rank-bar"><i style="width:${(g.ratio * 100).toFixed(1)}%;background:${colorOf(g.categoryId)}"></i></span>
              </li>`,
              )
              .join('')}</ul>`
          : emptyState(`${year} 年還沒有支出`)
      }
    </section>

    ${
      r.top.length
        ? `<section class="card">
            <div class="section-head"><h2>全年最大的 ${r.top.length} 筆支出</h2></div>
            <ol class="top-list">${r.top
              .map(
                (t) => `<li><a href="#edit-${encodeURIComponent(t.id)}">
                  <span>${esc(map.get(t.categoryId)?.icon ?? '❔')} ${esc(t.note || map.get(t.categoryId)?.name || '')}<small>${t.date.slice(5).replace('-', '/')}</small></span>
                  <b class="expense">${formatAmount(t.amount)}</b></a></li>`,
              )
              .join('')}</ol>
          </section>`
        : ''
    }`;

  el.addEventListener('click', (e) => {
    const nav = e.target.closest('[data-year-nav]');
    if (nav) replaceRoute(`#stats-${year + Number(nav.dataset.yearNav)}`);
    const drill = e.target.closest('[data-drill]');
    if (drill) {
      // 全年的類別：在明細裡搜尋全部月份
      setListFilter({ categoryId: drill.dataset.drill, keyword: '', allMonths: true, accountId: '' });
      location.hash = `#list-${backMonth}`;
    }
  });

  return () => {
    const canvas = el.querySelector('[data-chart="bars"]');
    const draw = (p = 1) => el.isConnected && drawBars(canvas, bars, p);
    animateChart(draw);
    const redraw = () => (el.isConnected ? draw(1) : window.removeEventListener('resize', redraw));
    window.addEventListener('resize', redraw);
  };
}
