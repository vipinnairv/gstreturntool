// Validation checks. Returns [{level:'error'|'warn'|'ok', msg}]
window.GST = window.GST || {};
GST.validate = function (d, s, prev) {
  const out = [], err = m => out.push({ level: 'error', msg: m }), warn = m => out.push({ level: 'warn', msg: m }), ok = m => out.push({ level: 'ok', msg: m });
  const has = x => x !== undefined && x !== null && x !== '';
  const near = (a, b) => Math.abs(Number(a) - Number(b)) < 0.01;

  if (!/^24[0-9A-Z]{13}$/.test(s.gstin)) err('GSTIN must be 15 characters starting with state code 24'); else ok('GSTIN format OK');
  if (!d.rows.length) err(`Sheet "${d.sheet}" has no ${s.prefix} invoices from row 4`);

  // Continuity
  const nums = d.rows.map(r => r.n);
  if (nums.some(n => n === null)) warn('Some invoice numbers could not be parsed');
  const seen = new Set(), dups = [], gaps = [];
  nums.forEach((n, i) => {
    if (n === null) return;
    if (seen.has(n)) dups.push(d.rows[i].no); seen.add(n);
    if (i > 0 && nums[i - 1] !== null && n !== nums[i - 1] + 1 && n > nums[i - 1] + 1) gaps.push(`${d.rows[i - 1].no} → ${d.rows[i].no}`);
    if (i > 0 && nums[i - 1] !== null && n < nums[i - 1]) warn(`Invoice ${d.rows[i].no} is out of order (row ${d.rows[i].row})`);
  });
  if (dups.length) err('Duplicate invoice numbers: ' + dups.join(', '));
  if (gaps.length) err('Gaps in invoice numbers: ' + gaps.join('; '));
  if (d.rows.length && !dups.length && !gaps.length) ok('Invoice numbers continuous');

  // Dates
  const bad = d.rows.filter(r => !r.date || r.date.getMonth() + 1 !== d.month || r.date.getFullYear() !== d.year);
  if (bad.length) warn(`${bad.length} invoice(s) with missing date or date outside the month: ` + bad.slice(0, 10).map(r => r.no).join(', '));
  else if (d.rows.length) ok('All invoice dates inside the month');

  if (!near(d.nilAmt, d.txval)) err(`Nil rated amount ${d.nilAmt} differs from HSN taxable value ${d.txval}`);
  const tot = parseInt(d.totnum, 10), can = parseInt(d.cancel, 10) || 0;
  if (can < 0 || can > tot) err('Cancelled must be between 0 and total documents');
  if (!(Number(d.qty) > 0)) err('Quantity must be greater than 0' + (d.qtyInfo && d.qtyInfo.note ? ' (' + d.qtyInfo.note + ')' : ''));

  if (prev && prev.rows.length && d.rows.length) {
    const last = prev.rows[prev.rows.length - 1].n, first = d.rows[0].n;
    if (last !== null && first !== null && first !== last + 1) err(`First invoice ${d.rows[0].no} is not the one after previous month's last ${prev.rows[prev.rows.length - 1].no}`);
    else ok('Series continues from previous month');
  }

  // Cross checks against cached values
  const c = d.cross || {};
  if (has(c.hsnTxval) && !near(c.hsnTxval, d.txval)) warn(`"Sales HSN Summary" col H shows ${c.hsnTxval}, computed ${d.txval}`);
  if (has(c.hsnQty) && !near(c.hsnQty, d.qty)) warn(`"Sales HSN Summary" col F shows ${c.hsnQty}, computed ${d.qty}`);
  if (d.cachedTotal !== undefined && typeof d.cachedTotal === 'number' && !near(d.cachedTotal, d.txval)) warn(`Month sheet Total row col M shows ${d.cachedTotal}, computed ${d.txval}`);
  if (d.qtyInfo && typeof d.qtyInfo.cached === 'number' && !near(d.qtyInfo.cached, d.qty)) warn(`Inventory Total cell shows ${d.qtyInfo.cached}, rows 6–12 sum to ${d.qty}`);
  if (has(c.from) && String(c.from).trim() !== d.from) warn(`"Invoice Nos" from = ${c.from}, sheet gives ${d.from}`);
  if (has(c.to) && String(c.to).trim() !== d.to) warn(`"Invoice Nos" to = ${c.to}, sheet gives ${d.to}`);
  if (has(c.count) && !near(c.count, d.totnum)) warn(`"Invoice Nos" count = ${c.count}, sheet gives ${d.totnum}`);
  return out;
};
