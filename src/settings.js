// Settings stored in localStorage
window.GST = window.GST || {};
GST.settings = (function () {
  const KEY = 'gstr1gen.settings';
  const DEFAULTS = {
    gstin: '24AKCPK5543Q1ZT',
    hsn: '0709',
    desc: 'OTHER VEGETABLES, FRESH OR CHILLED',
    uqc: 'KGS',
    version: 'GST3.2.2',
    prefix: 'NKS'
  };
  function load() {
    try { return Object.assign({}, DEFAULTS, JSON.parse(localStorage.getItem(KEY) || '{}')); }
    catch (e) { return Object.assign({}, DEFAULTS); }
  }
  function save(s) { localStorage.setItem(KEY, JSON.stringify(s)); }
  return { load, save, DEFAULTS };
})();
