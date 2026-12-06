"""Check local output links, fragment targets, section order and chart inputs."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
import csv
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
site = root / '_site'

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.refs = [], []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        for key in ['href', 'src']:
            if key in attrs:
                self.refs.append(attrs[key])

page = Page()
page.feed((site / 'index.html').read_text(encoding='utf-8'))
errors = []
for ref in page.refs:
    url = urlsplit(ref)
    if url.scheme or url.netloc:
        continue
    path = unquote(url.path)
    target = site / path.lstrip('/') if path else site / 'index.html'
    if not target.exists():
        errors.append(f'Missing local target: {ref}')
    if url.fragment and path in ['', 'index.html', './index.html'] and unquote(url.fragment) not in page.ids:
        errors.append(f'Missing fragment: {ref}')
sections = ['overview','architecture','asic-synthesis','physical-design','ppa-analysis','references-data','ai-usage']
indices = [page.ids.index(s) for s in sections]
assert indices == sorted(indices), 'Section order changed'
assert len(page.ids) == len(set(page.ids)), 'Duplicate IDs'
with (site/'data/benchmarks.csv').open(encoding='utf-8') as f:
    assert len(list(csv.DictReader(f))) == 15
ET.parse(site/'assets/benchmark-speedup.svg')
assert not errors, '\n'.join(errors)
print(f'PASS: {len(page.refs)} links/assets; section order; 15 measurements; valid SVG.')
