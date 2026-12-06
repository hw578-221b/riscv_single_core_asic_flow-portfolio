"""Rebuild PPA figures from copied final reports and architecture cycle counts."""
from pathlib import Path
import csv
import html
import json
import math
import re

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports/ppa'
INCLUDES = ROOT / '_includes'
DATA = ROOT / 'data'

def read(design, name):
    return (REPORTS / design / name).read_text(encoding='utf-8', errors='replace')

def first_path(text):
    return re.search(r'  Startpoint:.*?slack \((?:MET|VIOLATED)\)[^\n]+', text, re.S).group()

def geomean(values):
    return math.exp(sum(math.log(x) for x in values) / len(values))

designs = {}
for design in ['baseline', 'optimized']:
    setup = read(design, 'FUNC_SS_setup.rpt')
    path = first_path(setup)
    edges = re.findall(r'clock CLK \(rise edge\)\s+([\d.]+)', path)
    period = float(edges[1]) - float(edges[0])
    power = re.findall(r'^Total\s+([\d.e+]+) nW\s+([\d.e+]+) nW\s+([\d.e+]+) nW\s+([\d.e+]+) nW', read(design, 'FUNC_SS_power.rpt'), re.M)[-1]
    cell_area = float(re.search(r'Total cell area:\s+([\d.]+)', read(design, 'pnr_final_area.rpt')).group(1))
    die_area = float(re.search(r'Chip Area is\s*:\s*([\d.]+)', read(design, 'floorplan_info.rpt')).group(1))
    designs[design] = dict(period_ns=period, frequency_mhz=1000/period, power_mw=float(power[3])/1e6, cell_area_um2=cell_area, die_area_um2=die_area)
    for corner in ['SS', 'TT', 'FF']:
        for kind in ['setup', 'hold']:
            report = read(design, f'FUNC_{corner}_{kind}.rpt')
            slacks = re.findall(r'slack \((MET|VIOLATED)\)\s+(-?[\d.]+)', report)
            assert slacks and all(s == 'MET' and float(v) >= 0 for s, v in slacks), f'{design} {corner} {kind} fails'
    (INCLUDES / f'ppa-{design}-path.qmd').write_text('```text\n' + path + '\n```\n', encoding='utf-8')

rows = list(csv.DictReader((DATA/'benchmarks.csv').open(encoding='utf-8')))
cycles = {(r['benchmark'], r['configuration']): int(r['num_cycles']) for r in rows}
results = []
for benchmark in ['vvadd', 'cmult', 'bsearch', 'mfilt', 'sort']:
    b = cycles[benchmark, 'baseline']
    o = cycles[benchmark, 'btb']
    bt = b * designs['baseline']['period_ns'] / 1000
    ot = o * designs['optimized']['period_ns'] / 1000
    results.append(dict(benchmark=benchmark, baseline_cycles=b, optimized_cycles=o, baseline_period_ns=designs['baseline']['period_ns'], optimized_period_ns=designs['optimized']['period_ns'], baseline_time_us=bt, optimized_time_us=ot, speedup=bt/ot))
for design in designs:
    designs[design]['geomean_time_us'] = geomean([r[f'{design}_time_us'] for r in results])
b, o = designs['baseline'], designs['optimized']
speedup = b['geomean_time_us']/o['geomean_time_us']
assert math.isclose(speedup, geomean([r['speedup'] for r in results]), rel_tol=1e-12)
with (DATA/'ppa-execution-times.csv').open('w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=list(results[0]))
    writer.writeheader()
    writer.writerows(results)
(DATA/'ppa-summary.json').write_text(json.dumps(dict(designs=designs,geomean_speedup=speedup), indent=2), encoding='utf-8')

def bars(title, values, labels, unit, delta='', maximum=None):
    # Each chart has a zero baseline. Same scale for the two designs.
    cap = maximum or max(values)*1.1
    s = f'<section class="ppa-panel" aria-label="{html.escape(title)}"><h4>{html.escape(title)}</h4>\n'
    for design, value, label in zip(['baseline', 'optimized'], values, labels):
        name = 'Baseline' if design == 'baseline' else 'Cache + BTB'
        tip = f'{name}: {label} {unit}'
        s += f'<div class="ppa-bar-row" tabindex="0" title="{html.escape(tip)}" aria-label="{html.escape(tip)}"><div class="ppa-bar-label"><span>{name}</span><strong>{label} <small>{unit}</small></strong></div><div class="ppa-bar-track" aria-hidden="true"><span class="ppa-bar ppa-{design}" style="width:{value/cap*100:.6f}%"></span></div></div>\n'
    s += f'<div class="ppa-axis" aria-hidden="true"><span>0</span><span>{cap:,.1f} {unit}</span></div>\n'
    if delta:
        s += f'<p class="ppa-delta">{delta}</p>\n'
    return s + '</section>\n'

chart = '<div class="ppa-summary-bars">\n'
chart += bars('Estimated total power (SS)', [b['power_mw'],o['power_mw']], [f'{b["power_mw"]:.2f}',f'{o["power_mw"]:.2f}'], 'mW', f'{100*(1-o["power_mw"]/b["power_mw"]):.1f}% lower power')
chart += bars('Post-route cell area', [b['cell_area_um2'],o['cell_area_um2']], [f'{b["cell_area_um2"]:,.0f}',f'{o["cell_area_um2"]:,.0f}'], 'µm²', f'{100*(o["cell_area_um2"]/b["cell_area_um2"]-1):.1f}% more cell area')
chart += bars('Geomean execution time', [b['geomean_time_us'],o['geomean_time_us']], [f'{b["geomean_time_us"]:.2f}',f'{o["geomean_time_us"]:.2f}'], 'µs', f'{100*(1-o["geomean_time_us"]/b["geomean_time_us"]):.1f}% less time')
chart += '</div>\n'
(INCLUDES/'ppa-summary-chart.qmd').write_text('```{=html}\n'+chart+'```\n', encoding='utf-8')

details = '<div class="ppa-benchmark-bars">\n'
cap = math.ceil(max(r['baseline_time_us'] for r in results)/50)*50
for r in results:
    details += bars(r['benchmark'], [r['baseline_time_us'],r['optimized_time_us']], [f'{r["baseline_time_us"]:.3f}',f'{r["optimized_time_us"]:.3f}'], 'µs', f'{r["speedup"]:.2f}× faster', maximum=cap)
details += '</div>'
(INCLUDES/'ppa-benchmark-chart.qmd').write_text('```{=html}\n'+details+'\n```\n', encoding='utf-8')
table = '| Benchmark | Baseline cycles | Cache + BTB cycles | Baseline time (µs) | Cache + BTB time (µs) | Speedup |\n|---|---:|---:|---:|---:|---:|\n'
for r in results:
    table += f'| {r["benchmark"]} | {r["baseline_cycles"]:,} | {r["optimized_cycles"]:,} | {r["baseline_time_us"]:.3f} | {r["optimized_time_us"]:.3f} | {r["speedup"]:.2f}× |\n'
table += f'| **Geometric mean** | — | — | **{b["geomean_time_us"]:.3f}** | **{o["geomean_time_us"]:.3f}** | **{speedup:.2f}×** |\n'
(INCLUDES/'ppa-execution-table.qmd').write_text(table,encoding='utf-8')

sources = '| Final PnR metric | Baseline | Cache + BTB |\n|---|---:|---:|\n'
for label,key,fmt in [('Clock period (ns)','period_ns','.2f'),('Clock frequency (MHz)','frequency_mhz','.1f'),('Estimated SS total power (mW)','power_mw','.2f'),('Cell area (µm²)','cell_area_um2',',.2f'),('Die area (µm²)','die_area_um2',',.2f')]:
    sources += f'| {label} | {b[key]:{fmt}} | {o[key]:{fmt}} |\n'
sources += '\n| Source report | Baseline | Cache + BTB |\n|---|---|---|\n'
for label,file in [('SS power','FUNC_SS_power.rpt'),('Cell area','pnr_final_area.rpt'),('Floorplan','floorplan_info.rpt'),('Switching activity','FUNC_SS_activity.rpt')]:
    sources += f'| {label} | [Report](reports/ppa/baseline/{file}) | [Report](reports/ppa/optimized/{file}) |\n'
(INCLUDES/'ppa-source-table.qmd').write_text(sources,encoding='utf-8')
print(json.dumps(dict(designs=designs,geomean_speedup=speedup),indent=2))
print('Verified all reported setup/hold paths across SS, TT and FF and geometric-mean arithmetic.')
