"""Download and verify the official UCI Online Retail II archive."""

import argparse
import hashlib
import json
import shutil
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

SOURCE_PAGE = "https://archive.ics.uci.edu/dataset/502/online+retail+ii"
DOWNLOAD_URL = "https://archive.ics.uci.edu/static/public/502/online%2Bretail%2Bii.zip"
RAW = Path("data/raw")
MANIFEST = Path("docs/source_manifest.json")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verified_existing(manifest):
    for item in manifest.get("files", []):
        path = RAW / item["name"]
        if not path.is_file() or path.stat().st_size != item["bytes"] or sha256(path) != item["sha256"]:
            return False
    return bool(manifest.get("files"))


def safe_members(archive):
    total_uncompressed = 0
    for member in archive.infolist():
        name = member.filename
        parts = Path(name.replace("\\", "/")).parts
        if member.is_dir():
            continue
        if len(parts) != 1 or parts[0] in (".", "..") or not name.lower().endswith(".xlsx"):
            raise ValueError(f"Unexpected archive member: {name!r}")
        if (member.external_attr >> 16) & 0o170000 == 0o120000:
            raise ValueError(f"Archive symlink is not allowed: {name!r}")
        total_uncompressed += member.file_size
        if total_uncompressed > 200 * 1024 * 1024:
            raise ValueError("Archive exceeds 200 MiB extracted size limit")
        yield member


def download(refresh=False):
    RAW.mkdir(parents=True, exist_ok=True)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    if MANIFEST.exists() and not refresh:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        if verified_existing(manifest):
            print("Reused verified official download")
            return manifest
        raise RuntimeError("Existing source failed manifest verification; inspect it or use --refresh")
    if any(RAW.iterdir()) and not refresh:
        raise RuntimeError("Raw directory is not empty and has no verified manifest; inspect it before downloading")

    last_error = None
    with tempfile.TemporaryDirectory(dir=RAW) as temporary:
        temporary = Path(temporary)
        archive_path = temporary / "online_retail_II.zip"
        for attempt in range(1, 4):
            try:
                request = urllib.request.Request(DOWNLOAD_URL, headers={"User-Agent": "retail-revenue-audit/1.0"})
                with urllib.request.urlopen(request, timeout=45) as response, archive_path.open("wb") as output:
                    if response.status != 200:
                        raise urllib.error.HTTPError(DOWNLOAD_URL, response.status, "Unexpected status", response.headers, None)
                    shutil.copyfileobj(response, output)
                break
            except (OSError, urllib.error.URLError) as exc:
                last_error = exc
                archive_path.unlink(missing_ok=True)
                if attempt == 3:
                    raise RuntimeError(f"Official download failed after 3 attempts: {exc}") from exc
                time.sleep(attempt)
        if not zipfile.is_zipfile(archive_path):
            raise ValueError("Official response was not a valid ZIP archive")
        with zipfile.ZipFile(archive_path) as archive:
            members = list(safe_members(archive))
            if not members:
                raise ValueError("Archive contains no XLSX workbook")
            extracted = []
            for member in members:
                destination = temporary / member.filename
                with archive.open(member) as source, destination.open("wb") as target:
                    shutil.copyfileobj(source, target)
                if destination.stat().st_size != member.file_size:
                    raise ValueError(f"Archive size mismatch for {member.filename}")
                extracted.append(destination)
        # Keep the archive and extracted workbook unchanged; stage both before promotion.
        files = [archive_path, *extracted]
        if refresh:
            for path in files:
                existing = RAW / path.name
                if existing.exists() and sha256(existing) != sha256(path):
                    raise RuntimeError(f"Refresh differs from existing raw file: {existing}; preserve it manually")
        metadata = [{"name": path.name, "bytes": path.stat().st_size, "sha256": sha256(path)} for path in files]
        for path in files:
            destination = RAW / path.name
            if not destination.exists():
                path.replace(destination)
        manifest = {
            "dataset_title": "Online Retail II",
            "author": "Daqing Chen",
            "source_page": SOURCE_PAGE,
            "download_url": DOWNLOAD_URL,
            "license": "CC BY 4.0",
            "citation": "Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D",
            "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
            "files": metadata,
        }
        MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print("Downloaded and verified:", ", ".join(item["name"] for item in metadata))
        return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Recheck the official source; never overwrite changed raw files")
    download(parser.parse_args().refresh)
