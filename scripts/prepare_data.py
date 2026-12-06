"""Extract supplied measurements and prepare reproducible, offline website assets."""
import argparse
import csv
import html
import json
import math
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCHES = ['vvadd', 'cmult', 'bsearch', 'mfilt', 'sort']
CONFIGS = ['baseline', 'cache', 'btb']
LABELS = ['Baseline', 'Cache optimization', 'Cache + BTB']
COLORS = ['#8494a4', '#1266bd', '#bf541b']
FIELDS = ['benchmark', 'configuration', 'num_cycles', 'num_inst', 'num_icache_access', 'num_icache_miss', 'num_dcache_access', 'num_dcache_miss']

def write(path, value):
    p = ROOT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(value, encoding='utf-8')

def table(headers, rows):
    return '\n'.join(['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---'] * len(headers)) + '|'] + ['| ' + ' | '.join(map(str, row)) + ' |' for row in rows]) + '\n'

def csv_write(path, fields, rows):
    with (ROOT / path).open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

def extract_docx(path):
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with zipfile.ZipFile(path) as z:
        doc = ET.fromstring(z.read('word/document.xml'))
    lines = [''.join(t.text or '' for t in p.findall('.//w:t', ns)).strip() for p in doc.findall('.//w:p', ns)]
    rows, current, bench = [], None, None
    aliases = {'Alt proc + Alt cache': 'baseline', 'Alt proc + AltOp1 cache': 'cache', 'AltBTB proc + AltOp1 cache': 'btb'}
    for line in lines:
        if line.startswith('ubmark-'):
            bench = re.search(r'ubmark-(\w+)-eval', line).group(1)
        elif line in aliases:
            current = {'benchmark': bench, 'configuration': aliases[line]}
            rows.append(current)
        elif current is not None:
            match = re.fullmatch(r'(num_\w+)\s*=\s*(\d+)', line)
            if match and match[1] in FIELDS:
                current[match[1]] = int(match[2])
    return rows

def svg_chart(rows):
    grouped = {b: [next(r for r in rows if r['benchmark'] == b and r['configuration'] == c) for c in CONFIGS] for b in BENCHES}
    values = [[g[0]['num_cycles'] / r['num_cycles'] for r in g] for g in grouped.values()]
    values.append([math.exp(sum(math.log(v[i]) for v in values) / 5) for i in range(3)])
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 440" role="img" aria-labelledby="title desc">', '<title id="title">Benchmark cycle speedup</title><desc id="desc">Cache optimization achieves 2.71 times geometric mean speedup; cache plus BTB achieves 2.90 times.</desc>', '<rect width="900" height="440" fill="white"/>', '<g font-family="Segoe UI,Arial,sans-serif" fill="#263e52" font-size="14">', '<text x="64" y="24">Cycle speedup vs. baseline</text>']
    for tick in range(5):
        y = 360 - tick * 75
        svg.append(f'<line x1="64" x2="875" y1="{y}" y2="{y}" stroke="#dce4eb"/><text x="49" y="{y+5}" text-anchor="end">{tick}×</text>')
    for bi, vals in enumerate(values):
        center = 129 + bi * 135
        for ci, val in enumerate(vals):
            x, height = center - 42 + ci * 28, val * 75
            svg.append(f'<rect x="{x}" y="{360-height:.2f}" width="23" height="{height:.2f}" fill="{COLORS[ci]}"/><text x="{x+11.5}" y="{352-height:.2f}" text-anchor="middle" font-size="12">{val:.2f}</text>')
        name = BENCHES[bi] if bi < 5 else 'Geomean'
        svg.append(f'<text x="{center}" y="390" text-anchor="middle">{name}</text>')
    for i, label in enumerate(LABELS):
        x = 110 + i * 240
        svg.append(f'<rect x="{x}" y="417" width="11" height="11" fill="{COLORS[i]}"/><text x="{x+18}" y="427">{label}</text>')
    return ''.join(svg) + '</g></svg>'

def prepare_benchmarks(docx):
    if docx:
        rows = extract_docx(docx)
        shutil.copy2(docx, ROOT / 'data/ubmark-data.docx')
    else:
        with (ROOT / 'data/benchmarks.csv').open(encoding='utf-8', newline='') as f:
            rows = list(csv.DictReader(f))
        for r in rows:
            for k in FIELDS[2:]:
                r[k] = int(r[k])
    assert len(rows) == 15, f'Expected 15 records, got {len(rows)}'
    assert {(r['benchmark'], r['configuration']) for r in rows} == {(b, c) for b in BENCHES for c in CONFIGS}
    for row in rows:
        assert set(row) == set(FIELDS), row
        assert row['num_cycles'] > 0 and row['num_inst'] > 0
        for cache in ['icache', 'dcache']:
            assert 0 <= row[f'num_{cache}_miss'] <= row[f'num_{cache}_access']
    for b in BENCHES:
        assert len({r['num_inst'] for r in rows if r['benchmark'] == b}) == 1
    csv_write('data/benchmarks.csv', FIELDS, rows)
    speeds, summary, raw = [], [], []
    for b in BENCHES:
        g = [next(r for r in rows if r['benchmark'] == b and r['configuration'] == c) for c in CONFIGS]
        a, c, t = [r['num_cycles'] for r in g]
        vals = [a/c, a/t, c/t]
        speeds.append(dict(zip(['benchmark', 'cache_vs_baseline', 'combined_vs_baseline', 'btb_vs_cache'], [b]+vals)))
        summary.append([b]+[f'{v:.2f}×' for v in vals])
        raw.append([b, f"{g[0]['num_inst']:,}"]+[f"{r['num_cycles']:,} / {r['num_cycles']/r['num_inst']:.3f}" for r in g])
    means = [math.exp(sum(math.log(r[k]) for r in speeds)/5) for k in ['cache_vs_baseline','combined_vs_baseline','btb_vs_cache']]
    summary.append(['**Geometric mean**']+[f'**{v:.2f}×**' for v in means])
    csv_write('data/speedups.csv', list(speeds[0]), speeds)
    write('_includes/benchmark-table.qmd', table(['Benchmark','Cache vs. baseline','Cache + BTB vs. baseline','BTB vs. optimized cache'],summary))
    write('_includes/cycles-table.qmd', table(['Benchmark','Committed instructions','Baseline: cycles / CPI','Cache: cycles / CPI','Cache + BTB: cycles / CPI'],raw))
    write('assets/benchmark-data.js', 'window.BENCHMARK_DATA = ' + json.dumps(rows, separators=(',', ':')) + ';\n')
    write('assets/benchmark-speedup.svg', svg_chart(rows))
    print('Validated 15 benchmark records. Geomeans:', ', '.join(f'{x:.6f}' for x in means))

def prepare_asic(asic):
    reports = ROOT / 'reports'
    def copy(source, target):
        shutil.copy2(asic / source, reports / target)
    syn = 'synthesis data/reports_dc_3.5ns_ultra'
    for suffix, prefix in [('', 'dc-ungated'), ('_clkgate', 'dc-gated')]:
        for kind in ['area', 'power', 'timing']:
            copy(f'{syn}{suffix}/{kind}.rpt', f'{prefix}-{kind}.rpt')
    copy(syn + '_clkgate/clock_gating.rpt', 'dc-clock-gating.rpt')
    area = [float(re.search(r'Total cell area:\s+([\d.]+)', (reports / f'dc-{v}-area.rpt').read_text())[1]) for v in ['ungated', 'gated']]
    power = [float(re.search(r'^lab4_sys_SingleCoreSys[ \t]+[\d.e+-]+[ \t]+[\d.e+-]+[ \t]+[\d.e+-]+[ \t]+([\d.e+-]+)', (reports / f'dc-{v}-power.rpt').read_text(), re.M)[1])/1000 for v in ['ungated', 'gated']]
    gating = re.search(r'Number of Gated registers\s*\|\s*(\d+)\s*\(([\d.]+)%\)', (reports / 'dc-clock-gating.rpt').read_text())
    synrows = [['Mapped cell area (µm²)',f'{area[0]:,.2f}',f'{area[1]:,.2f}',f'{(1-area[1]/area[0])*100:.2f}% lower'],['Estimated total power (mW)',f'{power[0]:.2f}',f'{power[1]:.2f}',f'≈{(1-power[1]/power[0])*100:.1f}% lower'],['Clock-gated registers','—',f'{int(gating[1]):,} / 7,351',f'{gating[2]}% coverage']]
    write('_includes/synthesis-table.qmd',table(['Metric','Without clock gating','With clock gating','Result'],synrows))
    fc = 'reports_fc_70%_core_utilization'
    shutil.copy2(asic / fc / 'area_occupation.png',ROOT / 'assets/area_occupation.png')
    copy(fc + '/Changes from baseline.txt','physical-changes.txt')
    copy(fc + '/final_routes.rpt','fc-route-check.rpt')
    copy(fc + '/report_final/qor.rpt','fc-final-qor.rpt')
    timing = []
    for corner in ['SS','TT','FF']:
        vals = []
        for check in ['setup','hold']:
            target = f'fc-{corner}-{check}.rpt'
            copy(fc + f'/report_final/FUNC_{corner}_{check}.rpt', target)
            slacks = [float(v) for v in re.findall(r'slack \(\w+\)\s+([-\d.]+)',(reports / target).read_text())]
            assert slacks, target
            vals.append(min(slacks))
        timing.append([corner]+[f'+{v:.5f}' if v>=0 else f'{v:.5f}' for v in vals]+['Met' if min(vals)>=0 else 'Violation'])
    write('_includes/timing-table.qmd',table(['Corner','Worst reported setup slack (ns)','Worst reported hold slack (ns)','Reported timing'],timing))
    links = []
    for name in sorted(reports.glob('*.rpt')):
        links.append(f'- [{name.stem}](reports/{name.name})')
    write('_includes/report-links.qmd','\n'.join(links)+'\n')
    print('Copied report evidence and cover. Area reduction:',1-area[1]/area[0])

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--benchmark-docx', type=Path)
    parser.add_argument('--asic-root', type=Path)
    args = parser.parse_args()
    for name in ['assets','data','reports','_includes']:
        (ROOT/name).mkdir(parents=True,exist_ok=True)
    prepare_benchmarks(args.benchmark_docx)
    if args.asic_root:
        prepare_asic(args.asic_root)
