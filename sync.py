from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import pathlib
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent
LIVE = ROOT / "live"
LIVE.mkdir(exist_ok=True)

GH_RAW = os.environ.get(
    "TMC_RAW_BASE",
    "https://raw.githubusercontent.com/ciggerates9-blip/TMC-BCData/main/",
)
BCDATA_SOURCES = [
    "https://git.battlecatsmodding.org/fieryhenry/BCData/raw/branch/main/metadata.json",
    "https://gitlab.com/fieryhenry/bcdata/-/raw/main/metadata.json",
]
LIVE_FILES = {
    "en_units.json": "https://raw.githubusercontent.com/IliyanGavrilov/NekoOptimizer/main/neko/data/en/units.json",
    "jp_units.json": "https://raw.githubusercontent.com/IliyanGavrilov/NekoOptimizer/main/neko/data/jp/units.json",
    "godfat_en.yaml": "https://gitlab.com/godfat/battle-cats-rolls/-/raw/master/build/bc-en.yaml",
    "godfat_jp.yaml": "https://gitlab.com/godfat/battle-cats-rolls/-/raw/master/build/bc-jp.yaml",
}


def fetch_bytes(url: str, timeout: int = 30) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "TMC-BCData-Sync/1.1"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception as e:
        print(f"WARN fetch failed ({url}): {e}")
        return None


def remote_size(url: str, timeout: int = 15) -> int | None:
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "TMC-BCData-Sync/1.1"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            cl = r.headers.get("Content-Length")
            return int(cl) if cl and cl.isdigit() else None
    except Exception:
        return None


def sync_bcdata() -> bool:
    for meta_url in BCDATA_SOURCES:
        raw = fetch_bytes(meta_url)
        if not raw:
            continue
        try:
            meta = json.loads(raw.decode("utf-8"))
        except Exception as e:
            print(f"WARN invalid JSON from {meta_url}: {e}")
            continue

        orig_base = meta.get("base_url", "")
        meta["base_url"] = GH_RAW
        missing = 0

        existing_checks: list[tuple[str, str, str, pathlib.Path, str]] = []
        todo: list[tuple[str, str, str, pathlib.Path, str]] = []
        for cc, versions in meta.get("versions", {}).items():
            if not isinstance(versions, dict):
                continue
            for ver, rel_path in versions.items():
                if not isinstance(rel_path, str):
                    continue
                out = ROOT / rel_path
                url = orig_base + rel_path
                if out.exists():
                    existing_checks.append((cc, ver, rel_path, out, url))
                else:
                    todo.append((cc, ver, rel_path, out, url))

        if existing_checks:
            with ThreadPoolExecutor(max_workers=8) as pool:
                sizes = list(pool.map(lambda item: remote_size(item[4]), existing_checks))
            for (cc, ver, rel_path, out, url), r_sz in zip(existing_checks, sizes):
                if r_sz is not None and r_sz != out.stat().st_size:
                    print(f"Refreshing {cc} {ver} (size {out.stat().st_size} -> {r_sz})")
                    todo.append((cc, ver, rel_path, out, url))

        for cc, ver, rel_path, out, url in todo:
            pack = fetch_bytes(url, timeout=90)
            if pack:
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(pack)
                print(f"Downloaded {cc} {ver} -> {rel_path}")
            elif not out.exists():
                missing += 1
                print(f"ERROR missing archive {cc} {ver}: {rel_path}")

        if missing:
            print(f"ERROR {missing} referenced archive(s) failed; metadata.json not updated.")
            return False

        (ROOT / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return True
    return False


def sync_live() -> dict[str, dict]:
    status_path = LIVE / "status.json"
    prev = {}
    if status_path.exists():
        try:
            prev = json.loads(status_path.read_text(encoding="utf-8"))
        except Exception:
            prev = {}
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    for name, url in LIVE_FILES.items():
        data = fetch_bytes(url)
        if data:
            (LIVE / name).write_bytes(data)
            sha = hashlib.sha256(data).hexdigest()
            prev[name] = {"ok": True, "updated_at": now, "bytes": len(data), "sha256": sha, "url": url}
            print(f"Synced live/{name} ({len(data)} bytes)")
        else:
            entry = prev.get(name, {"url": url})
            entry["ok"] = False
            entry["last_attempt_at"] = now
            prev[name] = entry
    status_path.write_text(json.dumps(prev, indent=2), encoding="utf-8")
    return prev


if __name__ == "__main__":
    bc_ok = sync_bcdata()
    live_st = sync_live()
    if not bc_ok:
        sys.exit(1)
