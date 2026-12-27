"""Run offline from the root folder using python tests/atlas_test.py."""
from pathlib import Path
import json
import random
import sys
import time
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server as atlas

class Atlas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c=atlas.db()

    @classmethod
    def tearDownClass(cls):
        cls.c.close()

    def test_complete_inventory(self):
        c=self.c
        self.assertEqual(369396,atlas.stats['islands'])
        self.assertEqual(216168,atlas.stats['names'])
        self.assertEqual(369396,sum(z['count'] for z in atlas.zones()))
        self.assertEqual(525430,c.execute("SELECT count(*) FROM ranges").fetchone()[0])
        self.assertEqual(525430,c.execute("SELECT count(*) FROM pins").fetchone()[0])
        self.assertEqual(369396,c.execute("SELECT count(*) FROM catalog").fetchone()[0])
        self.assertEqual(0,c.execute("SELECT count(*) FROM catalog WHERE km IS NULL OR area<=0").fetchone()[0])
        self.assertEqual(0,c.execute("SELECT count(*) FROM links l LEFT JOIN names n ON n.id=l.gid LEFT JOIN island_meta g ON g.id=l.shape WHERE n.id IS NULL OR g.id IS NULL").fetchone()[0])

    def test_guide(self):
        for key,record in atlas.stories.items():
            with self.subTest(key=key):
                p=atlas.profile(self.c,key)
                self.assertEqual(p['id'],key)
                self.assertTrue(p['summary'] and p['sources'] and p['sections'])
                if p.get('image'):
                    self.assertTrue((atlas.PUBLIC/p['image'].lstrip('/')).is_file())
                    self.assertTrue(p['creditUrl'].startswith('https://commons.wikimedia.org/'))
                if p['kind']=='ocean':
                    self.assertFalse(p.get('geometry'))
                json.dumps(p,allow_nan=False)

    def test_index(self):
        all_sizes=['tiny','small','medium','large']
        totals=[atlas.browse(self.c,dict(size=size,sort='name'))['total'] for size in all_sizes]
        self.assertEqual(sum(totals),369396)
        self.assertEqual(totals[0],161778)
        records=atlas.browse(self.c,dict(size='tiny',zone='PYF',named='no',sort='remote'))
        self.assertEqual(records['total'],1080)
        km=[p['townKm'] for p in records['results']]
        self.assertEqual(sorted(km,reverse=True),km)
        for p in records['results']:
            self.assertLess(p['area'],.01)
            self.assertTrue(p['name'].startswith('Unnamed island'))
        for mode in ('largest','smallest','name','remote','town'):
            last=atlas.browse(self.c,dict(sort=mode,page=999999))
            self.assertEqual(last['pages'],last['page'])
            self.assertEqual(len(last['results']),6)

    def test_search(self):
        for query,key in [('Bora Bora','bora-bora'),('Easter Island','rapa-nui'),('Pora Pora','bora-bora'),
                          ('Bali Indonesia','n1650534'),('Point Nemo','point-nemo'),('沖縄',None),
                          ('-16.501,-151.74','bora-bora'),('48.0 -140.0',None),('Lost City','lost-city'),
                          ('Madagascar','n12036340'),('Hawaii','mauna'),('#315487','g315487')]:
            with self.subTest(q=query):
                results=atlas.search(self.c,query)
                self.assertTrue(results)
                if query=='沖縄':self.assertEqual('Okinawa',results[0]['name'])
                elif key:self.assertEqual(key,results[0]['id'])
        self.assertEqual([],atlas.search(self.c,' +%? '))

    def test_geometry(self):
        p=atlas.profile(self.c,'bora-bora')
        self.assertEqual(p['shapeId'],282397)
        self.assertEqual(p['geometry']['type'],'Polygon')
        self.assertTrue(any(f['value']=='Pacific' for f in p['facts']))
        self.assertTrue(any('GDP per person' in row['text'] for row in p['sections']))
        close=atlas.view(self.c,-151.84,-151.65,-16.58,-16.4,12)
        ids={r['shapeId'] for r in close if 'geometry' in r}
        expected={r[0] for r in self.c.execute("""SELECT id FROM island_meta
            WHERE lon BETWEEN -151.84 AND -151.65 AND lat BETWEEN -16.58 AND -16.4""")}
        self.assertEqual(ids,expected)
        for p in atlas.view(self.c,176,-176,-21,-14,8):
            self.assertTrue(abs(p['lon'])>=176)
        with self.assertRaises(ValueError):
            atlas.api(self.c,'/api/view',dict(west="nan",east="2",south="2",north="4",zoom="3"))
        with self.assertRaises(KeyError):
            atlas.profile(self.c,'unknown')

    def test_sample_profiles(self):
        rng=random.Random(531)
        keys=['n-152872','n2843443','g315487','g273779','g282397','n4033284','g209858']
        for k in rng.sample(range(1,525431),150):
            gid,sid=self.c.execute("SELECT gid,shape FROM pins WHERE id=?",(k,)).fetchone()
            keys.append('n'+str(gid) if gid else 'g'+str(sid))
        for key in keys:
            p=atlas.profile(self.c,key)
            self.assertTrue(p['sources'])
            self.assertTrue(-90<=p['lat']<=90 and -180<=p['lon']<=180)
            self.assertFalse(any(q['id']==p['id'] for q in p['nearby']))
            self.assertTrue(p['sections'])
            json.dumps(p,allow_nan=False)
            if 'shapeId' in p:self.assertIn(p['geometry']['type'],('Polygon','MultiPolygon'))

if __name__=='__main__':
    unittest.main(verbosity=2)
