"""Safe download, backup, validation, and extraction of INCAL/CNH .zip archives."""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import threading
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .config import STATE_FILENAME
from .i18n import tr

ProgressCallback = Callable[[str, int, int], None]
# Args: (stage_message, bytes_or_items_done, bytes_or_items_total)

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

_INCOMPLETE_SUFFIXES = (".crdownload", ".part", ".tmp", ".download")


class InstallError(RuntimeError):
    """Raised when downloading, backing up, validating, or extracting fails."""


class DownloadBlockedError(InstallError):
    """Raised when the remote server returns HTTP 403 (e.g. Cloudflare challenge)."""


class CancelledError(InstallError):
    """Raised when the user cancels an operation."""


@dataclass
class InstallResult:
    package_type: str
    source_zip: str
    target_dir: str
    backup_path: str | None
    extracted_files: int
    installed_at: str


def _is_within_directory(base: Path, candidate: Path) -> bool:
    try:
        candidate.resolve().relative_to(base.resolve())
        return True
    except ValueError:
        return False


def validate_zip_archive(zip_path: Path, *, lang: str = "en") -> list[zipfile.ZipInfo]:
    """Validate zip format, CRC integrity, and path safety against zip-slip."""
    if not zip_path.is_file():
        raise InstallError(tr(lang, "ins_zip_not_found", path=zip_path))
    if not zipfile.is_zipfile(zip_path):
        raise InstallError(tr(lang, "ins_not_valid_zip", name=zip_path.name))

    fake_root = Path("/__incal_zip_check__")
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad_member = zf.testzip()
        if bad_member is not None:
            raise InstallError(tr(lang, "ins_corrupt_member", name=bad_member))
        infos = zf.infolist()
        if not infos:
            raise InstallError(tr(lang, "ins_empty_zip"))
        for info in infos:
            normalized = info.filename.replace("\\", "/")
            if normalized.startswith("/") or (len(normalized) >= 2 and normalized[1] == ":"):
                raise InstallError(tr(lang, "ins_unsafe_abs", name=info.filename))
            target = fake_root / normalized
            if not _is_within_directory(fake_root, target):
                raise InstallError(tr(lang, "ins_unsafe_traversal", name=info.filename))
        return infos


def _detect_single_root_folder(infos: list[zipfile.ZipInfo]) -> str | None:
    """If every entry lives inside one top-level folder, return that folder name."""
    roots: set[str] = set()
    for info in infos:
        name = info.filename.replace("\\", "/").lstrip("/")
        if not name:
            continue
        parts = [p for p in name.split("/") if p]
        if not parts:
            continue
        if len(parts) == 1 and not info.is_dir():
            return None
        roots.add(parts[0])
        if len(roots) > 1:
            return None
    return next(iter(roots)) if len(roots) == 1 else None


def backup_target_folder(target_dir: Path, backup_root: Path, max_backups: int = 5) -> Path | None:
    """Move or copy current target_dir contents into backup_root/<timestamp>."""
    if not target_dir.is_dir():
        return None
    entries = list(target_dir.iterdir())
    if not entries:
        return None

    backup_root.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    dest = backup_root / stamp
    suffix = 1
    while dest.exists():
        dest = backup_root / f"{stamp}_{suffix}"
        suffix += 1

    shutil.copytree(target_dir, dest, symlinks=False)

    # Prune oldest backups beyond max_backups (if configured > 0).
    if max_backups > 0:
        existing = sorted(
            [p for p in backup_root.iterdir() if p.is_dir()],
            key=lambda p: (p.stat().st_mtime, p.name),
            reverse=True,
        )
        for old in existing[max_backups:]:
            shutil.rmtree(old, ignore_errors=True)

    return dest


def _clear_directory_contents(directory: Path) -> None:
    for item in list(directory.iterdir()):
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()


def _restore_from_backup(backup_path: Path, target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    _clear_directory_contents(target_dir)
    for item in backup_path.iterdir():
        dest = target_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dest, symlinks=False)
        else:
            shutil.copy2(item, dest)


def find_esdn_prefix(infos: list[zipfile.ZipInfo]) -> tuple[str, str] | None:
    """Locate the shallowest 'esdn' folder in a zip and return (parent_prefix, folder_name).

    Example: 'CNH_Oct2026INCAL.zip/intelect/esdn/esdninfo.dat'
      -> ('CNH_Oct2026INCAL.zip/intelect/', 'esdn')
    """
    best: tuple[int, str, str] | None = None
    for info in infos:
        normalized = info.filename.replace("\\", "/").lstrip("/")
        if not normalized:
            continue
        parts = [p for p in normalized.split("/") if p]
        if not parts:
            continue
        # Only match a directory segment named 'esdn' (either dir entry itself or parent of entry).
        search_limit = len(parts) if info.is_dir() else len(parts) - 1
        for idx in range(search_limit):
            if parts[idx].lower() == "esdn":
                parent = "/".join(parts[:idx])
                parent_prefix = f"{parent}/" if parent else ""
                candidate = (idx, parent_prefix, parts[idx])
                if best is None or candidate[0] < best[0]:
                    best = candidate
                break
    if best is None:
        return None
    return best[1], best[2]


def install_zip(
    zip_path: Path,
    target_dir: Path,
    backup_root: Path,
    *,
    package_type: str = "CNH",
    flatten_single_root: bool = False,
    extract_esdn_only: bool = False,
    replace_existing: bool = True,
    max_backups: int = 5,
    progress: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
    lang: str = "en",
) -> InstallResult:
    """Validate zip, back up existing folder to cal.backup, and extract into target_dir."""
    if progress:
        progress(tr(lang, "ins_validating", name=zip_path.name), 0, 1)
    infos = validate_zip_archive(zip_path, lang=lang)
    if cancel_event and cancel_event.is_set():
        raise CancelledError(tr(lang, "ins_cancelled"))

    backup_path: Path | None = None
    if target_dir.is_dir() and any(target_dir.iterdir()):
        if progress:
            progress(tr(lang, "ins_backing_up", path=backup_root), 0, 1)
        backup_path = backup_target_folder(target_dir, backup_root, max_backups=max_backups)
        if cancel_event and cancel_event.is_set():
            raise CancelledError(tr(lang, "ins_cancelled_after_backup"))

    esdn_match = find_esdn_prefix(infos) if extract_esdn_only else None
    esdn_full_prefix = ""
    strip_prefix = ""
    if esdn_match is not None:
        parent_prefix, esdn_name = esdn_match
        strip_prefix = parent_prefix
        esdn_full_prefix = f"{parent_prefix}{esdn_name}/"
        if progress:
            progress(
                tr(lang, "ins_esdn_detected", folder=esdn_name, dest=target_dir / esdn_name),
                0,
                1,
            )
    elif flatten_single_root:
        single_root = _detect_single_root_folder(infos)
        if single_root:
            strip_prefix = single_root + "/"

    selected_infos: list[tuple[zipfile.ZipInfo, str]] = []
    for info in infos:
        norm = info.filename.replace("\\", "/").lstrip("/")
        if esdn_full_prefix:
            if not (norm == esdn_full_prefix.rstrip("/") or norm.startswith(esdn_full_prefix)):
                continue
        rel = norm
        if strip_prefix and rel.startswith(strip_prefix):
            rel = rel[len(strip_prefix) :]
        if not rel or rel == "/":
            continue
        selected_infos.append((info, rel))

    file_count = sum(1 for info, _rel in selected_infos if not info.is_dir())
    total_files = max(file_count, 1)
    extracted = 0

    target_dir.mkdir(parents=True, exist_ok=True)
    try:
        if replace_existing:
            _clear_directory_contents(target_dir)
        with zipfile.ZipFile(zip_path, "r") as zf:
            for info, rel in selected_infos:
                if cancel_event and cancel_event.is_set():
                    raise CancelledError(tr(lang, "ins_cancelled"))
                dest = target_dir / rel
                if not _is_within_directory(target_dir, dest):
                    raise InstallError(tr(lang, "ins_unsafe_path", name=info.filename))
                if info.is_dir():
                    dest.mkdir(parents=True, exist_ok=True)
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, open(dest, "wb") as dst:
                    shutil.copyfileobj(src, dst, length=1024 * 1024)
                extracted += 1
                if progress and (extracted == 1 or extracted % 25 == 0 or extracted == total_files):
                    progress(
                        tr(lang, "ins_extracting", done=extracted, total=total_files, name=dest.name),
                        extracted,
                        total_files,
                    )

        now = dt.datetime.now()
        state = {
            "package_type": package_type,
            "source_zip": zip_path.name,
            "installed_at": now.isoformat(timespec="seconds"),
            "installed_date": now.date().isoformat(),
            "backup_path": str(backup_path) if backup_path else "",
            "extracted_files": extracted,
        }
        (target_dir / STATE_FILENAME).write_text(json.dumps(state, indent=2), encoding="utf-8")

        if progress:
            progress(tr(lang, "ins_installed", count=extracted), total_files, total_files)

        return InstallResult(
            package_type=package_type,
            source_zip=zip_path.name,
            target_dir=str(target_dir),
            backup_path=str(backup_path) if backup_path else None,
            extracted_files=extracted,
            installed_at=state["installed_at"],
        )
    except Exception:
        if replace_existing and backup_path is not None and backup_path.is_dir():
            if progress:
                progress(tr(lang, "ins_restoring"), 0, 1)
            try:
                _restore_from_backup(backup_path, target_dir)
            except OSError:
                pass
        raise


def download_zip(
    url: str,
    dest_path: Path,
    *,
    progress: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
    timeout: int = 30,
    lang: str = "en",
) -> Path:
    """Download a direct .zip URL to dest_path atomically using a .part temp file."""
    clean_url = url.strip()
    if not clean_url:
        raise InstallError(tr(lang, "ins_empty_url"))

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    part_path = dest_path.with_suffix(dest_path.suffix + ".part")

    req = urllib.request.Request(clean_url, headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content_type = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" in content_type:
                raise DownloadBlockedError(tr(lang, "ins_html_blocked"))
            cl_raw = resp.headers.get("Content-Length")
            total = int(cl_raw) if cl_raw and cl_raw.isdigit() else 0
            downloaded = 0
            last_report = 0.0
            with open(part_path, "wb") as out:
                while True:
                    if cancel_event and cancel_event.is_set():
                        raise CancelledError(tr(lang, "ins_dl_cancelled"))
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    now = time.monotonic()
                    if progress and (now - last_report >= 0.1 or (total and downloaded >= total)):
                        last_report = now
                        mb_done = downloaded / (1024 * 1024)
                        if total:
                            mb_total = total / (1024 * 1024)
                            progress(
                                tr(lang, "ins_dl_progress_total", done=mb_done, total=mb_total),
                                downloaded,
                                total,
                            )
                        else:
                            progress(tr(lang, "ins_dl_progress", done=mb_done), downloaded, 0)
    except urllib.error.HTTPError as exc:
        part_path.unlink(missing_ok=True)
        if exc.code == 403:
            raise DownloadBlockedError(tr(lang, "ins_dl_blocked_403")) from exc
        raise InstallError(tr(lang, "ins_dl_http_error", code=exc.code, reason=exc.reason)) from exc
    except CancelledError:
        part_path.unlink(missing_ok=True)
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        part_path.unlink(missing_ok=True)
        raise InstallError(tr(lang, "ins_dl_failed", err=exc)) from exc

    os.replace(part_path, dest_path)
    return dest_path


def find_candidate_zips(downloads_dir: Path, package_type: str = "") -> list[Path]:
    """Find likely INCAL / CNH .zip archives in Downloads, newest first."""
    if not downloads_dir.is_dir():
        return []
    pkg = package_type.lower()
    scored: list[tuple[int, float, Path]] = []
    for item in downloads_dir.iterdir():
        if not item.is_file():
            continue
        name_low = item.name.lower()
        if any(name_low.endswith(sfx) for sfx in _INCOMPLETE_SUFFIXES):
            continue
        if not name_low.endswith(".zip"):
            continue
        score = 0
        if "incal" in name_low:
            score += 2
        if "cummins" in name_low or "insite" in name_low or "esdn" in name_low:
            score += 1
        if "cnh" in name_low:
            score += 3 if "cnh" in pkg else 1
        if "cals" in name_low and "cnh" in pkg:
            score += 1
        if "dvd" in name_low or "full" in name_low:
            score += 2 if "full" in pkg else 1
        if score == 0:
            continue
        try:
            mtime = item.stat().st_mtime
        except OSError:
            continue
        scored.append((score, mtime, item))
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [t[2] for t in scored]
