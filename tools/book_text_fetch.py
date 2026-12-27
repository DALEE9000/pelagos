"""Cache one checksummed compressed English Wikimedia collection for local matching."""
import hashlib
import json
from pathlib import Path
import shutil
import time
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "raw" / "book_text"
REVISION = "b04c8d1ceb2f5cd4588862100d08de323dccfbaa"
REPO = "https://huggingface.co/datasets/wikimedia/wikipedia"
HEADERS = {"User-Agent": "IslandAtlas/1.0 educational offline reference index"}


def fetch_shards():
    CACHE.mkdir(parents=True, exist_ok=True)
    meta = CACHE / "enmeta.json"
    if not meta.exists():
        url = f"https://huggingface.co/api/datasets/wikimedia/wikipedia/tree/{REVISION}/20231101.en"
        with urlopen(Request(url, headers=HEADERS), timeout=60) as response:
            meta.write_bytes(response.read())
    coords = CACHE / "geo_tags.sql.gz"
    if not coords.exists():
        url = "https://dumps.wikimedia.org/enwiki/latest/enwiki-latest-geo_tags.sql.gz"
        tmp = coords.with_suffix(".partial")
        with urlopen(Request(url, headers=HEADERS), timeout=120) as src, tmp.open("wb") as out:
            shutil.copyfileobj(src, out)
        tmp.replace(coords)
    shards = json.loads(meta.read_bytes())
    for part in shards:
        dest = CACHE / Path(part["path"]).name
        expected = part["lfs"]["oid"]
        if dest.exists() and dest.stat().st_size == part["size"]:
            with dest.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() == expected:
                    print("Cached", dest.name, flush=True)
                    continue
        tmp = dest.with_suffix(".partial")
        url = f"{REPO}/resolve/{REVISION}/{part['path']}"
        for attempt in range(3):
            try:
                start = time.monotonic()
                with urlopen(Request(url, headers=HEADERS), timeout=120) as response, tmp.open("wb") as f:
                    shutil.copyfileobj(response, f, 2**20)
                with tmp.open("rb") as f:
                    if (tmp.stat().st_size != part["size"]
                            or hashlib.file_digest(f, "sha256").hexdigest() != expected):
                        raise ValueError("Wrong size or digest")
                tmp.replace(dest)
                print(f"{dest.name} verified ({time.monotonic() - start:.1f}s)", flush=True)
                break
            except (OSError, ValueError) as exc:
                print("Retry", dest.name, exc, flush=True)
                if getattr(exc, "code", None) == 429:
                    time.sleep(max(60, int(exc.headers.get("Retry-After", 60))))
                else:
                    time.sleep(3 * (attempt + 1))
        else:
            print("Failed", dest.name, flush=True)


if __name__ == "__main__":
    fetch_shards()
