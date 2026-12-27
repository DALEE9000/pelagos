"""Read-only checks of the archived evidence, its public filters and card claims."""
from collections import Counter
from pathlib import Path
import csv
import json
import sys
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server
from data import expedition, factbook

# These fixtures pin the snapshot and catch changes in eligibility or ranking.
TOP = {
    'fieldwork': (48276, 'n3180633'),
    'islanddata': (31718, 'n3180633'),
    'vicinity': (16558, 'n-6586999'),
    'photos2': (2096, 'n2080066'),
    'documents': (18700, 'n9055741'),
    'trades': (12217, 'n9051970'),
    'reports': (733, 'n3180633'),
    'charts': (9775, 'n5394111'),
    'nordic': (8459, 'n-2510164'),
    'services': (15897, 'n3180633'),
}
ARCHIVE_KM = {
    'name + chart or map evidence + coordinates': .45,
    "name + collector's map point": .42,
    'name + field map square (approximate)': .71,
    'name + Queensland gazetteer coordinates': .95,
}


class Expedition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = server.db()
        cls.db.execute('PRAGMA query_only=ON')

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_public_filters_and_serial_lookup(self):
        for topic, (count, first) in TOP.items():
            with self.subTest(topic=topic):
                page = factbook.browse(self.db, {'topic': topic})
                self.assertEqual(count, page['total'])
                self.assertEqual(first, page['results'][0]['id'])
                profile = server.profile(self.db, first)
                self.assertEqual(first, profile['id'])
                self.assertEqual(first, server.search(self.db, profile['card']['number'])[0]['id'])
                self.assertTrue(profile['book']['local'])
                json.dumps(profile, allow_nan=False)
        p = server.profile(self.db, 'n-6586999')
        self.assertIn('possibly across water', p['card']['notes'][0]['text'])
        p = server.profile(self.db, 'n9055741')
        self.assertIn('provisional', p['summary'])
        self.assertTrue(p['geometry']['coordinates'])
        self.assertIn('https://www.openstreetmap.org/copyright', [r['url'] for r in p['sources']])

    def test_target_partition(self):
        with (ROOT/'data/expedition.csv').open(encoding='utf-8-sig', newline='') as f:
            rows = {r['key']: (r['baseline'], r['addition']) for r in csv.DictReader(f)}
        self.assertEqual(109436, len(rows))
        self.assertEqual(Counter(rows.values()), {
            ('Administrative location only', 'Island record'): 28090,
            ('Administrative location only', 'Nearby only'): 8827,
            ('Administrative location only', 'No additional match'): 30984,
            ('Regional context only', 'Island record'): 3628,
            ('Regional context only', 'Nearby only'): 7731,
            ('Regional context only', 'No additional match'): 30176,
        })
        expected = {k: status for k, (_, status) in rows.items() if status != 'No additional match'}
        actual = dict(self.db.execute("""SELECT key,
            CASE WHEN islanddata=1 THEN 'Island record' ELSE 'Nearby only' END
            FROM entries WHERE fieldwork=1"""))
        self.assertEqual(actual.keys(), expected.keys())
        for k, status in actual.items():
            self.assertEqual(status, expected[k], k)
        self.assertEqual(set(expected), {k for k, in self.db.execute('SELECT key FROM discoveries')})
        self.assertFalse(self.db.execute("""SELECT key FROM entries
            WHERE fieldwork != islanddata+vicinity
            OR (vicinity=1 AND rich+reports+history+people+economy+nature>0)
            OR (reports=1 AND (rich=0 OR accounts=1))
            OR (photos2=1 AND photos=0) LIMIT 1""").fetchone())

    def check_life(self, key, life):
        self.assertIsNone(life['population'], key)
        self.assertIsNone(life['year'], key)
        self.assertTrue(0 <= life['nearest_km'] <= 1.5, key)
        self.assertTrue(80 <= len(life['hook']) <= 155, key)
        self.assertTrue(life['sources'] and all(r['name'] and r['url'].startswith('https://')
                                                for r in life['sources']), key)
        qualifier = {'nearby': 'marker', 'provisional': 'provisional', 'on-island': 'mapped shoreline'}
        for field in ('hook', 'text'):
            self.assertIn(qualifier[life['scope']], life[field], key)
        if life['dataset'].endswith(('fish', 'aqua')):
            self.assertEqual('nearby', life['scope'], key)
            self.assertIn('does not establish', life['text'], key)
        if life['scope'] == 'provisional':
            self.assertTrue(any('openstreetmap.org/' in r['url'] for r in life['sources']), key)

    def check_media(self, key, media):
        self.assertTrue(all(media[f] for f in ('credit', 'license', 'creditUrl', 'licenseUrl',
                                               'evidence', 'evidenceUrl', 'commons_id')), key)
        self.assertTrue(media['creditUrl'].startswith('https://commons.wikimedia.org/'), key)
        m = media['distance_m']
        if media['relation'] == 'vicinity':
            self.assertTrue(0 <= m <= (500 if media['geotag'] == 'camera' else 610), key)
            self.assertRegex(media['evidence'], 'may be outside|may face elsewhere', key)
        elif media['relation'] == 'wildlife':
            self.assertTrue(media['shape'], key)
            self.assertIn('animal', media['evidence'], key)
        else:
            self.assertEqual('subject', media['relation'], key)
            if m is None:
                self.assertIn('Wikidata item', media['evidence'], key)
            else:
                self.assertTrue(0 <= m <= 850, key)

    def check_directory(self, key, poi, pin):
        scope = poi['scope']
        self.assertIn(scope, ('nearby', 'provisional', 'inside'), key)
        self.assertTrue(1 <= len(poi['items']) <= (2 if scope == 'nearby' else 4), key)
        for x in poi['items']:
            self.assertEqual(scope, x['scope'], key)
            self.assertTrue(x['sources'] and x['name'], key)
            self.assertNotIn(x['category'], ('historic site', 'tourist attraction'), key)
            gap = server.distance(*pin, x) * 1000
            # The index uses a local planar approximation. Check geodesic
            # agreement to the nearest metre for nearby matches.
            self.assertAlmostEqual(x['metres'], gap, delta=max(1, gap*.002), msg=key)
            if scope == 'nearby':
                self.assertTrue(0 <= x['metres'] <= 1200, key)

    def check_documentation(self, key, d):
        if a := d.get('article'):
            self.assertIn('oldid=', a['url'], key)
            self.assertIn('action=history', a['history_url'], key)
            self.assertTrue(a['lead'] and a['revision'] and a['score'] >= 20, key)
            if a['offset_km'] is None:
                self.assertEqual('Wikidata', a['method'], key)
            else:
                self.assertTrue(0 <= a['offset_km'] <= 5, key)
        if a := d.get('archive'):
            self.assertTrue(0 <= a['offset_km'] <= ARCHIVE_KM[a['method']], key)
            self.assertTrue(a['source'] and a['history'] and a['license'] and a['url'].startswith('https://'), key)
            if 'square' in a['method']:
                self.assertIn('approximate', a['history'], key)
        if sheet := d.get('maps'):
            self.assertTrue(0 <= sheet['metres'] <= 500, key)
            self.assertIn(len(sheet['maps']), (1, 2), key)
            for m in sheet['maps']:
                self.assertTrue(m['scale'] > 0 and 1800 <= m['year'] <= 2026, key)
                self.assertTrue(m['url'].startswith('https://prd-tnm.s3.amazonaws.com/'), key)

    def test_scope_and_evidence(self):
        # Independent pin coordinates allow a geodesic check on every POI.
        with (ROOT/'data/coverage.csv').open(encoding='utf-8-sig', newline='') as f:
            pins = {r['key']: (float(r['latitude']), float(r['longitude'])) for r in csv.DictReader(f)}
        counts = Counter()
        scopes = Counter()
        photos = set()
        sql = 'SELECT key,record,' + ','.join(TOP) + ' FROM discoveries JOIN entries USING(key)'
        for key, blob, *flags in self.db.execute(sql):
            d = json.loads(zlib.decompress(blob))
            counts.update(d.keys())
            life, poi, media = d.get('life', {}), d.get('poi', {}), d.get('media', {})
            direct = bool({'article','archive','outline','uses','maps'} & d.keys()
                          or life.get('scope') in ('provisional','on-island')
                          or poi.get('scope') in ('provisional','inside')
                          or media.get('relation') in ('subject','wildlife'))
            self.assertEqual(flags, [1, direct, not direct, bool(media), 'archive' in d,
                life.get('dataset','').endswith(('fish','aqua')),
                'article' in d or life.get('scope')=='on-island', 'maps' in d,
                'outline' in d, bool(poi or 'uses' in d)], key)
            self.check_documentation(key, d)
            if life:
                self.check_life(key, life)
                scopes[life['scope']] += 1
            if media:
                self.check_media(key, media)
                self.assertNotIn(media['commons_id'], photos, key)
                photos.add(media['commons_id'])
            if poi:
                self.check_directory(key, poi, pins[key])
            if 'outline' in d:
                self.assertRegex(d['outline'], r'^(way|relation)/[0-9]+$', key)
                self.assertTrue(d['geometry']['coordinates'], key)
            for use in d.get('uses', []):
                self.assertGreater(use['count'], 0, key)
                if use['category'] in ('Homes','Cabins','Farm buildings','Farms','Saunas'):
                    self.assertFalse(use['name'] or use['ref'], key)
            # Verify the reader preserves scope even on mixed-source cards.
            if poi or life or 'uses' in d:
                p = dict(id=key, book={}, sources=[], summary='', card={'notes': []})
                expedition.apply(p, d)
                notes = {n['via']: n['text'] for n in p['card']['notes']}
                if poi and poi['scope']=='nearby':
                    self.assertIn('possibly across water', notes['poi'], key)
                if life:
                    self.assertEqual(life['hook'], notes['life'], key)
                if 'uses' in d:
                    self.assertIn('cannot establish year-round residence', notes['osm'], key)
        self.assertEqual(scopes, {'nearby':27013, 'provisional':425, 'on-island':85})
        self.assertEqual(counts, {'life':27523, 'archive':18700, 'poi':15438, 'maps':9775,
                                  'outline':8459, 'geometry':8459, 'media':2096, 'uses':862, 'article':648})


if __name__ == '__main__':
    unittest.main(verbosity=2)
