// Renders a server quote as price lines. Wording follows what the API says about finality.
import { cash, fmtShort, t, type Quote } from './core';

export function totalNote(q: Quote) {
  return q.final_total_confirmed ? t('b.includesAll') : t('b.finalNote');
}

export function linesHtml(q: Quote): string {
  const rows: string[] = [];
  const row = (label: string, value: string, cls = '') => rows.push(`<div class="${cls}"><span>${label}</span><span>${value}</span></div>`);
  if (q.billing === 'monthly') {
    const m = q.months ?? 1;
    row(m === 1 ? t('b.monthTimes', { rate: cash(q.monthly_rate_xaf ?? 0) }) : t('b.monthsTimes', { n: m, rate: cash(q.monthly_rate_xaf ?? 0) }), cash(q.subtotal_xaf), 'u');
    rows.push(`<div><span>${fmtShort(q.checkin)} – ${fmtShort(q.checkout)}</span><span></span></div>`);
  } else {
    const rates = q.nightly_rates ?? [];
    const uniform = rates.length > 0 && rates.every((r) => r.rate_xaf === rates[0].rate_xaf);
    row(uniform ? (q.nights === 1 ? t('b.nightTimes', { rate: cash(rates[0].rate_xaf) }) : t('b.nightsTimes', { n: q.nights, rate: cash(rates[0].rate_xaf) })) : `${t('b.accommodation')} · ${q.nights}`, cash(q.subtotal_xaf), 'u');
    if (rates.length) {
      rows.push(`<details class="nightly"><summary class="link" style="font-size:14px">${t('b.nightly')}</summary><ul style="margin-top:8px;display:grid;gap:4px;max-height:180px;overflow:auto;font-size:14px;color:var(--color-muted)">${rates.map((r) => `<li style="display:flex;justify-content:space-between"><span>${fmtShort(r.date)}</span><span>${cash(r.rate_xaf)}</span></li>`).join('')}</ul></details>`);
    }
    if (q.mandatory_fees_xaf) row(t('b.fees'), cash(q.mandatory_fees_xaf));
    if (q.tax_status === 'verified_configuration' && q.configured_tax_xaf) row(t('b.tax'), cash(q.configured_tax_xaf));
  }
  row(q.final_total_confirmed ? t('b.totalFinal') : t('b.total'), cash(q.total_estimate_xaf), 'total');
  rows.push(`<p class="quote-msg">${totalNote(q)}</p>`);
  return rows.join('');
}
