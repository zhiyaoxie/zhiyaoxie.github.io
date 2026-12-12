#!/usr/bin/env python3
"""Validate curated references against the single publication source (no dependencies)."""
import json,re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
directions=json.loads((root/'_data/research_directions.json').read_text())
source=(root/'_includes/publications-records.md').read_text()
records=[r.split('\n\n')[0].strip() for r in re.split(r'(?m)^\* \[',source)[1:]]
seen=set()
assert len(directions)==6,'Expected six research directions'
for direction in directions:
 for paper in direction['papers']:
  matches=[r for r in records if paper['match'] in r]
  assert len(matches)==1, 'Missing/ambiguous paper: '+paper['title']
  assert paper['match'] not in seen,'Repeated homepage paper: '+paper['title']
  seen.add(paper['match'])
 print(direction['name']+': '+str(len(direction['papers'])))
print('Validated '+str(len(seen))+' unique selected publication references.')
