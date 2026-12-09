from __future__ import annotations

import json
import os
import pathlib
import urllib.request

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
    "en_gacha.json": "https://raw.githubusercontent.com/IliyanGavrilov/NekoOptimizer/main/neko/data/en/gacha.json",
    "godfat_en_gatya.tsv": "https://gitlab.com/godfat/battle-cats-rolls/-/raw/master/build/bc-en.tsv",
}


def fetch_bytes(url: str, timeout: int = 30) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "TMC-BCData-Sync/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception as e:
        print(f"WARN fetch failed ({url}): {e}")
        return None


def sync_bcdata() -> bool:
    for meta_url in BCDATA_SOURCES:
        raw = fetch_bytes(meta_url)
        if not raw:
            continue
        meta = json.loads(raw.decode("utf-8"))
        orig_base = meta.get("base_url", "")
        meta["base_url"] = GH_RAW
        (ROOT / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        for cc, versions in meta.get("versions", {}).items():
            for ver, rel_path in (versions if isinstance(versions, dict) else {}).items():
                if not isinstance(rel_path, str):
                    continue
                out = ROOT / rel_path
                if out.exists():
                    continue
                pack = fetch_bytes(orig_base + rel_path, timeout=90)
                if pack:
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_bytes(pack)
                    print(f"Downloaded {cc} {ver} -> {rel_path}")
        return True
    return False


def tbcml_backup() -> None:
    try:
        from tbcml.core import Apk, CountryCode  # type: ignore

        for cc in (CountryCode.EN, CountryCode.JP):
            latest = Apk.get_latest_version(cc) if hasattr(Apk, "get_latest_version") else None
            print(f"tbcml live check {cc.get_code()}: {latest}")
    except Exception as e:
        print(f"tbcml fallback skipped: {e}")


if __name__ == "__main__":
    if not sync_bcdata():
        tbcml_backup()
    for name, url in LIVE_FILES.items():
        data = fetch_bytes(url)
        if data:
            (LIVE / name).write_bytes(data)
            print(f"Synced live/{name} ({len(data)} bytes)")
