"""Combine the second-pass review with the first, preserving every source key."""
from pathlib import Path
import csv, json, math
from collections import Counter
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
R = ROOT/'raw/qa'
SETTINGS = ('ocean','freshwater','ice','historical','other')
LEVELS = ('verified','probable','unresolved')
BUCKETS = list(SETTINGS)+['quarantine']+[x+'-'+level for level in LEVELS[:2] for x in SETTINGS]


def review(decisions,pins,settings):
    outstanding = {k for k,v in decisions.items() if v['action']=='quarantine'}
    assignment = {}
    for part, total in [('class',580),('identity',402),('coasts',753)]:
        rows=json.loads((R/f'confidence_{part}.json').read_text('utf8'))
        assert len(rows)==total and not set(rows)&assignment.keys(),part
        assignment.update(rows)
    assert set(assignment)==outstanding and len(outstanding)==1735
    # A regional identity alone cannot vindicate a distant location.
    assignment['n-35942']=dict(confidence='unresolved',category='quarantine',
        reason='The name refers to Polynesia as a whole. This pin lies off eastern Australia, far outside the conventional Polynesian Triangle. A replacement island location would be misleading.',
        source='https://home.nps.gov/kaho/learn/upload/Spirit-report-reduced-size-pdf.pdf#page=75',
        source2='https://www.geonames.org/7729901/')
    assignment['g341125']=dict(confidence='unresolved',category='quarantine',
        reason='The survey traces part of Atafu Atoll. Several islet names fall inside the outline, while the village lies to the west. The evidence cannot identify this outline as a single island.',
        source='https://www.tokelau.org.nz/site/tokelau/Telecommunications%20Assessment%20Report.pdf#page=15',
        source2='https://www.geonames.org/4031115/')
    assignment['n5880029']['kind']='archipelago'
    for key,item in assignment.items():
        old=decisions[key]
        level,cat=item['confidence'],item['category']
        assert level in LEVELS and cat in SETTINGS+('quarantine',),key
        assert (level=='unresolved')==(cat=='quarantine'),key
        assert len(item['reason'].strip())>15,key
        for url in (item['source'],item.get('source2') or item['source']):
            assert urlparse(url).scheme in ('https','http') and urlparse(url).hostname,key
        d={field:item[field] for field in ('confidence','category','reason','source','source2','name','lat','lon','target','kind') if field in item and item[field] not in (None,'')}
        if cat=='other':d['kind']='feature'
        if 'target' in d:
            assert level=='verified' and d['target'] in pins and key!=d['target'],key
            action='redirect'
        elif level=='unresolved':
            assert not any(k in d for k in ('lat','lon','name','kind')),key
            action='quarantine'
        else:
            assert ('lat' in d)==('lon' in d),key
            if 'lat' in d:
                assert math.isfinite(d['lat']) and math.isfinite(d['lon']),key
            action='correct' if cat!=settings[key] or any(k in d for k in ('name','lat','kind')) else 'retain'
        decisions[key]=dict(d,action=action,priorReason=old['reason'],priorSource=old['source'])
    print('Confidence',Counter(x['confidence'] for x in assignment.values()),flush=True)


def ledger(rows,fields):
    selected=[r for r in rows if r['confidence']]
    assert len(selected)==1735
    selected.sort(key=lambda r:(not r['substantial'],r['confidence'],r['original_name']))
    assert sum(r['substantial'] for r in selected)==343
    print('Substantial',Counter(r['confidence'] for r in selected if r['substantial']),flush=True)
    for name,records in [('location-review',rows),('confidence-review',selected)]:
        with (ROOT/'data'/f'{name}.csv').open('w',newline='',encoding='utf-8-sig') as f:
            writer=csv.writer(f)
            writer.writerow(fields)
            for row in records:
                writer.writerow(["'"+x if isinstance(x,str) and x.lstrip().startswith(('=','@','+','-')) else x for x in row.values()])
