"""Check the published review independently of the desktop source databases."""
import csv
import gzip
import json
from collections import Counter
from pathlib import Path
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=280)
def block(name):
    with gzip.open(ROOT / 'catalog' / (name + '.bin')) as f:
        return json.load(f)


def verify():
    with (ROOT / 'data/location-review.csv').open(encoding='utf-8-sig', newline='') as f:
        review = list(csv.DictReader(f))
    assert len(review) == len(set(r['key'] for r in review)) == 6925
    config = block('layers')
    scopes = config['groups']
    members = block('members')
    decisions = block('decisions')
    redirects = config['redirects']
    assert Counter(r['action'] for r in review) == config['actions']
    assert len(redirects) == config['actions']['redirect']
    assert set(redirects).isdisjoint(redirects.values())
    assert set(config['merged']) == set(block('merged'))
    assert set(decisions) == {k for k, v in members.items() if v >= 8}
    with (ROOT/'data/confidence-review.csv').open(encoding='utf-8-sig',newline='') as f:
        followup=list(csv.DictReader(f))
    assert len(followup)==1735 and len({r['key'] for r in followup})==1735
    assert all(r['substantial']=='True' for r in followup[:343])
    assert all(r['substantial']=='False' for r in followup[343:])
    assert {r['key'] for r in followup}=={r['key'] for r in review if r['confidence']}
    assert Counter(r['confidence'] for r in followup)==Counter(config['ratings'].values())
    for row in followup:
        assert row['prior_source'] and row['prior_evidence']
        assert row['confidence']==config['ratings'][row['destination']]
        assert (row['confidence']=='unresolved')==(row['scope']=='quarantine')
        if row['action']=='redirect':assert row['confidence']=='verified'
    assert config['serial'].count('x') == len(redirects) + 4
    assert len(config['serial']) == 525430
    totals=Counter()
    for i,label in enumerate(config['buckets']):
        count=config['serial'].count(format(i,'x'))+(3 if i==0 else 0)
        assert count==config['sizes'].get(label,0)
        totals[label.split('-')[0]]+=count
    assert totals==config['scopes']
    for row in review:
        key, action, target = (row[k] for k in ('key', 'action', 'destination'))
        assert row['evidence'] and row['source'].startswith('https://'), key
        assert target == redirects.get(key, key)
        assert row['pelagos_url'].endswith('/#read/' + target)
        if action != 'redirect':
            assert key in decisions, key
            assert decisions[key]['action'] == action, key
        if target[0] in 'gn' and target[1:].lstrip('-').isdigit():
            assert target in block('lookup/' + str(int(target[1:]) % 256)), target
        scope = scopes[members.get(target, 0) & 7]
        assert row['scope'] == scope, key
        assert (action == 'quarantine') == (scope == 'quarantine'), key
        if target in config['fix']:
            lat, lon, name = config['fix'][target][:3]
            assert (float(row['active_lat']), float(row['active_lon'])) == (lat, lon)
            assert row['active_name'].lstrip("'") == (name or '').lstrip("'")
    all_ids = set()
    for i in range(64):
        for cat, lists in enumerate(block('decks/' + str(i))):
            assert any(lists) or str(cat) in config['rare']
            for ids in lists:
                for key in ids:
                    assert key not in redirects and key not in all_ids
                    bucket=(members.get(key,0)&7)+{'verified':6,'probable':11}.get(config['ratings'].get(key),0)
                    assert bucket==cat
                    all_ids.add(key)
    assert len(all_ids) == sum(x['all'] for x in config['stats'].values())
    print(len(review), 'decisions,', len(all_ids), 'named entries,', len(config['serial']), 'spatial slots verified')


if __name__ == '__main__':
    verify()
