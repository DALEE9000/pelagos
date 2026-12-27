"""Open Finnish toponym collection dates from Aalto's linked Nimiarkisto."""
from deep_text_fetch import UA,RAW
import urllib.request
from urllib.parse import urlencode
import gzip
import argparse

URL="https://ldf.fi/kotus-names-archive/sparql"
PREFIX="""
PREFIX a: <http://ldf.fi/kotus-names-archive/>
PREFIX n: <http://ldf.fi/schema/kotus-names-archive/>
PREFIX s: <http://www.w3.org/2004/02/skos/core#>
PREFIX g: <http://www.w3.org/2003/01/geo/wgs84_pos#>
PREFIX r: <http://www.w3.org/2000/01/rdf-schema#>
"""


def fetch(key,query):
    target=RAW/(key+".csv.gz")
    if not target.exists():
        req=urllib.request.Request(URL+"?"+urlencode({"query":PREFIX+query}),headers={
            "Accept":"text/csv","User-Agent":UA,"Accept-Encoding":"gzip"})
        with urllib.request.urlopen(req,timeout=140) as resp:
            data=resp.read()
            if resp.getheader("Content-Encoding")=="gzip":
                data=gzip.decompress(data)
            assert resp.getheader("Content-Type").startswith("text/csv")
            target.write_bytes(gzip.compress(data))
    data=gzip.decompress(target.read_bytes()).decode()
    print(key,len(data),data[:1460],flush=True)
    return data


if __name__=="__main__":
    fetch("fin_classes","SELECT ?s ?o WHERE { ?s s:prefLabel ?o . VALUES ?o {'saari'@fi 'saari' 'luoto'@fi 'luoto' 'kari'@fi 'kari' 'saariryhmä' 'saariryhmä'@fi 'saaret' 'saaret'@fi} FILTER(STRSTARTS(str(?s),str(n:))) }")
    for kind in ["41","73","3","17"]:
        data=fetch("fin_islands_"+kind,"""SELECT ?s ?name ?date ?parish ?lat ?lng ?accuracy WHERE {
              ?s a n:place_type_"""+kind+""" ; s:prefLabel ?name ; n:stamp_date ?date ;
                 n:parish ?parish ; g:lat ?lat ; g:long ?lng ; n:positioning_accuracy ?accuracy .
        }""")
