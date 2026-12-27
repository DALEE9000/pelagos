"""Island-level Maldives census tables, keyed by census atoll plus island."""
from pathlib import Path
import unicodedata
import re
import openpyxl

raw=Path(__file__).resolve().parents[1]/'raw/local_life'
base='https://statisticsmaldives.gov.mv/mbs/wp-content/uploads/2023/'
atolls=dict(zip('HA HDh Sh N R B Lh K AA Adh V M F Dh Th L GA GDh Gn S'.split(),
    'Haa Alifu Atholhu/Haa Dhaalu Atholhu/Shaviyani Atholhu/Noonu Atoll/Raa Atoll/Baa Atholhu/Faadhippolhu Atoll/Kaafu Atoll/Northern Ari Atoll/Southern Ari Atoll/Vaavu Atholhu/Meemu Atholhu/Faafu Atholhu/Dhaalu Atholhu/Thaa Atholhu/Laamu/Gaafu Alif Atoll/Gaafu Dhaalu Atoll/Gnyaviyani Atoll/Seenu'.split('/')))
# Reviewed matches where the atoll field is missing or aliases produce duplicate hits.
manual={
 'HA.Uligamu':1281859, 'HDh.Hanimaadhoo':10177632, 'Sh.Goidhoo':1282305,
 'R.Maduvvari':1282067, 'R.Vaadhoo':1281839, 'B.Dharavandhoo':1282410,
 'B.Dhonfanu':1282416,'B.Eydhafushi':7910003,'B.Fehendhoo':1282369,
 'B.Fulhadhoo':1282333,'B.Hithaadhoo':1282254,'B.Kamadhoo':1282123,
 'B.Kendhoo':1282162,'B.Kihaadhoo':1282160,'B.Kudarikilu':1282131,
 'B.Maalhos':1282040,'B.Thulhaadhoo':1281864,'Lh.Naifaru':1281951,
 'K.Dhiffushi':-744287,'K.Himmafushi':-4177384,'AA.Bodufolhudhoo':10172846,
 'AA.Himandhoo':-2177946,'AA.Thoddoo':1337224,'Adh.Hangnameedhoo':-56276654,
 'Adh.Mahibadhoo':1282043,'Adh.Omadhoo':1282479,'V.Keyodhoo':1282172,
 'M.Naalaafushi':10175050,'F.Feeali':-2376808,'F.Magoodhoo':1282048,
 'Dh.Meedhoo':10172844,'Th.Buruni':1282451,'Th.Dhiyamigili':10177642,
 'Th.Guraidhoo':1282299,'Th.Madifushi':1281968,'Th.Thimarafushi':1281875,
 'Th.Vandhoo':10175042,'Th.Veymandoo':1281851,'Th.Vilufushi':1281807,
 'L.Dhabidhoo':1282446,'L.Fonadhoo':1282345,'L.Gaadhoo*':1282324,
 'L.Hithadhoo':1282255,'L.Isdhoo':1282212,'L.Kunahandhoo':1282119,
 'L.Maabaidhoo':1282080,'L.Maamendhoo':1282020,'L.Mundoo':7874593,
 'GDh.Madaveli':1282076,
}

def norm(s):
    s=re.sub('[^a-z]','',unicodedata.normalize('NFKD',s.lower())).removesuffix('island')
    return re.sub(r'(.)\1+',r'\1',s)

def variants(t):
    return t.replace('nd','d').replace('ng','g').replace('nb','b').replace('dhdh','hdh').replace('hdh','dhdh')

def records(filename):
    wb=openpyxl.load_workbook(raw/filename,read_only=True,data_only=True)
    results={(v[0],v[1]):v for v in wb.active.values if v[0] in atolls}
    wb.close()
    return results

def census(c):
    rows=records('p3.xlsx')
    emp=records('emp.xlsx')
    pop=records('pop.xlsx')
    assert len(rows)==187 and len(emp)==186
    ns=c.execute("select n.*, l.shape from names n left join links l on n.id=l.gid where n.cc='MV' and n.code='ISL'").fetchall()
    names={r['id']:{variants(norm(s)) for s in [r['name']]+r['aliases'].split(',') if s} for r in ns}
    for (a,b),row in rows.items():
        if a=='S' and b in ('Maradhoo-Feydhoo','Hulhudhoo','Meedhoo'):continue
        if a=='GDh' and b=='Gadhdhoo':continue
        key=a+'.'+b
        options=[n for n in ns if variants(norm(b)) in names[n['id']] and n['admin']==atolls[a]]
        if key in manual:
            gid=manual[key]
            assert variants(norm(b)) in names[gid]
        elif options:
            first=min(options,key=lambda n:(n['shape']==None,norm(n['name'])!=norm(b),n['id']<0))
            if not all(abs(n['lat']-first['lat'])<.012 and abs(n['lon']-first['lon'])<.012 for n in options):continue
            gid=first['id']
        else:continue
        label=b.rstrip('*')
        total,prev=row[2],row[5]
        sources=[dict(name='Maldives Bureau of Statistics · Census table P3',url=base+'07/P3.pdf')]
        if key=='L.Gaadhoo*':
            assert total is None
            hook='By the 2022 census, the Maldives Bureau of Statistics listed Gaadhoo as uninhabited.'
            text=f'The 2014 census counted {prev:,} residents on Gaadhoo in Laamu. The 2022 table specifically marks it as uninhabited.'
            yield ('n'+str(gid),0,2022,hook,'Census history',text,sources,1,1,0,0)
            continue
        assert total>0
        if (a,b) not in emp or (a,b) not in pop:continue
        assert total==pop[a,b][2]
        pct=emp[a,b][5]
        assert 0<pct<100
        if prev and isinstance(prev,int) and prev!=total:
            diff=total-prev
            hook=f'The 2022 census counted {total:,} residents on {label}, {abs(diff):,} {"more" if diff>0 else "fewer"} than eight years earlier.'
            text=f'The resident count for {label} {"rose" if diff>0 else "fell"} from {prev:,} in 2014 to {total:,} in 2022.'
        else:
            hook=f'In 2022, {label} had {total:,} residents. Of those aged 15 and over, {pct:.1f}% were employed.'
            text=f'The 2022 census recorded {total:,} residents on {label}.'
        text+=f' Among residents aged 15 or older, {pct:.1f}% were employed. The figures cover the administrative island ({a}. {label}) and include residents of all nationalities.'
        sources.append(dict(name='Maldives Bureau of Statistics · Island employment, 2022',url=base+'10/Island-Level-Indicator-Sheet-Emp.xlsx'))
        yield ('n'+str(gid),total,2022,hook,'Residents and work',text,sources,0,1,1,0)
