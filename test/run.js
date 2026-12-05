// Node test: node test/run.js <workbook.xlsx> [filed.json]
const fs = require('fs'), path = require('path'), vm = require('vm');
const ctx = { window: {}, console, localStorage: { getItem: () => null, setItem() {} } };
ctx.XLSX = require(path.join(__dirname, '../lib/xlsx.full.min.js'));
ctx.window = ctx; vm.createContext(ctx);
['settings', 'readWorkbook', 'extract', 'buildJson', 'validate'].forEach(f =>
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../src', f + '.js'), 'utf8'), ctx));
const GST = ctx.GST, s = GST.settings.load();
const wb = ctx.XLSX.read(fs.readFileSync(process.argv[2]), { type: 'buffer', cellDates: true });
const months = [];
wb.SheetNames.forEach(n => { const p = GST.readWorkbook.parseMonthName(n); if (p) months.push({ sheet: n, ...p }); });
months.sort((a, b) => a.year - b.year || a.month - b.month);
const expect = { 'Oct 26': [191498, 3535, 'NKS0924', 'NKS1060', 137], 'Nov 26': [201705, 3430, 'NKS1061', 'NKS1201', 141] };
let fail = 0;
months.forEach((m, i) => {
  const d = GST.extract.forMonth(wb, m, s.prefix); d.nilAmt = d.txval;
  const prev = i ? GST.extract.forMonth(wb, months[i - 1], s.prefix) : null;
  const got = [d.txval, d.qty, d.from, d.to, d.totnum];
  const e = expect[m.sheet], ok = !e || JSON.stringify(e) === JSON.stringify(got);
  if (!ok) fail++;
  console.log(m.sheet.padEnd(9), JSON.stringify(got), e ? (ok ? 'PASS' : 'FAIL expected ' + JSON.stringify(e)) : '');
  GST.validate(d, s, prev).filter(x => x.level !== 'ok').forEach(x => console.log('   ', x.level, x.msg));
  if (process.argv[3] && m.sheet === 'Nov 26') {
    const strip = o => { const c = JSON.parse(JSON.stringify(o)); delete c.chksum; delete c.flag; delete c.fil_dt; return c; };
    const sortKeys = o => Array.isArray(o) ? o.map(sortKeys) : o && typeof o === 'object' ? Object.keys(o).sort().reduce((a, k) => (a[k] = sortKeys(o[k]), a), {}) : o;
    const a = JSON.stringify(sortKeys(strip(GST.buildJson(d, s)))), b = JSON.stringify(sortKeys(strip(JSON.parse(fs.readFileSync(process.argv[3])))));
    const same = a === b; if (!same) { fail++; console.log(a); console.log(b); }
    console.log('   compare with filed JSON:', same ? 'IDENTICAL' : 'DIFFERENT');
  }
});
process.exit(fail ? 1 : 0);
