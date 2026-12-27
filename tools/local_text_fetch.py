"""Download checksummed language archives and Wikimedia lookup tables."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import time
from urllib.request import Request,urlopen

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw" / "local_text"
REVISION = "b04c8d1ceb2f5cd4588862100d08de323dccfbaa"
REPO = "https://huggingface.co/datasets/wikimedia/wikipedia"
PRIMARY = "sv fi no nn da id ceb ja el hr ko zh".split()
HEADERS = {"User-Agent":"Pelagos/1.0 (educational offline geographic index)"}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(url,target,size=None,checksum=None):
    if target.is_file() and (not size or target.stat().st_size==size):
        if not checksum or sha(target)==checksum:
            return
    part = target.with_suffix(".part")
    for attempt in range(3):
        try:
            with urlopen(Request(url,headers=HEADERS),timeout=180) as resp, part.open("wb") as f:
                shutil.copyfileobj(resp,f,1024*1024)
                expected = size or int(resp.headers.get("Content-Length","0"))
            if expected and part.stat().st_size!=expected:
                raise ValueError("incomplete download")
            if checksum and sha(part)!=checksum:
                raise ValueError("digest mismatch")
            part.replace(target)
            print(target.name, target.stat().st_size, flush=True)
            return
        except (OSError, ValueError) as err:
            if attempt==2 or getattr(err,"code",None) in (403,404):
                raise
            time.sleep(60 if getattr(err,"code",None)==429 else 5)


def download(lang):
    assert re.fullmatch("[a-z-]+",lang)
    RAW.mkdir(parents=True,exist_ok=True)
    source = f"https://dumps.wikimedia.org/{lang}wiki/latest/{lang}wiki-latest-"
    for kind in ("page_props","geo_tags"):
        fetch(source + kind+".sql.gz",RAW/f"{lang}.{kind}.sql.gz")
    manifest = RAW/f"{lang}.json"
    fetch(f"https://huggingface.co/api/datasets/wikimedia/wikipedia/tree/{REVISION}/20231101.{lang}",manifest)
    parts = json.loads(manifest.read_bytes())
    assert parts and all(row["path"].endswith(".parquet") for row in parts)
    for part in parts:
        path = part["path"]
        output = RAW / f"{lang}.{Path(path).name}"
        if not output.exists() and sum(p.stat().st_size for p in RAW.glob("*") if p.is_file())+part["size"] > 14_600_000_000:
            raise ValueError("Archive budget exhausted. Run matching and remove verified shards first.")
        fetch(f"{REPO}/resolve/{REVISION}/{path}",output,part["size"],part["lfs"]["oid"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lang",nargs="*",default=PRIMARY)
    for lang in parser.parse_args().lang:
        try:
            download(lang)
        except (ValueError,OSError) as e:
            print(lang, e, flush=True)
