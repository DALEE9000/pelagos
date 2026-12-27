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
    assert config['serial'].count('9') == len(redirects) + 4
    assert len(config['serial']) == 525430
    assert Counter({s:config['serial'].count(str(i)) + (3 if s == 'ocean' else 0)
                    for i, s in enumerate(scopes)}) == config['scopes']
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
            assert any(lists)
            for ids in lists:
                for key in ids:
                    assert key not in redirects and key not in all_ids
                    assert (members.get(key, 0) & 7) == cat
                    all_ids.add(key)
    assert len(all_ids) == sum(x['all'] for x in config['stats'].values())
    print(len(review), 'decisions,', len(all_ids), 'named entries,', len(config['serial']), 'spatial slots verified')


if __name__ == '__main__':
    verify()
