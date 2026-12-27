"""Offline integrity, coverage, classification, search and card regression tests."""
from pathlib import Path
import sys
import json
import unittest
import random

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from data import factbook, cards

class Book(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.c=server.db()
    @classmethod
    def tearDownClass(cls):cls.c.close()
    def test_corpus(self):
        c=self.c
        self.assertEqual(525430,c.execute('SELECT count(*) FROM cards').fetchone()[0])
        self.assertEqual(0,c.execute('''SELECT count(*) FROM cards c LEFT JOIN names n ON n.id=c.opposite
            WHERE n.id IS NULL OR n.code IN ('ISLS','ISLX') OR remote NOT BETWEEN 0 AND 100 OR gap<0''').fetchone()[0])
        self.assertEqual(234497,server.stats['book']['all'])
        self.assertEqual(13128+server.stats['book']['accounts']+server.stats['book']['reports'],server.stats['book']['rich'])
        self.assertEqual(27015,server.stats['book']['rich'])
        self.assertEqual(926,server.stats['book']['deep'])
        self.assertEqual(0,c.execute('SELECT count(*) FROM entries WHERE history+people+economy+nature>0 AND rich=0').fetchone()[0])
        self.assertEqual(0,c.execute("SELECT count(*) FROM entries WHERE rich=1 AND rank>?",(server.stats['book']['rich'],)).fetchone()[0])
        self.assertEqual(0,c.execute("SELECT count(*) FROM entries WHERE image IS NOT NULL AND image NOT LIKE '/%' AND image NOT LIKE 'https://%'").fetchone()[0])
        for row in c.execute("SELECT DISTINCT image FROM entries WHERE image LIKE '/%'"):
            self.assertTrue((server.PUBLIC/row[0].lstrip('/')).is_file(),row[0])
        for db in factbook.AVAILABLE:
            self.assertEqual('ok',c.execute(f'PRAGMA {db}.quick_check').fetchone()[0])
        # Every inventory name is represented, including merged editorial aliases.
        missing=list(c.execute("SELECT id FROM names n LEFT JOIN entries e ON e.key='n'||n.id WHERE e.key IS NULL"))
        self.assertEqual(51,len(missing))
        for row in missing:
            item=server.item(*server.records(c,'n'+str(row[0])))
            self.assertIsNotNone(c.execute('SELECT key FROM entries WHERE key=?',(item['id'],)).fetchone())
        self.assertEqual(0,c.execute("""SELECT count(*) FROM island_meta m LEFT JOIN links l ON l.shape=m.id
            LEFT JOIN entries e ON e.key='g'||m.id WHERE m.name IS NOT NULL AND l.gid IS NULL
            AND e.key IS NULL AND m.id NOT IN (273844,340914,376875,273779)""").fetchone()[0])
    def test_queries(self):
        c=self.c
        for topic,total in server.stats['book'].items():
            with self.subTest(topic=topic):
                last=factbook.browse(c,dict(topic=topic,page='999999'))
                self.assertEqual(total,last['total'])
                self.assertEqual(last['page'],last['pages'])
                self.assertEqual(total,18*(last['page']-1)+len(last['results']))
        for q in ['shipwrecks','São Miguel','beekeeping','copra','pearls','sago','pearl diving']:
            self.assertGreater(factbook.browse(c,dict(q=q))['total'],0,q)
        self.assertGreater(factbook.browse(c,dict(topic='all',q='沖縄'))['total'],0)
        self.assertEqual(factbook.browse(c,dict(q='zzzzzzxq'))['total'],0)
        self.assertRaises(ValueError,factbook.browse,c,dict(topic='unknown'))
    def test_places(self):
        c=self.c
        self.assertEqual(c.execute('SELECT sum(total) FROM site_counts').fetchone()[0],900390)
        p=server.profile(c,'n2089695')
        self.assertEqual(p['book']['sites']['Settlement']['count'],56)
        self.assertEqual(p['book']['sites']['Farming']['count'],10)
        self.assertEqual(p['book']['territory']['name'],'Papua New Guinea')
        self.assertEqual(len(factbook.sites(c,dict(shape=p['shapeId'],category='Settlement',page='3'))['results']),8)
        self.assertEqual(factbook.sites(c,dict(shape=p['shapeId'],category='Settlement',q='Wassanga'))['results'][0]['name'],'Wassanga')
        self.assertEqual(10759,c.execute('SELECT count(*) FROM glacial').fetchone()[0])
        self.assertEqual(4042,c.execute('SELECT count(*) FROM energy').fetchone()[0])
        self.assertEqual(840,c.execute('SELECT count(*) FROM voyage').fetchone()[0])
    def test_field_cards(self):
        c=self.c
        keys=set(factbook.DISPATCHES)|set(cards.PHOTOS)|set(server.stories)|{'n1873625','n1735444','n2089695','n-15696502','g315487'}
        for number in random.Random(2477).sample(range(1,525431),90):
            keys.add(server.search(c,f'P{number:06d}')[0]['id'])
        for key in keys:
            p=server.profile(c,key)
            card=p['card']
            self.assertRegex(card['number'],r'^P[0-9]{6}$')
            self.assertTrue(card['notes'][0]['text'])
            self.assertEqual(p['id'],server.search(c,card['number'])[0]['id'])
            json.dumps(p,allow_nan=False)
            if key in cards.PHOTOS or key in factbook.DISPATCHES:
                self.assertTrue(p['image'].startswith('/book-media/'))
                self.assertTrue(p['creditUrl'].startswith('https://commons.wikimedia.org/'))
            if 'opposite' in card:
                a=server.item(*server.records(c,card['opposite']['id']))
                check=server.distance(-p['lat'],p['lon']+180,a)
                stored=c.execute('SELECT gap FROM cards WHERE number=?',(int(card['number'][1:]),)).fetchone()[0]
                self.assertAlmostEqual(check,stored,delta=.001)
        self.assertEqual('P041475',server.profile(c,'n1873625')['card']['number'])
if __name__=='__main__':unittest.main(verbosity=2)
