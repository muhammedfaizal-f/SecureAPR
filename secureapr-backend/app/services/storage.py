import hashlib
import shutil
import zipfile
from pathlib import Path
from fastapi import HTTPException, UploadFile
from ..config import settings

MAX_BYTES = settings.MAX_UPLOAD_MB * 1024 * 1024
MAX_FILES = 200
MAX_UNZIPPED_BYTES = 20 * 1024 * 1024
ALLOWED_INSIDE_ZIP = {".py", ".txt", ".md", ".json", ".toml", ".cfg", ".ini", ".yml", ".yaml"}


def project_dir(user_id: int, project_id: int) -> Path:
    return Path(settings.UPLOAD_DIR).resolve() / str(user_id) / str(project_id)


async def read_limited(file: UploadFile) -> bytes:
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"File too large (max {settings.MAX_UPLOAD_MB} MB)")
    if not data:
        raise HTTPException(400, "Empty file")
    return data


MAX_RATIO = 100


def safe_extract(zip_path: Path, dest: Path) -> None:
    dest = dest.resolve()
    try:
        zf = zipfile.ZipFile(zip_path)
    except zipfile.BadZipFile:
        raise HTTPException(400, "Invalid ZIP file")
    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if len(infos) > MAX_FILES:
            raise HTTPException(400, f"Too many files (max {MAX_FILES})")
        if sum(i.file_size for i in infos) > MAX_UNZIPPED_BYTES:
            raise HTTPException(400, "ZIP is too large when extracted")
        total = 0
        for info in infos:
            if info.flag_bits & 0x1:
                raise HTTPException(400, "Encrypted ZIP entries are not allowed")
            if info.file_size > 1_000_000 and info.compress_size and info.file_size / info.compress_size > MAX_RATIO:
                raise HTTPException(400, "Suspicious compression ratio (possible ZIP bomb)")
            target = (dest / info.filename).resolve()
            if dest not in target.parents:                       # Zip Slip
                raise HTTPException(400, f"Unsafe path in ZIP: {info.filename}")
            if (info.external_attr >> 16) & 0o170000 == 0o120000:  # symlink
                raise HTTPException(400, "Symlinks are not allowed in ZIP")
            if Path(info.filename).suffix.lower() not in ALLOWED_INSIDE_ZIP:
                raise HTTPException(400, f"File type not allowed: {info.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                while chunk := src.read(65536):
                    total += len(chunk)
                    if total > MAX_UNZIPPED_BYTES:               # count real bytes, not declared sizes
                        raise HTTPException(400, "ZIP is too large when extracted")
                    out.write(chunk)


async def save_upload(file: UploadFile, user_id: int, project_id: int) -> dict:
    name = Path(file.filename or "").name
    ext = Path(name).suffix.lower()
    if ext not in (".py", ".zip"):
        raise HTTPException(400, "Only .py or .zip files are allowed")

    data = await read_limited(file)
    base = project_dir(user_id, project_id)
    original_dir = base / "original"
    original_dir.mkdir(parents=True, exist_ok=True)

    stored = original_dir / name
    stored.write_bytes(data)

    src_dir = base / "src"
    src_dir.mkdir(exist_ok=True)
    if ext == ".zip":
        safe_extract(stored, src_dir)
        if not any(src_dir.rglob("*.py")):
            raise HTTPException(400, "ZIP contains no Python files")
    else:
        (src_dir / name).write_bytes(data)

    return {
        "stored_path": str(stored),
        "original_filename": name,
        "size_bytes": len(data),
        "checksum": hashlib.sha256(data).hexdigest(),
    }


def delete_project_files(user_id: int, project_id: int) -> None:
    shutil.rmtree(project_dir(user_id, project_id), ignore_errors=True)