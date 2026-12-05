// UI only. All reading, maths, checks and JSON building happen in the Python package
// (gstr1/), which runs in the browser through Pyodide.
(() => {
  const $ = (id) => document.getElementById(id);
  const PY_FILES = ['__init__', 'util', 'workbook', 'model', 'monthly', 'register', 'profiles', 'build', 'validate', 'api'];
  const WHEELS = ['vendor/wheels/et_xmlfile-2.0.0-py3-none-any.whl', 'vendor/wheels/openpyxl-3.1.5-py2.py3-none-any.whl'];
  const STORE = 'gstr1.profiles.v2';
  const NIL_LABELS = {
    INTRAB2B: 'Intra-state supplies to registered persons', INTRAB2C: 'Intra-state supplies to unregistered persons',
    INTRB2B: 'Inter-state supplies to registered persons', INTRB2C: 'Inter-state supplies to unregistered persons',
  };
  const LAYOUTS = { 'monthly-sheets': 'Monthly sheets', 'sales-register': 'Sales register' };

  let api = null, info = null, profile = null, profileKey = null, model = null, res = null, fileName = '';
  const fmt = new Intl.NumberFormat('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const fmtQ = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 3 });
  const money = (x) => '₹ ' + fmt.format(+x || 0);
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  // ---------- helpers ----------
  function toast(msg) {
    const t = $('toast'); t.textContent = msg; t.classList.add('show');
    clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove('show'), 2200);
  }
  function busy(on, text) { $('busy').classList.toggle('hidden', !on); if (text) $('busyText').textContent = text; }
  function setStatus(kind, text) { const s = $('pyStatus'); s.className = 'status ' + kind; s.querySelector('span').textContent = text; }
  const profiles = () => { try { return JSON.parse(localStorage.getItem(STORE) || '{}'); } catch { return {}; } };
  function saveProfile() { const all = profiles(); all[profileKey] = profile; localStorage.setItem(STORE, JSON.stringify(all)); }
  const getPath = (obj, path) => path.split('.').reduce((o, k) => o?.[k], obj);
  function setPath(obj, path, val) {
    const ks = path.split('.'); const last = ks.pop();
    ks.reduce((o, k) => o[k], obj)[last] = val;
  }

  // ---------- start Python ----------
  const ready = (async () => {
    if (location.protocol === 'file:') {
      setStatus('failed', 'Open over http');
      $('uploadCard').insertAdjacentHTML('afterbegin', `<div class="notice">Browsers block Python when the page is opened as a file.
        Use the GitHub Pages link, or run <code>python -m gstr1 serve</code> in this folder.</div>`);
      throw new Error('file://');
    }
    $('drop').classList.add('disabled');
    const py = await loadPyodide({ indexURL: new URL('vendor/pyodide/', location.href).href });
    await py.loadPackage(WHEELS.map((w) => new URL(w, location.href).href));
    py.FS.mkdirTree('/home/pyodide/gstr1');
    await Promise.all(PY_FILES.map(async (f) => {
      const r = await fetch(`gstr1/${f}.py`, { cache: 'no-cache' });
      if (!r.ok) throw new Error(`gstr1/${f}.py: ${r.status}`);
      py.FS.writeFile(`/home/pyodide/gstr1/${f}.py`, await r.text());
    }));
    py.runPython("import sys; sys.path.insert(0, '/home/pyodide')");
    api = py.pyimport('gstr1.api');
    $('pyVer').textContent = py.runPython('import sys; sys.version.split()[0]');
    setStatus('ready', 'Python ready');
    $('drop').classList.remove('disabled');
  })().catch((e) => { if (e.message !== 'file://') { setStatus('failed', 'Python failed to load'); console.error(e); toast('Could not start Python: ' + e.message); } });

  // ---------- upload ----------
  const drop = $('drop');
  drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('over'); });
  drop.addEventListener('dragleave', () => drop.classList.remove('over'));
  drop.addEventListener('drop', (e) => { e.preventDefault(); drop.classList.remove('over'); if (e.dataTransfer.files[0]) openFile(e.dataTransfer.files[0]); });
  $('file').addEventListener('change', (e) => { if (e.target.files[0]) openFile(e.target.files[0]); e.target.value = ''; });
  $('btnChange').onclick = () => $('file').click();

  async function openFile(file) {
    await ready;
    if (!api) return;
    busy(true, 'Reading workbook…');
    await new Promise((r) => setTimeout(r, 30));
    try {
      const bytes = new Uint8Array(await file.arrayBuffer());
      info = JSON.parse(api.load(bytes));
      fileName = file.name;
      profileKey = info.gstin || 'layout:' + info.layout;
      profile = profiles()[profileKey] || JSON.parse(api.default_profile(info.layout, info.gstin, info.name));
      profile.layout = info.layout;
      if (info.gstin && !profile.gstin) profile.gstin = info.gstin;
      saveProfile();
      $('fileName').textContent = file.name;
      $('fileMeta').textContent = `${LAYOUTS[info.layout] || info.layout} layout · ${info.sheets.length} sheets · ${info.periods.filter((p) => p.kind === 'month').length} months with data`;
      $('uploadCard').classList.add('hidden');
      ['fileBar', 'review', 'actionBar'].forEach((id) => $(id).classList.remove('hidden'));
      $('btnSettings').disabled = false;
      fillPeriods(true);
    } catch (e) {
      console.error(e); toast('Could not read this workbook: ' + (e.message || e).toString().split('\n').slice(-2).join(' '));
    } finally { busy(false); }
  }

  // ---------- period ----------
  function fillPeriods(pickLatest) {
    const kind = profile.frequency === 'quarter' ? 'quarter' : 'month';
    document.querySelectorAll('#freq button').forEach((b) => b.classList.toggle('on', b.dataset.kind === kind));
    const sel = $('period'), prev = sel.value;
    const list = info.periods.filter((p) => p.kind === kind);
    sel.innerHTML = list.map((p) => `<option value="${p.key}">${esc(p.label)}</option>`).join('');
    if (!pickLatest && list.some((p) => p.key === prev)) sel.value = prev; else if (list.length) sel.value = list[list.length - 1].key;
    loadPeriod();
  }
  document.querySelectorAll('#freq button').forEach((b) => b.onclick = () => { profile.frequency = b.dataset.kind; saveProfile(); fillPeriods(true); });
  $('period').onchange = loadPeriod;

  function loadPeriod() {
    const key = $('period').value;
    if (!key) return;
    busy(true, 'Working out the figures…');
    setTimeout(() => {
      try {
        model = JSON.parse(api.prepare(key, JSON.stringify(profile)));
        $('fp').textContent = model.period.fp;
        recompute(); renderTables(); renderHeader();
      } catch (e) { console.error(e); toast('Error: ' + e.message); }
      finally { busy(false); }
    }, 20);
  }

  // ---------- compute (Python) ----------
  function recompute() {
    res = JSON.parse(api.build(JSON.stringify(model), JSON.stringify(profile)));
    renderKpis(); renderChecks(); renderDerived();
    $('fname').textContent = res.filename;
  }
  let debounce;
  const recomputeSoon = () => { clearTimeout(debounce); debounce = setTimeout(recompute, 120); };

  // ---------- render ----------
  function renderHeader() {
    $('clientChip').classList.remove('hidden');
    $('clientName').textContent = profile.name || 'Client';
    $('clientGstin').textContent = profile.gstin || 'GSTIN not set';
  }

  function renderKpis() {
    const t = res.totals;
    $('kTxval').textContent = money(t.returns_total);
    const parts = [['B2B', t.b2b], ['B2C', t.b2cs], ['Nil / exempt', t.nil]].filter(([, v]) => v);
    $('kSplit').textContent = parts.map(([k, v]) => `${k} ${fmt.format(v)}`).join(' · ') || '—';
    $('kTax').textContent = money(t.tax);
    $('kTaxSplit').textContent = t.tax ? `CGST ${fmt.format(t.camt)} · SGST ${fmt.format(t.samt)}${t.iamt ? ' · IGST ' + fmt.format(t.iamt) : ''}` : 'No taxable supplies';
    $('kInv').textContent = t.invoices;
    $('kDocs').textContent = model.docs.map((d) => `${d.from} → ${d.to}`).join(', ') || '—';
    const pur = model.info['Purchase (taxable)'];
    $('kPur').textContent = pur == null ? '—' : money(pur);
    $('kMargin').textContent = res.margin == null ? 'For information only' : `Margin ${res.margin}% on sales`;
  }

  let showOk = false;
  $('toggleOk').onclick = () => { showOk = !showOk; renderChecks(); };
  function renderChecks() {
    const c = res.checks, errors = c.filter((x) => x.level === 'error').length, warns = c.filter((x) => x.level === 'warn').length;
    const pill = $('checkSummary');
    pill.className = 'pill ' + (errors ? 'error' : warns ? 'warn' : 'ok');
    pill.textContent = errors || warns ? [errors && `${errors} error${errors > 1 ? 's' : ''}`, warns && `${warns} warning${warns > 1 ? 's' : ''}`].filter(Boolean).join(' · ') : `All ${c.length} checks passed`;
    const icon = { ok: '✓', warn: '!', error: '✕' };
    const ul = $('checks');
    ul.classList.toggle('hide-ok', !showOk);
    ul.innerHTML = c.map((x) => `<li class="${x.level}"><i>${icon[x.level]}</i><span>${esc(x.msg)}</span></li>`).join('')
      + (!showOk && !errors && !warns ? '<li class="empty">Everything looks right. Click “Show passed” to see each check.</li>' : '');
    $('toggleOk').textContent = showOk ? 'Hide passed' : `Show passed (${c.length - errors - warns})`;
  }

  const inp = (path, type = 'num', cls = '') => {
    const v = getPath(model, path);
    return `<input data-path="${path}" data-type="${type}" class="${cls}" value="${esc(v)}" ${type !== 'text' ? 'inputmode="decimal"' : ''}>`;
  };
  const out = (key) => `<span data-out="${key}"></span>`;
  const card = (title, sub, body) => `<section class="card"><header><h2>${title}<small>${sub || ''}</small></h2></header><div class="tbl-wrap">${body}</div></section>`;

  function renderTables() {
    let html = '';
    if (model.b2b.length) {
      const rows = model.b2b.flatMap((inv, i) => inv.items.map((it, k) => `<tr>
        <td>${k ? '' : esc(inv.inum)}</td><td>${k ? '' : esc(inv.idt)}</td><td>${k ? '' : `<code>${esc(inv.ctin)}</code><br><small class="muted">${esc(inv.name)}</small>`}</td>
        <td>${inv.pos}</td><td class="n">${it.rt}%</td><td class="n">${inp(`b2b.${i}.items.${k}.txval`)}</td><td class="n">${out(`b2b.${i}.${k}.tax`)}</td></tr>`)).join('');
      html += card('4A · B2B invoices', 'Registered buyers', `<table><thead><tr><th>Invoice</th><th>Date</th><th>Recipient</th><th>POS</th><th class="n">Rate</th><th class="n">Taxable value</th><th class="n">Tax</th></tr></thead><tbody>${rows}</tbody></table>`);
    }
    if (model.b2cs.length) {
      const rows = model.b2cs.map((r, i) => `<tr><td><span class="tag ${r.intra ? 'blue' : ''}">${r.intra ? 'Intra-state' : 'Inter-state'}</span></td><td>${r.pos}</td>
        <td class="n">${r.rt}%</td><td class="n">${inp(`b2cs.${i}.txval`)}</td><td class="n">${out(`b2cs.${i}.camt`)}</td><td class="n">${out(`b2cs.${i}.samt`)}</td><td class="n">${out(`b2cs.${i}.iamt`)}</td></tr>`).join('');
      html += card('7 · B2C (others)', 'Unregistered buyers, by rate and place of supply', `<table><thead><tr><th>Supply</th><th>POS</th><th class="n">Rate</th><th class="n">Taxable value</th><th class="n">CGST</th><th class="n">SGST</th><th class="n">IGST</th></tr></thead><tbody>${rows}</tbody></table>`);
    }
    const nilRows = Object.keys(NIL_LABELS).map((t) => `<tr><td>${NIL_LABELS[t]}</td><td class="n">${inp(`nil.${t}.nil_amt`)}</td><td class="n">${inp(`nil.${t}.expt_amt`)}</td><td class="n">${inp(`nil.${t}.ngsup_amt`)}</td></tr>`).join('');
    html += card('8 · Nil rated, exempted and non-GST', '', `<table><thead><tr><th>Description</th><th class="n">Nil rated</th><th class="n">Exempted</th><th class="n">Non-GST</th></tr></thead><tbody>${nilRows}</tbody></table>`);

    const hsnRows = ['hsn_b2b', 'hsn_b2c'].flatMap((sec) => model[sec].map((h, i) => `<tr>
      <td><span class="tag ${sec === 'hsn_b2b' ? 'blue' : ''}">${sec === 'hsn_b2b' ? 'B2B' : 'B2C'}</span></td><td><code>${esc(h.hsn)}</code></td>
      <td>${inp(`${sec}.${i}.desc`, 'text', 'wide')}</td><td>${inp(`${sec}.${i}.uqc`, 'text')}</td><td class="n">${h.rt}%</td>
      <td class="n">${inp(`${sec}.${i}.qty`)}</td><td class="n">${inp(`${sec}.${i}.txval`)}</td><td class="n">${out(`${sec}.${i}.tax`)}</td></tr>`)).join('');
    html += card('12 · HSN summary', 'Descriptions you type are remembered for this client',
      `<table><thead><tr><th></th><th>HSN</th><th>Description</th><th>UQC</th><th class="n">Rate</th><th class="n">Quantity</th><th class="n">Taxable value</th><th class="n">Tax</th></tr></thead>
       <tbody>${hsnRows || '<tr><td colspan="8" class="muted">No sales in this period</td></tr>'}</tbody>
       <tfoot><tr><td colspan="5">Total</td><td class="n">${out('hsn.qty')}</td><td class="n">${out('hsn.txval')}</td><td class="n">${out('hsn.tax')}</td></tr></tfoot></table>`);

    const docRows = model.docs.map((d, i) => `<tr><td>Invoices for outward supply</td><td>${inp(`docs.${i}.from`, 'text')}</td><td>${inp(`docs.${i}.to`, 'text')}</td>
      <td class="n">${inp(`docs.${i}.totnum`, 'int')}</td><td class="n">${inp(`docs.${i}.cancel`, 'int')}</td><td class="n"><b>${out(`docs.${i}.net`)}</b></td></tr>`).join('');
    html += card('13 · Documents issued', '', `<table><thead><tr><th>Nature of document</th><th>From</th><th>To</th><th class="n">Total</th><th class="n">Cancelled</th><th class="n">Net issued</th></tr></thead>
      <tbody>${docRows || '<tr><td colspan="6" class="muted">No invoices</td></tr>'}</tbody></table>`);

    const infoItems = Object.entries(model.info).map(([k, v]) => `<div><small>${esc(k)}</small>${typeof v === 'number' && k.includes('Purchase') ? money(v) : esc(v ?? '—')}</div>`).join('');
    html += `<section class="card"><header><h2>Source<small>${esc(fileName)}</small></h2></header><div class="info">${infoItems}</div></section>`;
    $('tables').innerHTML = html;
    renderDerived();
  }

  function renderDerived() {
    if (!res) return;
    const j = res.json, vals = {};
    (j.b2cs || []).forEach((r, i) => { vals[`b2cs.${i}.camt`] = r.camt; vals[`b2cs.${i}.samt`] = r.samt; vals[`b2cs.${i}.iamt`] = r.iamt; });
    model.b2b.forEach((inv, i) => {
      const jinv = (j.b2b || []).flatMap((c) => c.inv).find((x) => x.inum === inv.inum);
      inv.items.forEach((_, k) => { const d = jinv?.itms[k]?.itm_det || {}; vals[`b2b.${i}.${k}.tax`] = (d.iamt || 0) + (d.camt || 0) + (d.samt || 0); });
    });
    let q = 0, tv = 0, tx = 0;
    ['hsn_b2b', 'hsn_b2c'].forEach((sec) => model[sec].forEach((h, i) => {
      const r = j.hsn[sec][i] || {}; const t = (r.iamt || 0) + (r.camt || 0) + (r.samt || 0);
      vals[`${sec}.${i}.tax`] = t; q += +h.qty || 0; tv += +h.txval || 0; tx += t;
    }));
    vals['hsn.txval'] = tv; vals['hsn.tax'] = tx;
    model.docs.forEach((d, i) => { vals[`docs.${i}.net`] = (parseInt(d.totnum) || 0) - (parseInt(d.cancel) || 0); });
    document.querySelectorAll('[data-out]').forEach((el) => {
      const k = el.dataset.out;
      if (k === 'hsn.qty') { el.textContent = fmtQ.format(q); return; }
      const v = vals[k];
      if (v === undefined) { el.textContent = '—'; el.className = 'zero'; return; }
      el.className = v ? '' : 'zero';
      el.textContent = k.endsWith('.net') ? v : fmt.format(v);
    });
  }

  // edits
  $('tables').addEventListener('input', (e) => {
    const el = e.target; if (!el.dataset.path) return;
    const t = el.dataset.type;
    const v = t === 'text' ? el.value : t === 'int' ? (parseInt(el.value, 10) || 0) : (parseFloat(el.value) || 0);
    setPath(model, el.dataset.path, v);
    const m = el.dataset.path.match(/^(hsn_b2[bc])\.(\d+)\.desc$/);
    if (m) { profile.hsn_desc = profile.hsn_desc || {}; profile.hsn_desc[model[m[1]][+m[2]].hsn] = v; saveProfile(); }
    recomputeSoon();
  });

  // ---------- actions ----------
  const jsonText = () => JSON.stringify(res.json);
  $('btnDownload').onclick = () => {
    recompute();
    const errors = res.checks.filter((c) => c.level === 'error').length;
    if (errors && !confirm(`There ${errors > 1 ? 'are' : 'is'} ${errors} error${errors > 1 ? 's' : ''} in the checks. Download anyway?`)) return;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([jsonText()], { type: 'application/json' }));
    a.download = res.filename; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
    toast('Saved ' + res.filename);
  };
  $('btnCopy').onclick = async () => {
    recompute();
    try { await navigator.clipboard.writeText(jsonText()); toast('JSON copied to clipboard'); } catch { toast('Copy was blocked by the browser'); }
  };
  $('btnPreview').onclick = () => { recompute(); $('preview').textContent = JSON.stringify(res.json, null, 2); $('previewDlg').showModal(); };

  // ---------- settings ----------
  const FIELDS = ['name', 'gstin', 'version', 'style', 'hsn', 'uqc', 'prefix', 'frequency'];
  $('btnSettings').onclick = () => {
    const f = $('settingsDlg').querySelector('form');
    f.style.innerHTML = Object.entries(info.styles).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join('');
    FIELDS.forEach((k) => f[k].value = profile[k] ?? '');
    $('settingsDlg').showModal();
  };
  $('settingsDlg').addEventListener('close', () => {
    const f = $('settingsDlg').querySelector('form'), action = $('settingsDlg').returnValue;
    if (action === 'save') {
      FIELDS.forEach((k) => profile[k] = f[k].value.trim());
      profile.gstin = profile.gstin.toUpperCase();
      saveProfile(); renderHeader(); fillPeriods(false); toast('Settings saved');
    } else if (action === 'reset') {
      profile = JSON.parse(api.default_profile(info.layout, info.gstin, info.name));
      saveProfile(); renderHeader(); fillPeriods(false); toast('Settings reset');
    }
  });
})();
