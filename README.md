# RISC-V portfolio (Quarto)

Single-page case study. Section order: overview, architecture results, synthesis, physical design, RTL/verification, references/data, AI usage.

## Preview

```powershell
quarto preview --no-browser
```

## Build

```powershell
quarto render
```

Output is `_site/index.html`. The chart uses local JavaScript and SVG, with no CDN or live Python service. The SVG fallback and raw tables remain available without JavaScript. Metric buttons select speedup, cycles, or CPI; the checkbox hides/shows the baseline. Hover, keyboard focus, or touch a bar to inspect its values.

## Data

`data/benchmarks.csv` is the canonical extracted benchmark dataset. `scripts/prepare_data.py` imports the Word source on request, validates the 15 records, and regenerates derived tables, CSV, JavaScript data, and the static SVG. It also copies the selected ASIC evidence when `--asic-root` is supplied.

```powershell
python scripts/prepare_data.py --benchmark-docx "path/to/ubmark data.docx" --asic-root "path/to/single-core-asic-flow"
quarto render
```

After editing the CSV directly, run `python scripts/prepare_data.py` and then render. Quarto itself needs no Python dependencies. The preparation script uses only the Python standard library.

## Remaining evidence

- Supplied cache and BTB traces are in `data/traces/`, displayed in collapsed sections with cycle annotations. Regenerate the viewer with `python scripts/prepare_traces.py`; original downloads remain unchanged.
- Benchmark command, RTL revisions/configurations, memory latency, input sizes, stats interval and warm-up policy.
- Exact final physical netlist/RTL mapping. Current ASIC source selects ProcAlt + CacheAlt; do not attribute 286 MHz to ProcAltBTB + CacheAltOp1 without matching evidence.
- Matched die/core dimensions for 28% area reduction, floorplan/congestion comparison, ECO path example.
- Verification run summary and detailed engineering AI-use disclosure.

Estimated synthesis power is not workload-annotated silicon power. The 68.6% reduction is based on rounded report totals, 11.6 and 3.64 mW. Do not combine cycle speedups with the physical clock unless configurations match.
