// Load workbook with SheetJS and detect monthly sheets like "Nov 26" / "April 26"
window.GST = window.GST || {};
GST.readWorkbook = (function () {
  const MONTHS = ['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec'];

  function parseMonthName(name) {
    const m = String(name).trim().match(/^([A-Za-z]+)\.?\s*[-' ]?\s*(\d{2}|\d{4})$/);
    if (!m) return null;
    const idx = MONTHS.indexOf(m[1].slice(0, 3).toLowerCase());
    if (idx < 0) return null;
    let year = parseInt(m[2], 10);
    if (year < 100) year += 2000;
    return { month: idx + 1, year };
  }

  async function load(file) {
    const buf = await file.arrayBuffer();
    const wb = XLSX.read(buf, { type: 'array', cellDates: true });
    const months = [];
    wb.SheetNames.forEach(n => {
      const p = parseMonthName(n);
      if (p) months.push({ sheet: n, month: p.month, year: p.year });
    });
    months.sort((a, b) => (a.year - b.year) || (a.month - b.month));
    return { wb, months };
  }

  return { load, parseMonthName, MONTHS };
})();
