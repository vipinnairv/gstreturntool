// Build GSTR-1 JSON in the portal layout
window.GST = window.GST || {};
GST.buildJson = function (d, s) {
  const r2 = x => Math.round((Number(x) || 0) * 100) / 100;
  const fp = String(d.month).padStart(2, '0') + d.year;
  const line = (qty, txval) => ({
    num: 1, hsn_sc: s.hsn, desc: s.desc, uqc: s.uqc,
    qty: r2(qty), rt: 0, txval: r2(txval), iamt: 0, camt: 0, samt: 0
  });
  const doc_det = [];
  for (let i = 1; i <= 12; i++) doc_det.push({ doc_num: i, docs: [] });
  const totnum = parseInt(d.totnum, 10) || 0, cancel = parseInt(d.cancel, 10) || 0;
  if (totnum > 0) doc_det[0].docs.push({ num: 1, from: d.from, to: d.to, totnum, cancel, net_issue: totnum - cancel });
  return {
    gstin: s.gstin, fp, version: s.version, hash: 'hash', gt: 0.0, cur_gt: 0.0,
    hsn: { hsn_b2b: [line(0, 0)], hsn_b2c: [line(d.qty, d.txval)] },
    nil: { inv: [
      { sply_ty: 'INTRAB2B', expt_amt: 0, nil_amt: 0, ngsup_amt: 0 },
      { sply_ty: 'INTRAB2C', expt_amt: 0, nil_amt: r2(d.nilAmt != null ? d.nilAmt : d.txval), ngsup_amt: 0 },
      { sply_ty: 'INTRB2B', expt_amt: 0, nil_amt: 0, ngsup_amt: 0 },
      { sply_ty: 'INTRB2C', expt_amt: 0, nil_amt: 0, ngsup_amt: 0 }
    ] },
    doc_issue: { doc_det }
  };
};
GST.fileName = (s, d) => `returns_GSTR1_${s.gstin}_${String(d.month).padStart(2, '0')}${d.year}.json`;
