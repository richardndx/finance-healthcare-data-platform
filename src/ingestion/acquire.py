"""Download public SEC data into immutable local snapshots."""

import argparse
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def download(url, dest):
    if urlparse(url).scheme != "https" or urlparse(url).hostname not in {
        "www.sec.gov",
        "data.sec.gov",
    }:
        raise ValueError("Only HTTPS SEC URLs are permitted")
    agent = os.environ["SEC_USER_AGENT"]
    if "@" not in agent:
        raise ValueError("Set SEC_USER_AGENT with real contact email")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        raise FileExistsError(dest)
    temp = dest.with_suffix(dest.suffix + ".part")
    h = hashlib.sha256()
    size = 0
    time.sleep(0.5)
    try:
        with requests.get(
            url,
            headers={"User-Agent": agent, "Accept-Encoding": "gzip, deflate"},
            stream=True,
            timeout=(15, 120),
            allow_redirects=False,
        ) as r:
            if r.status_code != 200:
                raise RuntimeError(
                    f"HTTP {r.status_code}; stop and retry later if appropriate"
                )
            with temp.open("wb") as f:
                for chunk in r.iter_content(1024 * 1024):
                    f.write(chunk)
                    h.update(chunk)
                    size += len(chunk)
        if not size:
            raise ValueError("Empty response")
        temp.replace(dest)
    finally:
        temp.unlink(missing_ok=True)
    meta = dict(
        url=url,
        retrieved_utc=datetime.now(timezone.utc).isoformat(),
        bytes=size,
        sha256=h.hexdigest(),
    )
    dest.with_suffix(dest.suffix + ".meta.json").write_text(json.dumps(meta, indent=2))
    return dest


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["target", "target-index", "file"])
    p.add_argument("--url")
    p.add_argument("--name")
    a = p.parse_args()
    run = ROOT / "raw" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    if a.mode == "target":
        download(
            "https://data.sec.gov/api/xbrl/companyfacts/CIK0000027419.json",
            run / "target.json",
        )
    elif a.mode == "target-index":
        f = download(
            "https://data.sec.gov/submissions/CIK0000027419.json",
            run / "target_index.json",
        )
        recent = json.loads(f.read_text())["filings"]["recent"]
        for i, form in enumerate(recent["form"]):
            if form in {"10-K", "10-K/A", "10-Q", "10-Q/A"}:
                print(
                    recent["reportDate"][i],
                    recent["filingDate"][i],
                    form,
                    recent["accessionNumber"][i],
                )
    else:
        if not a.url or not a.name or Path(a.name).name != a.name:
            p.error("Provide --url and simple --name")
        download(a.url, run / a.name)
    print("Snapshot directory:", run)


if __name__ == "__main__":
    main()
