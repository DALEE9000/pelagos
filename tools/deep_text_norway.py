"""Download Kartverket's complete SSR public archive."""
import urllib.request,urllib.error
import shutil
from deep_text_fetch import RAW,UA

ID="e1c50348-962d-4047-8325-bdc265c853ed"
ENDPOINT="https://nedlasting.geonorge.no"

def fetch(path,url=ENDPOINT):
    try:
        with urllib.request.urlopen(urllib.request.Request(url+path,headers={"User-Agent":UA}),timeout=45) as response:
            mime=response.headers.get("Content-Type","")
            print(path,mime,response.headers.get("Content-Length"),flush=True)
            if path.endswith(".zip") and ("zip" in mime or "octet-stream" in mime):
                with (RAW/"no_archive.zip").open("wb") as output:
                    shutil.copyfileobj(response,output,1024*1024)
                return True
            else:
                obj=response.read(1500000)
                filename=RAW/("no_"+path.replace("/","_")[:50]+".txt")
                filename.write_bytes(obj)
                print(obj[:300])
    except (OSError,urllib.error.HTTPError) as e:
        print(path,str(e)[:130],flush=True)


if __name__=="__main__":
    if not (RAW/"no_archive.zip").exists():
        for path in ("/geonorge/Basisdata/StedsnavnKomplettSSR/GML/Basisdata_0000_Norge_4258_StedsnavnKomplettSSR_GML.zip",
                     "/geonorge/Basisdata/StedsnavnKomplettSSR/GML/"):
            if fetch(path):
                break
