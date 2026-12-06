"""Build collapsible, annotated views while preserving original trace downloads."""
import argparse
import html
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/traces'
FILES = ['trace_baseline.txt', 'trace_cache_optimize.txt', 'ProcBTB_trace.txt']

def trace(name, highlights, label, strip_notes=False):
    lines = (DATA/name).read_text(encoding='utf-8-sig').splitlines()
    rendered = []
    for line in lines:
        if strip_notes:
            line = re.sub(r'\s+#\s+[A-Za-z].*$', '', line).rstrip()
        match = re.match(r'\s*(\d+)(?:r|:)', line)
        cycle = int(match[1]) if match else None
        cls = next((kind for kind, cycles in highlights.items() if cycle in cycles), '')
        rendered.append(f'<span class="trace-line {cls}">{html.escape(line)}</span>')
    return f'<pre class="trace-code" tabindex="0" aria-label="{label}"><code>'+''.join(rendered)+'</code></pre>'

def main(source_dir):
    DATA.mkdir(parents=True,exist_ok=True)
    if source_dir:
        for name in FILES:
            shutil.copy2(source_dir/name,DATA/name)
    base = trace(FILES[0], {'trace-memory':range(3380,3387),'trace-flow':range(3396,3409),'trace-recovery':range(3419,3426)}, 'Baseline vvadd trace', True)
    opt = trace(FILES[1], {'trace-memory':range(1516,1523),'trace-flow':range(1528,1532),'trace-recovery':range(1535,1537)}, 'Optimized cache vvadd trace', True)
    btb = trace(FILES[2], {'trace-memory':[11,15,18,23,27,33,37,43,47], 'trace-flow':[28,29,30,38,39,40,48,49], 'trace-recovery':[50,51]}, 'BTB branch and jump test trace')
    output = '''```{=html}
<details class="trace-evidence" id="cache-trace-evidence">
<summary>vvadd: baseline vs. single-cycle read-hit cache<small>Selected iteration with D-cache misses · 48 vs. 23 cycles between loop-entry load decodes</small></summary>
<p>Both excerpts show a load miss with dirty-line write-back, followed by a second load miss. Compare matching instructions and cache states; the two runs use different absolute cycle numbers.</p>
<table><thead><tr><th>Observation</th><th>Baseline</th><th>Optimized cache</th></tr></thead><tbody>
<tr><td>First loop-entry load in D</td><td>3378</td><td>1514</td></tr>
<tr><td>First D-cache miss</td><td>3380: TC m</td><td>1516: TCR m</td></tr>
<tr><td>Dirty-line write-back: EP / ER / EW</td><td>3381–3383</td><td>1517–1519</td></tr>
<tr><td>Refill: RR / RW / RU</td><td>3384–3386</td><td>1520–1522</td></tr>
<tr><td>Unblocked instruction-fetch examples</td><td>PCs 0x310 → 0x314 → 0x318 → 0x31c<br>Cycles 3396, 3400, 3404, 3408<br><strong>4-cycle spacing</strong></td><td>PCs 0x314 → 0x318 → 0x31c → 0x320<br>Cycles 1528, 1529, 1530, 1531<br><strong>1-cycle spacing</strong></td></tr>
<tr><td>Next loop-entry load in D</td><td>3426</td><td>1537</td></tr>
<tr><td>Decode-to-decode interval</td><td><strong>3426 − 3378 = 48 cycles</strong></td><td><strong>1537 − 1514 = 23 cycles</strong></td></tr>
</tbody></table>
<p class="trace-note">The 48/23 comparison describes this selected iteration, including misses and branch recovery; it is not the full-benchmark speedup. In the optimized trace, fetched PCs 0x314, 0x318, 0x31c, and 0x320 advance on cycles 1528–1531.</p>
<div class="trace-key"><span class="trace-memory">Write-back / refill</span><span class="trace-flow">Instruction progress</span><span class="trace-recovery">Branch recovery</span></div>
<details><summary>Open baseline trace · cycles 3374–3426</summary>BASE_TRACE
<a href="data/traces/trace_baseline.txt" download>Download original baseline trace</a></details>
<details><summary>Open optimized-cache trace · cycles 1514–1537</summary>OPT_TRACE
<a href="data/traces/trace_cache_optimize.txt" download>Download original optimized-cache trace</a></details>
<p class="trace-note"><strong>Legend:</strong> F/D/X/M/W = pipeline stages; # = stalled stage; / = squashed stage; TC = tag check; TCR = combined tag check/read; RD/WD = read/write data; EP/ER/EW = eviction prepare/request/wait; RR/RW/RU = refill request/wait/update; cache W = response wait; h/m = hit/miss. Cache W and pipeline W refer to different things.</p>
<p class="trace-note">Annotations follow the state columns. In the original baseline notes, cycles 3381–3383 are called refill, but EP/ER/EW are the dirty-line write-back phase. Inline prose notes are omitted from this viewer; the original downloads are unchanged.</p>
</details>

<details class="trace-evidence" id="btb-trace-evidence">
<summary>BTB: branch prediction, jump conflicts, and loop-exit recovery<small>gen_btb_branch_jump_test() · four-entry BTB · full supplied trace</small></summary>
<p>The test mixes a four-iteration loop, a JAL call, a JALR return, and a conditional branch. <a href="https://github.com/hw578-221b/ece4750-labs/blob/main/sim/lab2_proc/test/btb.py" target="_blank" rel="noopener">Test source</a>.</p>
<table><thead><tr><th>Cycles</th><th>Visible behavior</th><th>Interpretation</th></tr></thead><tbody>
<tr><td>11 / 15 / 18</td><td>pc_sel = 2 / 3 / 1; wren = 1</td><td>Initial JAL, JALR, and taken-branch resolution populate the BTB.</td></tr>
<tr><td>28–30; 38–40</td><td>Fetch 0x21c with pred_taken = 1; next fetch 0x20c; pc_sel stays 0</td><td>The branch target is fetched through prediction, without the initial branch's squash/recovery sequence.</td></tr>
<tr><td>23 / 27; 33 / 37; 43 / 47</td><td>JAL and JALR continue to select recovery targets and write BTB entries</td><td>Consistent with a direct-mapped conflict: PCs 0x218 and 0x228 share index 2 in the four-entry BTB (PC[3:2]).</td></tr>
<tr><td>48–51</td><td>Branch predicts taken; cycle 50 selects pc_sel = 4 and squashes; cycle 51 fetches 0x220</td><td>On loop exit, the not-taken branch recovers to its fall-through PC.</td></tr>
</tbody></table>
<p class="trace-note"><strong>Read signals by stage:</strong> pred_taken is the current F-stage lookup; redir_D/redir_X describe D/X-stage resolution. A high redir_X alone does not mean a misprediction—cycles 30 and 40 still use pc_sel = 0 without squashing. pc_sel: 0 = normal/predicted fetch; 1 = branch target; 2 = JAL target; 3 = JALR target; 4 = branch fall-through recovery. wren = BTB write enable.</p>
<div class="trace-key"><span class="trace-memory">Target selection / BTB update</span><span class="trace-flow">Predicted branch path</span><span class="trace-recovery">Loop-exit recovery</span></div>
BTB_TRACE
<p><a href="data/traces/ProcBTB_trace.txt" download>Download original BTB trace</a> · <a href="https://github.com/hw578-221b/ece4750-labs/blob/main/sim/lab2_proc/ProcAltBTBCtrl.v" target="_blank" rel="noopener">Control signal definitions</a> · <a href="https://github.com/hw578-221b/ece4750-labs/blob/main/sim/lab2_proc/btb_proc.v" target="_blank" rel="noopener">BTB indexing</a></p>
<p class="trace-note">The test source expects x2 = 8 and x3 = 5. This excerpt shows the output instructions, but does not include output values or a test pass report.</p>
</details>
```
'''.replace('BASE_TRACE',base).replace('OPT_TRACE',opt).replace('BTB_TRACE',btb)
    (ROOT/'_includes/trace-evidence.qmd').write_text(output,encoding='utf-8')
    print('Prepared 3 unchanged trace downloads and annotated collapsible views.')

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-dir',type=Path)
    main(parser.parse_args().source_dir)
