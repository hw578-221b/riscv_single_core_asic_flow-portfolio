/* Offline SVG chart. All metrics derive from the integer benchmark counters. */
(() => {
  'use strict';
  const data = window.BENCHMARK_DATA;
  const host = document.getElementById('benchmark-chart');
  if (!data || !host) return;
  const benches = ['vvadd', 'cmult', 'bsearch', 'mfilt', 'sort'];
  const configs = ['baseline', 'cache', 'btb'];
  const labels = ['Baseline', 'Cache optimization', 'Cache + BTB'];
  const colors = ['#8494a4', '#1266bd', '#bf541b'];
  const detail = document.getElementById('chart-detail');
  const caption = document.getElementById('chart-caption');
  const baseline = document.getElementById('show-baseline');
  const buttons = Array.from(document.querySelectorAll('[data-metric]'));
  const fmt = new Intl.NumberFormat('en-US');
  const metrics = {
    speedup: {title:'Cycle speedup vs. baseline', kind:'ratio', caption:'Speedup = baseline cycles / configuration cycles. The geometric mean gives equal weight to each benchmark.'},
    cycles: {title:'Execution cycles', kind:'count', field:'num_cycles', caption:'Absolute cycle counts use the same reported measurement interval within each benchmark.'},
    cpi: {title:'Cycles per committed instruction', kind:'ratio', caption:'CPI = cycles / committed instructions, calculated from the integer counters.'},
    icache_access: {title:'Instruction-cache accesses', kind:'count', field:'num_icache_access', caption:'Accepted instruction-cache requests in the reported interval. These can include requests for instructions that are later squashed; access count is not committed instruction count.'},
    dcache_access: {title:'Data-cache accesses', kind:'count', field:'num_dcache_access', caption:'Accepted data-cache requests in the reported interval. Counts are shown as reported; small differences between configurations are retained.'},
    icache_miss_rate: {title:'Instruction-cache miss rate (%)', kind:'percent', cache:'icache', caption:'I-cache miss rate = instruction-cache misses / instruction-cache accesses × 100%. Computed from integer counts; hover or focus for the numerator and denominator.'},
    dcache_miss_rate: {title:'Data-cache miss rate (%)', kind:'percent', cache:'dcache', caption:'D-cache miss rate = data-cache misses / data-cache accesses × 100%. Identical miss counts can produce slightly different rates when access counts differ.'}
  };
  let metric = 'speedup';
  const row = (b, c) => data.find(d => d.benchmark === b && d.configuration === c);
  function value(b, c) {
    const r = row(b, c), meta = metrics[metric];
    if (metric === 'speedup') return row(b, 'baseline').num_cycles / r.num_cycles;
    if (metric === 'cpi') return r.num_cycles / r.num_inst;
    if (meta.kind === 'percent') {
      const accesses = r[`num_${meta.cache}_access`];
      return accesses > 0 ? 100 * r[`num_${meta.cache}_miss`] / accesses : null;
    }
    return r[meta.field];
  }
  function axisStep(max, integer) {
    const rough = Math.max(max, 0.001) / 5;
    const scale = 10 ** Math.floor(Math.log10(rough));
    const fraction = rough / scale;
    const nice = [1, 2, 2.5, 5, 10].find(n => n >= fraction) * scale;
    return integer ? Math.max(1, Math.ceil(nice)) : nice;
  }
  function render() {
    const meta = metrics[metric];
    const active = baseline.checked ? [0, 1, 2] : [1, 2];
    const groups = metric === 'speedup' ? [...benches, 'Geomean'] : [...benches];
    const vals = groups.map(b => configs.map(c => b === 'Geomean'
      ? Math.exp(benches.reduce((s,n) => s + Math.log(value(n,c)), 0) / benches.length)
      : value(b,c)));
    const max = Math.max(0, ...vals.flatMap(v => active.map(c => v[c])).filter(Number.isFinite));
    const step = metric === 'speedup' ? 1 : axisStep(max * 1.12, meta.kind === 'count');
    const ticks = Math.max(1, Math.ceil(max * 1.12 / step));
    const ymax = ticks * step;
    const left = 72, right = 878, top = 48, bottom = 365, width = (right-left)/groups.length;
    const format = x => x === null ? 'N/A (no accesses)' : meta.kind === 'count' ? fmt.format(x) : x.toFixed(2) + (meta.kind === 'percent' ? '%' : metric === 'speedup' ? '×' : '');
    const axisFormat = x => meta.kind === 'count'
      ? (x >= 1000 ? `${Number((x/1000).toFixed(2))}k` : String(x))
      : `${Number(x.toFixed(3))}${meta.kind === 'percent' ? '%' : metric === 'speedup' ? '×' : ''}`;
    let svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 430" role="img" aria-labelledby="chart-title chart-desc"><title id="chart-title">${meta.title}</title><desc id="chart-desc">Grouped benchmark comparison. Focus or tap a bar for exact measurements. All source counters are available in the downloadable CSV.</desc><g font-family="Segoe UI,Arial,sans-serif" font-size="14" fill="#263e52"><text x="${left}" y="24">${meta.title}</text>`;
    for (let i=0;i<=ticks;i++) {
      const t=i*step, y=bottom-t/ymax*(bottom-top);
      svg += `<line x1="${left}" x2="${right}" y1="${y}" y2="${y}" stroke="#dce4eb"/><text x="${left-12}" y="${y+5}" text-anchor="end">${axisFormat(t)}</text>`;
    }
    if (metric==='speedup') {
      const y=bottom-(bottom-top)/ymax;
      svg+=`<line x1="${left}" x2="${right}" y1="${y}" y2="${y}" stroke="#8698a9" stroke-dasharray="4 4"/>`;
    }
    groups.forEach((b,bi) => {
      const center=left+(bi+.5)*width, bw=30, gap=7;
      active.forEach((ci, ai) => {
        const v=vals[bi][ci], h=(v ?? 0)/ymax*(bottom-top), x=center-(active.length*bw+(active.length-1)*gap)/2+ai*(bw+gap), y=bottom-h;
        const r=b==='Geomean'?null:row(b,configs[ci]);
        let context = '; equal-weight geometric mean over five benchmarks';
        if (r) {
          if (metric.startsWith('icache') || metric.startsWith('dcache')) {
            const cache=metric.startsWith('icache')?'icache':'dcache';
            const accesses=r[`num_${cache}_access`], misses=r[`num_${cache}_miss`];
            context=`; ${fmt.format(accesses)} accesses; ${fmt.format(misses)} misses; miss rate ${accesses ? (100*misses/accesses).toFixed(3)+'%' : 'N/A'}`;
          } else context=`; ${fmt.format(r.num_cycles)} cycles; ${fmt.format(r.num_inst)} instructions; CPI ${(r.num_cycles/r.num_inst).toFixed(3)}`;
        }
        const text=`${b} · ${labels[ci]}: ${format(v)}${context}`;
        // Transparent targets keep zero/undefined measurements focusable without inventing a bar.
        svg+=`<rect class="bar" tabindex="0" data-value="${v ?? ''}" data-detail="${text}" aria-label="${text}" x="${x}" y="${v ? y : bottom-3}" width="${bw}" height="${v ? h : 3}" fill="${v ? colors[ci] : 'transparent'}" rx="1"><title>${text}</title></rect>`;
        if(meta.kind!=='count') svg+=`<text pointer-events="none" x="${x+bw/2}" y="${y-9}" text-anchor="middle" font-size="12">${v === null ? 'N/A' : v.toFixed(2)}</text>`;
      });
      svg+=`<text x="${center}" y="395" text-anchor="middle" font-weight="${b==='Geomean'?700:400}">${b}</text>`;
    });
    host.innerHTML=svg+'</g></svg>';
    host.querySelectorAll('.bar').forEach(bar => {
      const show=()=>{detail.textContent=bar.dataset.detail;};
      bar.addEventListener('pointerenter',show);bar.addEventListener('focus',show);bar.addEventListener('click',show);
    });
    caption.textContent = meta.caption;
    detail.textContent = 'Hover, focus, or tap a bar for exact measurements. On a small screen, swipe the chart horizontally.';
    buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.metric===metric)));
  }
  buttons.forEach(b=>b.addEventListener('click',()=>{metric=b.dataset.metric;render();}));
  baseline.addEventListener('change',render);
  render();
})();
