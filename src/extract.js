// Pull GSTR-1 figures for one month from the workbook
window.GST = window.GST || {};
GST.extract = (function () {
  const U = () => XLSX.utils;

  function cell(ws, addr) { const c = ws && ws[addr]; return c ? c.v : undefined; }
  function cellRC(ws, r, c) { return cell(ws, U().encode_cell({ r, c })); }
  function num(v) {
    if (v === undefined || v === null || v === '') return 0;
    if (typeof v === 'number') return v;
    const n = parseFloat(String(v).replace(/[,\s₹]/g, ''));
    return isNaN(n) ? 0 : n;
  }
  function toDate(v) {
    if (Object.prototype.toString.call(v) === '[object Date]') return isNaN(v) ? null : v;
    if (typeof v === 'number' && v > 20000 && v < 80000) {
      const d = XLSX.SSF.parse_date_code(v);
      return new Date(d.y, d.m - 1, d.d);
    }
    if (typeof v === 'string') {
      const m = v.trim().match(/^(\d{1,2})[\/\-.](\d{1,2})[\/\-.](\d{2,4})$/);
      if (m) { let y = +m[3]; if (y < 100) y += 2000; return new Date(y, +m[2] - 1, +m[1]); }
    }
    return null;
  }
  function sameMonth(d, month, year) { return d && d.getMonth() + 1 === month && d.getFullYear() === year; }
  function invNum(s, prefix) {
    const m = String(s).trim().match(new RegExp('^' + prefix + '\\s*0*(\\d+)$', 'i'));
    return m ? parseInt(m[1], 10) : null;
  }

  // Invoices from the month sheet: rows from row 4 while column A starts with prefix
  function invoices(wb, sheet, prefix) {
    const ws = wb.Sheets[sheet];
    if (!ws) return null;
    const rows = [];
    for (let r = 3; r < 5000; r++) {
      const a = cellRC(ws, r, 0);
      if (a === undefined || !String(a).trim().toUpperCase().startsWith(prefix.toUpperCase())) break;
      let date = null;
      for (let c = 1; c <= 3 && !date; c++) date = toDate(cellRC(ws, r, c));
      rows.push({
        row: r + 1, no: String(a).trim(), n: invNum(a, prefix), date,
        exempt: num(cellRC(ws, r, 4)), taxable: num(cellRC(ws, r, 5))
      });
    }
    // Total row cached value (column M) for cross check
    let cachedTotal;
    for (let r = 3 + rows.length; r < 3 + rows.length + 10; r++) {
      const vals = [0, 1, 2].map(c => String(cellRC(ws, r, c) || ''));
      if (vals.some(v => /total/i.test(v))) { cachedTotal = cellRC(ws, r, 12); break; }
    }
    return { rows, cachedTotal };
  }

  // Inventory: find the header row holding month dates (row 3 in the current workbook, row 5 in older
  // layouts), take the column for this month and sum item rows below it up to the "Total" row.
  function quantity(wb, month, year) {
    const ws = wb.Sheets['Inventory'] || wb.Sheets[wb.SheetNames.find(n => /inventory/i.test(n))];
    if (!ws || !ws['!ref']) return { qty: null, note: 'Inventory sheet not found' };
    const range = U().decode_range(ws['!ref']);
    for (let hr = 0; hr <= Math.min(range.e.r, 10); hr++) {
      for (let c = 0; c <= range.e.c; c++) {
        if (!sameMonth(toDate(cellRC(ws, hr, c)), month, year)) continue;
        let q = 0, cached, r;
        for (r = hr + 1; r <= Math.min(range.e.r, hr + 60); r++) {
          if (/total/i.test(String(cellRC(ws, r, 1) || ''))) { cached = cellRC(ws, r, c); break; }
          q += num(cellRC(ws, r, c));
        }
        return { qty: q, cached, column: U().encode_col(c), rows: `${hr + 2}-${r}` };
      }
    }
    return { qty: null, note: 'No Inventory column dated in this month' };
  }

  // Find a row in a summary sheet that belongs to the month (date cell or month-name text)
  function findMonthRow(ws, month, year) {
    if (!ws || !ws['!ref']) return -1;
    const range = U().decode_range(ws['!ref']);
    const mName = GST.readWorkbook.MONTHS[month - 1];
    for (let r = 0; r <= range.e.r; r++) {
      for (let c = 0; c <= 2; c++) {
        const v = cellRC(ws, r, c);
        if (v === undefined) continue;
        if (sameMonth(toDate(v), month, year)) return r;
        const p = GST.readWorkbook.parseMonthName(v);
        if (p && p.month === month && p.year === year) return r;
        if (typeof v === 'string' && v.toLowerCase().startsWith(mName) &&
            (v.includes(String(year)) || v.includes(String(year).slice(2)))) return r;
      }
    }
    return -1;
  }

  function crossCheck(wb, month, year) {
    const out = {};
    const hsn = wb.Sheets['Sales HSN Summary'];
    const r1 = findMonthRow(hsn, month, year);
    if (r1 >= 0) { out.hsnQty = cell(hsn, 'F' + (r1 + 1)); out.hsnTxval = cell(hsn, 'H' + (r1 + 1)); }
    const inv = wb.Sheets['Invoice Nos'];
    const r2 = findMonthRow(inv, month, year);
    if (r2 >= 0) { out.from = cell(inv, 'C' + (r2 + 1)); out.to = cell(inv, 'D' + (r2 + 1)); out.count = cell(inv, 'E' + (r2 + 1)); }
    return out;
  }

  // Informational: sum "Purchase" sheet column E (Purchase Taxable) for bills dated in the month
  function purchase(wb, month, year) {
    const ws = wb.Sheets['Purchase'];
    if (!ws || !ws['!ref']) return null;
    const range = U().decode_range(ws['!ref']);
    let sum = 0, found = false;
    for (let r = 0; r <= range.e.r; r++) {
      if (sameMonth(toDate(cellRC(ws, r, 0)), month, year)) { sum += num(cellRC(ws, r, 4)); found = true; }
    }
    return found ? sum : null;
  }

  function forMonth(wb, m, prefix) {
    const inv = invoices(wb, m.sheet, prefix);
    const rows = inv ? inv.rows : [];
    const txval = rows.reduce((s, x) => s + x.exempt + x.taxable, 0);
    const q = quantity(wb, m.month, m.year);
    return {
      month: m.month, year: m.year, sheet: m.sheet,
      rows, txval: Math.round(txval * 100) / 100,
      qty: q.qty, qtyInfo: q,
      from: rows.length ? rows[0].no : '', to: rows.length ? rows[rows.length - 1].no : '',
      totnum: rows.length, cancel: 0,
      cachedTotal: inv && inv.cachedTotal,
      cross: crossCheck(wb, m.month, m.year),
      purchase: purchase(wb, m.month, m.year)
    };
  }

  return { forMonth, invoices, num, invNum };
})();
