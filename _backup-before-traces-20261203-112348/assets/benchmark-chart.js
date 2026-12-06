/* Offline, accessible SVG chart. Values come from the canonical benchmark CSV. */
(() => {
  'use strict';
  const data = window.BENCHMARK_DATA;
  const host = document.getElementById('benchmark-chart');
  if (!data || !host) return;
  const benches = ['vvadd', 'cmult', 'bsearch', 'mfilt', 'sort'];
  const config = ['baseline', 'cache', 'btb'];
  const labels = ['Baseline', 'Cache optimization', 'Cache + BTB'];
  const colors = ['#8494a4', '#1266bd', '#bf541b'];
  const detail = document.getElementById('chart-detail');
  const caption = document.getElementById('chart-caption');
  const baseline = document.getElementById('show-baseline');
  const buttons = Array.from(document.querySelectorAll('[data-metric]'));
  const fmt = new Intl.NumberFormat('en-US');
  let metric = 'speedup';
  const row = (b, c) => data.find(d => d.benchmark === b && d.configuration === c);
  function value(b, c) {
    const r = row(b, c);
    return metric === 'speedup' ? row(b, 'baseline').num_cycles / r.num_cycles : metric === 'cycles' ? r.num_cycles : r.num_cycles / r.num_inst;
  }
  function render() {
    const active = baseline.checked ? [0, 1, 2] : [1, 2];
    const groups = [...benches];
    if (metric === 'speedup') groups.push('Geomean');
    const vals = groups.map(b => config.map(c => b === 'Geomean' ? Math.exp(benches.reduce((s,n) => s + Math.log(value(n,c)), 0) / benches.length) : value(b,c)));
    const max = Math.max(...vals.flatMap(v => active.map(c => v[c])));
    const step = metric === 'speedup' ? 1 : metric === 'cpi' ? (max > 4 ? 2 : 1) : max > 50000 ? 20000 : 5000;
    const ymax = Math.ceil(max * 1.12 / step) * step;
    const left = 72, right = 878, top = 48, bottom = 365, width = (right-left)/groups.length;
    const format = x => metric === 'cycles' ? fmt.format(x) : x.toFixed(2) + (metric === 'speedup' ? '×' : '');
    const heading = {speedup:'Cycle speedup vs. baseline',cycles:'Execution cycles',cpi:'Cycles per committed instruction'}[metric];
    let svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 430" role="img" aria-labelledby="chart-title chart-desc"><title id="chart-title">${heading}</title><desc id="chart-desc">Grouped benchmark comparison. Each bar is keyboard focusable. Exact measurements are also available in the data tables below.</desc><g font-family="Segoe UI,Arial,sans-serif" font-size="14" fill="#263e52"><text x="${left}" y="24">${heading}</text>`;
    for (let t=0;t<=ymax;t+=step) {
      const y = bottom-t/ymax*(bottom-top);
      svg += `<line x1="${left}" x2="${right}" y1="${y}" y2="${y}" stroke="#dce4eb"/><text x="${left-12}" y="${y+5}" text-anchor="end">${metric==='cycles'?(t===0?'0':t/1000+'k'):t+(metric==='speedup'?'×':'')}</text>`;
    }
    if (metric==='speedup') {
      const y=bottom-(bottom-top)/ymax;
      svg+=`<line x1="${left}" x2="${right}" y1="${y}" y2="${y}" stroke="#8698a9" stroke-dasharray="4 4"/>`;
    }
    groups.forEach((b,bi) => {
      const center=left+(bi+.5)*width, bw=metric==='cycles'?30:27;
      active.forEach((ci, ai) => {
        const v=vals[bi][ci], h=v/ymax*(bottom-top), x=center-active.length*(bw+5)/2+ai*(bw+5), y=bottom-h;
        const r=b==='Geomean'?null:row(b,config[ci]);
        const text = `${b} · ${labels[ci]}: ${format(v)}${r ? `; ${fmt.format(r.num_cycles)} cycles; ${fmt.format(r.num_inst)} instructions; CPI ${(r.num_cycles/r.num_inst).toFixed(3)}` : '; equal-weight geometric mean over five benchmarks'}`;
        svg+=`<rect class="bar" tabindex="0" data-detail="${text}" aria-label="${text}" x="${x}" y="${y}" width="${bw}" height="${h}" fill="${colors[ci]}" rx="1"><title>${text}</title></rect>`;
        // Cycle totals are in the tooltip/table; omitting bar labels avoids overlap.
        if(metric!=='cycles') svg+=`<text pointer-events="none" x="${x+bw/2}" y="${y-9}" text-anchor="middle" font-size="12">${v.toFixed(2)}</text>`;
      });
      svg+=`<text x="${center}" y="395" text-anchor="middle" font-weight="${b==='Geomean'?700:400}">${b}</text>`;
    });
    host.innerHTML=svg+'</g></svg>';
    host.querySelectorAll('.bar').forEach(bar => {
      const show=()=>{detail.textContent=bar.dataset.detail;};
      bar.addEventListener('pointerenter',show);bar.addEventListener('focus',show);bar.addEventListener('click',show);
    });
    caption.textContent = metric==='speedup' ? 'Speedup = baseline cycles / configuration cycles. The geometric mean gives equal weight to each benchmark.' : metric==='cycles' ? 'Absolute cycle counts use the same reported measurement interval within each benchmark.' : 'CPI = cycles / committed instructions, calculated from the integer counters.';
    detail.textContent = 'Hover, focus, or tap a bar for exact measurements. On a small screen, swipe the chart horizontally.';
    buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.metric===metric)));
  }
  buttons.forEach(b=>b.addEventListener('click',()=>{metric=b.dataset.metric;render();}));
  baseline.addEventListener('change',render);
  render();
})();
