"""Use the named field notes to cache credited Commons images for offline reading."""
from io import BytesIO
import json
import sqlite3
import time

from PIL import Image

if __package__:
    from .book_media_fetch import BOOK, RAW, ROOT, THUMBS, request, fetch, entries
    from .book_media_build import image_record
else:
    from book_media_fetch import BOOK, RAW, ROOT, THUMBS, request, fetch, entries
    from book_media_build import image_record

# The Cousin shoreline has a different reference point from its named record.
# This association is for photo selection only and does not change the geometry.
SUPPLEMENTAL = {
    2186553: 'File:Motuora Island, Hauraki Gulf.jpg',
    4046132: 'File:Pigeon Guillemots on Buldir Island (31823010042).jpg',
}


def references():
    dispatches=json.loads((ROOT/'data'/'dispatches.json').read_bytes())
    return {k:(241364 if k=='g120013' else int(k[1:]))
            for k in dispatches if k=='g120013' or k.startswith('n')}


def cache():
    db=sqlite3.connect(BOOK,timeout=30)
    db.row_factory=sqlite3.Row
    keys=references()
    THUMBS.mkdir(parents=True,exist_ok=True)
    fetch(set(SUPPLEMENTAL.values()),'dispatch')
    records={title:image_record(page,date) for title,page,date in entries('dispatch')}
    updates=[]
    for key,gid in keys.items():
        row=db.execute('SELECT * FROM media WHERE gid=?',(gid,)).fetchone()
        if not row:
            item=records.get(SUPPLEMENTAL.get(gid))
            if not isinstance(item,dict):
                raise ValueError((key, gid, item))
            row=dict(item,gid=gid,source='Field note selection',shared=1)
        else:
            row=dict(row)
        suffix='.png' if row['file'].lower().endswith('.png') else '.jpg'
        fmt='PNG' if suffix=='.png' else 'JPEG'
        target=THUMBS/(str(row['commons_id'])+suffix)
        if not target.exists():
            data=request(row['thumb'],'image/'+fmt.lower())
            with Image.open(BytesIO(data)) as pic:
                assert pic.format==fmt and pic.width>=400
                pic.load()
            part=RAW/(target.name+'.tmp')
            part.write_bytes(data)
            part.replace(target)
            time.sleep(1.1)
        print(key, gid, target.name, flush=True)
        row['image']='/book-media/'+target.name
        updates.append(row)
    with db:
        for row in updates:
            cols=list(row)
            db.execute('INSERT OR IGNORE INTO media ('+', '.join(cols)+') VALUES ('+
                       ', '.join(':'+c for c in cols)+')', row)
            db.execute('UPDATE media SET image=? WHERE commons_id=?',(row['image'],row['commons_id']))
        db.execute('''UPDATE media SET shared=(
            SELECT count(*) FROM media oth WHERE oth.commons_id=media.commons_id)''')
    db.close()


if __name__=='__main__':
    cache()
