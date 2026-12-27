"""Coverage and attribution checks for the supplementary records."""
import json, sqlite3, sys, unittest, zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import server
from data import factbook

class Regional(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.db=server.db()
    @classmethod
    def tearDownClass(cls):cls.db.close()
    def test_source_counts(self):
        counts=server.stats['book']
        for k,n in dict(census=236,archives=2576,languages=9687,status=13743,naming=42131,
                        shore=28083,landuse=16361,gazette=150099,newphotos=2845,photos=15532,accounts=13154).items():
            self.assertEqual(n,counts[k],k)
        self.assertEqual(counts['fresh'],179843)
        self.assertEqual(221378,self.db.execute("SELECT count(*) FROM entries WHERE rich=0 OR accounts=1 OR reports=1").fetchone()[0])
        for cond in ('gazette=1 AND languages=1','accounts=1 AND (fresh=0 OR rich=0)',
                     'fresh=1 AND rich=1 AND accounts=0 AND reports=0','newphotos=1 AND photos=0'):
            self.assertFalse(self.db.execute('SELECT key FROM entries WHERE '+cond+' LIMIT 1').fetchone())
        self.assertFalse(self.db.execute("""SELECT key FROM entries e LEFT JOIN maritime m ON m.place=e.key
              WHERE (rich=0 OR accounts=1 OR reports=1) AND (m.km IS NULL OR m.km<0) LIMIT 1""").fetchone())
        self.assertEqual(3807,self.db.execute('SELECT count(*) FROM ports').fetchone()[0])
        self.assertGreater(factbook.browse(self.db,dict(topic='languages',q='Sanane'))['total'],0)
        self.assertEqual(counts['gaps'],37907)
        self.assertEqual(counts['gaps'],221378-counts['fresh']-self.db.execute(
            'SELECT count(*) FROM entries WHERE fresh=0 AND islanddata=1').fetchone()[0])
        self.assertEqual(counts['detail']+counts['location'],counts['gazette'])
        self.assertEqual(factbook.browse(self.db,dict(topic='languages',lang='id'))['total'],702)
        self.assertEqual(factbook.browse(self.db,dict(topic='languages',lang='id',q='Sanane'))['results'][0]['id'],'n1902979')
    def test_regional_reader(self):
        for key in ['n1902979','n1282257','n1282324','n-141713887','n-115368758','g195788','g284707','g128686']:
            with self.subTest(key=key):
                p=server.profile(self.db,key)
                d=p['book']['local']
                self.assertEqual(key,p['id'])
                json.dumps(p,allow_nan=False)
                if key=='n1902979':
                    self.assertIn('Fishing',p['card']['notes'][0]['text'])
                    self.assertEqual('id',d['article']['lang'])
                    self.assertEqual('BP',d['registers'][0]['status'])
                if key=='n1282257':self.assertIn({'label':'Census · 2022','value':'13,759'},p['facts'])
                if key=='n1282324':self.assertEqual(0,d['life']['population'])
                if key=='n-141713887':
                    self.assertIn('Farms',[x['category'] for x in d['uses']])
                    self.assertTrue(p['geometry']['coordinates'])
                    self.assertNotIn('No individual coastline',p['summary'])
                if key=='n-115368758':self.assertEqual('TBP',d['registers'][0]['status'])
                if key=='g195788':self.assertTrue(d['life']['history'])
                if key=='g284707':self.assertIn('offshore',p['evidence'])
                if key=='g128686':self.assertEqual(1,d['stub']['score'])
    def test_sources(self):
        for payload, in self.db.execute("SELECT payload FROM regional"):
            d=json.loads(zlib.decompress(payload))
            a=d.get('article') or d.get('stub')
            if a:
                self.assertTrue(a['url'].startswith('https://'+a['lang']+'.wikipedia.org/'))
                self.assertTrue(a['history_url'].startswith('https://'))
                self.assertTrue(a['lead'])
                self.assertEqual('article' in d,a['score']>=20)
            if 'media' in d:
                self.assertTrue(all(d['media'][k] for k in ('credit','license','creditUrl','evidence','evidenceUrl')))
            if 'life' in d:self.assertTrue(d['life']['sources'])
            for f in d.get('uses',[]):
                if f['category'] in ('Homes','Cabins','Buildings','Saunas','Farm buildings','Farms'):
                    self.assertFalse(f['name'] or f['ref'])
if __name__=='__main__':unittest.main(verbosity=2)
