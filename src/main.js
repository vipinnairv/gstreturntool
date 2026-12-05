// UI wiring
(function () {
  const $ = id => document.getElementById(id);
  const FIELDS = ['gstin', 'hsn', 'desc', 'uqc', 'version', 'prefix'];
  let settings = GST.settings.load(), wb = null, months = [], data = null, prev = null;

  // Settings
  function fillSettings() { FIELDS.forEach(f => $('s_' + f).value = settings[f]); }
  $('btnSettings').onclick = () => { fillSettings(); $('settings').classList.toggle('hidden'); };
  $('btnSaveSettings').onclick = () => {
    FIELDS.forEach(f => settings[f] = $('s_' + f).value.trim());
    settings.gstin = settings.gstin.toUpperCase();
    GST.settings.save(settings); $('settings').classList.add('hidden'); loadMonth();
  };
  $('btnResetSettings').onclick = () => { settings = Object.assign({}, GST.settings.DEFAULTS); fillSettings(); };

  // Upload
  const drop = $('drop');
  drop.onclick = () => $('file').click();
  drop.ondragover = e => { e.preventDefault(); drop.classList.add('over'); };
  drop.ondragleave = () => drop.classList.remove('over');
  drop.ondrop = e => { e.preventDefault(); drop.classList.remove('over'); if (e.dataTransfer.files[0]) openFile(e.dataTransfer.files[0]); };
  $('file').onchange = e => { if (e.target.files[0]) openFile(e.target.files[0]); };

  async function openFile(file) {
    try {
      const r = await GST.readWorkbook.load(file);
      wb = r.wb; months = r.months;
      $('fileInfo').textContent = `${file.name} – month sheets: ${months.map(m => m.sheet).join(', ') || 'none found'}`;
      const sel = $('month'); sel.innerHTML = '';
      months.forEach((m, i) => sel.add(new Option(m.sheet, i)));
      sel.value = months.length - 1;
      $('monthRow').classList.toggle('hidden', !months.length);
      loadMonth();
    } catch (e) { $('fileInfo').textContent = 'Could not read file: ' + e.message; }
  }
  $('month').onchange = loadMonth;

  function loadMonth() {
    if (!wb || !months.length) return;
    const i = +$('month').value, m = months[i];
    data = GST.extract.forMonth(wb, m, settings.prefix);
    data.nilAmt = data.txval;
    prev = i > 0 ? GST.extract.forMonth(wb, months[i - 1], settings.prefix) : null;
    $('r_hsn').textContent = settings.hsn; $('r_desc').textContent = settings.desc; $('r_uqc').textContent = settings.uqc;
    $('e_qty').value = data.qty ?? ''; $('e_txval').value = data.txval; $('e_nil').value = data.nilAmt;
    $('e_from').value = data.from; $('e_to').value = data.to; $('e_totnum').value = data.totnum; $('e_cancel').value = 0;
    const margin = data.purchase ? ((data.txval - data.purchase) / data.txval * 100).toFixed(2) + ' %' : '–';
    $('info').innerHTML = `<tr><th>Return period</th><td>${String(m.month).padStart(2, '0')}${m.year}</td></tr>
      <tr><th>Invoices read</th><td>${data.rows.length} (sheet "${m.sheet}")</td></tr>
      <tr><th>Quantity source</th><td>${data.qtyInfo.column ? `Inventory column ${data.qtyInfo.column}, rows ${data.qtyInfo.rows}` : data.qtyInfo.note}</td></tr>
      <tr><th>Purchase (taxable)</th><td>${data.purchase ?? '–'}</td></tr>
      <tr><th>Margin on sales</th><td>${margin}</td></tr>`;
    $('review').classList.remove('hidden'); $('download').classList.remove('hidden');
    $('e_txval').oninput = () => { $('e_nil').value = $('e_txval').value; refresh(); };
    refresh();
  }

  function readEdits() {
    data.qty = parseFloat($('e_qty').value) || 0;
    data.txval = parseFloat($('e_txval').value) || 0;
    data.nilAmt = parseFloat($('e_nil').value) || 0;
    data.from = $('e_from').value.trim(); data.to = $('e_to').value.trim();
    data.totnum = parseInt($('e_totnum').value, 10) || 0;
    data.cancel = parseInt($('e_cancel').value, 10) || 0;
  }
  function refresh() {
    readEdits();
    $('r_net').textContent = data.totnum - data.cancel;
    const msgs = GST.validate(data, settings, prev);
    $('msgs').innerHTML = msgs.map(x => `<div class="msg ${x.level}">${x.level.toUpperCase()}: ${x.msg.replace(/</g, '&lt;')}</div>`).join('');
    $('preview').textContent = JSON.stringify(GST.buildJson(data, settings), null, 2);
    $('fname').textContent = GST.fileName(settings, data);
  }
  ['e_qty', 'e_nil', 'e_from', 'e_to', 'e_totnum', 'e_cancel'].forEach(id => $(id).oninput = refresh);

  $('btnGen').onclick = () => {
    refresh();
    const blob = new Blob([JSON.stringify(GST.buildJson(data, settings))], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob); a.download = GST.fileName(settings, data); a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  $('btnCopy').onclick = async () => {
    refresh();
    try { await navigator.clipboard.writeText(JSON.stringify(GST.buildJson(data, settings))); $('btnCopy').textContent = 'Copied'; }
    catch (e) { $('btnCopy').textContent = 'Copy failed'; }
    setTimeout(() => $('btnCopy').textContent = 'Copy JSON', 1500);
  };
})();
