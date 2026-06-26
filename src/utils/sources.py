from __future__ import annotations

from pathlib import Path
from datetime import datetime
import hashlib
import json
import re
import shutil
import zipfile
import yaml

SUPPORTED_IMPORT_EXTENSIONS = {".pdf", ".xlsx", ".csv"}
MANIFEST_PATH = Path("data/processed/file_manifest.json")


def load_sources(path: str | Path = "config/sources.yml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {"sources": {}}


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-") or "file"


def file_hash_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def file_hash_path(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def safe_database_filename(source_key: str, original_name: str, content: bytes) -> str:
    original = Path(original_name)
    stem = slugify(original.stem)
    suffix = original.suffix.lower()
    digest = file_hash_bytes(content)
    today = datetime.now().strftime("%Y%m%d")
    return f"{today}-{source_key}-{stem}-{digest}{suffix}"


def _load_manifest() -> dict:
    if not MANIFEST_PATH.exists():
        return {"files": []}
    try:
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"files": []}


def _save_manifest(manifest: dict) -> None:
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def _record_manifest(original_name: str, stored_path: Path, source_key: str, digest: str) -> None:
    manifest = _load_manifest()
    files = manifest.setdefault("files", [])
    if any(item.get("hash") == digest for item in files):
        return
    files.append({
        "hash": digest,
        "original_name": original_name,
        "stored_path": str(stored_path),
        "source_key": source_key,
        "imported_at": datetime.now().isoformat(timespec="seconds"),
    })
    _save_manifest(manifest)


def _target_for_source(source_key: str, source_config: dict) -> Path:
    return Path(source_config.get("storage_path", f"data/database/{source_key}"))


def save_upload_to_database(uploaded_file, source_key: str, source_config: dict) -> Path:
    content = uploaded_file.getvalue()
    target_dir = _target_for_source(source_key, source_config)
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = safe_database_filename(source_key, uploaded_file.name, content)
    target_path = target_dir / filename
    target_path.write_bytes(content)
    _record_manifest(uploaded_file.name, target_path, source_key, file_hash_bytes(content))
    return target_path


def infer_source_key_from_path(path: str | Path) -> str:
    value = str(path).lower()
    if "prime visa" in value or "prime_visa" in value:
        return "prime_visa"
    if "amex" in value:
        return "amex"
    if "robinhood investing" in value:
        return "robinhood_investing"
    if "robinhood gold" in value or "gold card" in value:
        return "robinhood_gold_card"
    if "checkings" in value or "checking" in value:
        return "schwab_checking"
    if "brokerage" in value:
        return "schwab_brokerage"
    if "rbc" in value:
        return "rbc_fund"
    if "401k" in value or "fidelity" in value:
        return "fidelity_401k"
    return "uncategorized"


def import_existing_folder(source_folder: str | Path, database_dir: str | Path = "data/database") -> int:
    source_folder = Path(source_folder)
    count = 0
    sources = load_sources().get("sources", {})
    known_hashes = {item.get("hash") for item in _load_manifest().get("files", [])}

    for path in source_folder.rglob("*"):
        if not path.is_file() or path.name.startswith("._") or path.name == ".DS_Store":
            continue
        if path.suffix.lower() not in SUPPORTED_IMPORT_EXTENSIONS:
            continue

        digest = file_hash_path(path)
        if digest in known_hashes:
            continue

        source_key = infer_source_key_from_path(path)
        source_config = sources.get(source_key, {"storage_path": str(Path(database_dir) / source_key)})
        target_dir = _target_for_source(source_key, source_config)
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{slugify(path.stem)}-{digest}{path.suffix.lower()}"
        shutil.copy2(path, target)
        _record_manifest(str(path), target, source_key, digest)
        known_hashes.add(digest)
        count += 1

    return count


def import_zip_file(uploaded_zip, database_dir: str | Path = "data/database") -> int:
    temp_root = Path("data/processed/_tmp_zip_import")
    if temp_root.exists():
        shutil.rmtree(temp_root)
    temp_root.mkdir(parents=True, exist_ok=True)

    zip_path = temp_root / "upload.zip"
    zip_path.write_bytes(uploaded_zip.getvalue())

    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(temp_root / "extracted")

    count = import_existing_folder(temp_root / "extracted", database_dir=database_dir)
    shutil.rmtree(temp_root, ignore_errors=True)
    return count


def list_database_files(database_dir: str | Path = "data/database") -> list[dict]:
    root = Path(database_dir)
    files = []
    if not root.exists():
        return files

    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.name == ".gitkeep" or path.name.startswith("._") or path.name == ".DS_Store":
            continue
        files.append({
            "file_name": path.name,
            "path": str(path),
            "extension": path.suffix.lower(),
            "size_kb": round(path.stat().st_size / 1024, 1),
            "modified": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
        })
    return files
