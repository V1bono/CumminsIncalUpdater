"""Local calibration inspection, release-cycle tracking, and remote URL checks."""

from __future__ import annotations

import datetime as dt
import email.utils
import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .config import INSITE_CDN_BASE, STATE_FILENAME
from .i18n import format_month_year, tr

# Official INCAL DVD release months (bimonthly cycle) and nominal validity window.
INCAL_RELEASE_MONTHS = (2, 4, 6, 8, 10, 12)
INCAL_VALIDITY_MONTHS = 7
INCAL_BIMONTHLY_DAYS = 60
INCAL_MASTERING_GRACE_DAYS = 15

_MONTH_ABBR = {
    1: "Jan",
    2: "Feb",
    3: "Mar",
    4: "Apr",
    5: "May",
    6: "Jun",
    7: "Jul",
    8: "Aug",
    9: "Sep",
    10: "Oct",
    11: "Nov",
    12: "Dec",
}

_DATE_FIELD_RE = re.compile(r"^\s*Date\s*=\s*(\d{5,7})\s*$", re.IGNORECASE | re.MULTILINE)
_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def parse_julian_date(value: str) -> dt.date | None:
    """Parse ESDN Julian date formats like '26120' (YYDDD) or '2026120' (YYYYDDD)."""
    text = value.strip()
    if len(text) == 5 and text.isdigit():
        yy = int(text[:2])
        ddd = int(text[2:])
        year = 2000 + yy if yy < 70 else 1900 + yy
    elif len(text) == 7 and text.isdigit():
        year = int(text[:4])
        ddd = int(text[4:])
    else:
        return None
    if ddd < 1 or ddd > 366:
        return None
    try:
        candidate = dt.date(year, 1, 1) + dt.timedelta(days=ddd - 1)
    except ValueError:
        return None
    if candidate.year != year:
        return None
    return candidate


def add_months(d: dt.date, months: int) -> dt.date:
    month_index = d.month - 1 + months
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    # Clamp day to last day of target month.
    next_month = dt.date(year + (month // 12), (month % 12) + 1, 1)
    last_day = (next_month - dt.timedelta(days=1)).day
    return dt.date(year, month, min(d.day, last_day))


def expected_latest_release(today: dt.date | None = None) -> dt.date:
    """Return the start of the latest expected bimonthly INCAL release month."""
    ref = today or dt.date.today()
    candidates = [m for m in INCAL_RELEASE_MONTHS if m <= ref.month]
    if candidates:
        return dt.date(ref.year, candidates[-1], 1)
    return dt.date(ref.year - 1, INCAL_RELEASE_MONTHS[-1], 1)


def next_scheduled_release(today: dt.date | None = None) -> dt.date:
    """Return the start of the next scheduled bimonthly INCAL release month."""
    ref = today or dt.date.today()
    for m in INCAL_RELEASE_MONTHS:
        if m > ref.month:
            return dt.date(ref.year, m, 1)
    return dt.date(ref.year + 1, INCAL_RELEASE_MONTHS[0], 1)


def recent_release_dates(today: dt.date | None = None, count: int = 6) -> list[dt.date]:
    """Return candidate bimonthly release dates newest-first, starting with next cycle."""
    ref = today or dt.date.today()
    dates: list[dt.date] = [next_scheduled_release(ref)]
    cur = expected_latest_release(ref)
    for _ in range(max(1, count)):
        dates.append(cur)
        prev_idx = INCAL_RELEASE_MONTHS.index(cur.month) - 1
        if prev_idx >= 0:
            cur = dt.date(cur.year, INCAL_RELEASE_MONTHS[prev_idx], 1)
        else:
            cur = dt.date(cur.year - 1, INCAL_RELEASE_MONTHS[-1], 1)
    return dates


def cnh_release_url(release_date: dt.date, cdn_base: str = INSITE_CDN_BASE) -> str:
    """Build the official Cummins CDN URL for a CNH INCAL .zip release."""
    mon = _MONTH_ABBR[release_date.month]
    return f"{cdn_base.rstrip('/')}/CNH/CNH_{mon}{release_date.year}INCAL.zip"


def full_dvd_release_url(
    release_date: dt.date, disk: int = 1, cdn_base: str = INSITE_CDN_BASE
) -> str:
    """Build the official Cummins CDN URL for a Full INCAL DVD disk .zip."""
    mon = _MONTH_ABBR[release_date.month]
    return f"{cdn_base.rstrip('/')}/{mon}_{release_date.year}_INCAL_{disk}.zip"


@dataclass
class LocalCalInfo:
    target_dir: str
    exists: bool
    file_count: int = 0
    total_size_bytes: int = 0
    release_date: dt.date | None = None
    release_source: str = ""
    installed_package: str = ""
    installed_at: str = ""
    last_zip_name: str = ""
    last_backup_path: str = ""
    esdninfo_paths: list[str] = field(default_factory=list)


@dataclass
class RemoteCheckResult:
    url: str
    status: str  # "ok", "blocked", "not_found", "error", "not_configured"
    message: str
    http_status: int | None = None
    last_modified: dt.date | None = None
    content_length: int | None = None
    etag: str = ""
    release_date: dt.date | None = None
    package_type: str = ""
    disk: int | None = None


@dataclass
class UpdateCheckReport:
    checked_at: dt.datetime
    local: LocalCalInfo
    expected_latest: dt.date
    next_release: dt.date
    expires_on: dt.date | None
    days_until_expiry: int | None
    status: str  # "up_to_date", "update_available", "expiring_soon", "expired", "missing"
    summary: str
    details: list[str] = field(default_factory=list)
    remote: RemoteCheckResult | None = None
    package_type: str = "CNH"
    warn_days_before_expiry: int = 14
    reference_date: dt.date | None = None


def _source_label(raw_source: str, lang: str) -> str:
    if raw_source == "esdninfo.dat":
        return tr(lang, "src_esdninfo")
    if raw_source == "updater install record":
        return tr(lang, "src_install_record")
    if raw_source == "newest file modified date":
        return tr(lang, "src_newest_mtime")
    return raw_source


def _format_size_short(num_bytes: int | None) -> str:
    if not num_bytes:
        return ""
    if num_bytes < 1024**3:
        return f" ({num_bytes / (1024 * 1024):.1f} MB)"
    return f" ({num_bytes / (1024**3):.2f} GB)"


def format_remote_message(remote: RemoteCheckResult, lang: str = "en") -> str:
    if remote.status == "ok":
        if remote.release_date is not None:
            pkg = remote.package_type or "CNH"
            disk_label = (
                tr(lang, "dlg_disk_note", disk=remote.disk)
                if pkg != "CNH" and remote.disk is not None
                else ""
            )
            return tr(
                lang,
                "chk_latest_cdn",
                pkg=pkg,
                disk_label=disk_label,
                month_year=format_month_year(remote.release_date.month, remote.release_date.year, lang),
                size=_format_size_short(remote.content_length),
            )
        if remote.last_modified is not None:
            return tr(lang, "chk_remote_modified", date=remote.last_modified.isoformat())
        return tr(lang, "chk_remote_ok")
    if remote.status == "not_configured":
        return tr(lang, "chk_not_configured")
    return remote.message


def format_report_summary(report: UpdateCheckReport, lang: str = "en") -> str:
    local = report.local
    if not local.exists:
        return tr(lang, "chk_missing_dir")
    if local.file_count == 0:
        return tr(lang, "chk_empty_dir")
    days_left = report.days_until_expiry
    expected = report.expected_latest
    expected_str = format_month_year(expected.month, expected.year, lang)
    remote = report.remote
    ref = report.reference_date or report.checked_at.date()

    if report.status == "expired" and days_left is not None:
        return tr(lang, "chk_sum_expired", days=abs(days_left))
    if report.status == "update_available":
        if (
            remote is not None
            and remote.status == "ok"
            and local.release_date is not None
            and (
                (
                    remote.release_date is not None
                    and local.release_date
                    < (remote.release_date - dt.timedelta(days=INCAL_MASTERING_GRACE_DAYS))
                )
                or (
                    remote.release_date is None
                    and remote.last_modified is not None
                    and remote.last_modified > local.release_date
                )
            )
        ):
            label = (
                format_month_year(remote.release_date.month, remote.release_date.year, lang)
                if remote.release_date
                else remote.last_modified.isoformat()  # type: ignore[union-attr]
            )
            return tr(lang, "chk_sum_newer_remote", pkg=report.package_type, label=label)
        if local.release_date is not None and (ref - local.release_date).days >= INCAL_BIMONTHLY_DAYS:
            return tr(
                lang,
                "chk_sum_newer_cycle",
                expected=expected_str,
                local=format_month_year(local.release_date.month, local.release_date.year, lang),
            )
        return tr(lang, "chk_sum_maybe_newer", expected=expected_str)
    if report.status == "expiring_soon" and days_left is not None:
        if (
            local.release_date is not None
            and local.release_date < (expected - dt.timedelta(days=INCAL_MASTERING_GRACE_DAYS))
        ):
            return tr(lang, "chk_sum_expiring_update", days=days_left)
        return tr(lang, "chk_sum_expiring", days=days_left)
    return tr(lang, "chk_sum_up_to_date")


def format_report_source(report: UpdateCheckReport, lang: str = "en") -> str:
    return _source_label(report.local.release_source, lang)


def read_esdninfo_date(esdninfo_path: Path) -> dt.date | None:
    """Read-only lookup of the Julian Date= value inside an esdninfo.dat file."""
    try:
        content = esdninfo_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    match = _DATE_FIELD_RE.search(content)
    if not match:
        return None
    return parse_julian_date(match.group(1))


def read_install_state(target_dir: Path) -> dict:
    state_path = target_dir / STATE_FILENAME
    if not state_path.is_file():
        return {}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def inspect_local_folder(target_dir: Path) -> LocalCalInfo:
    """Inspect the calibration folder without modifying anything."""
    info = LocalCalInfo(target_dir=str(target_dir), exists=target_dir.is_dir())
    if not info.exists:
        return info

    state = read_install_state(target_dir)
    info.installed_package = str(state.get("package_type", ""))
    info.installed_at = str(state.get("installed_at", ""))
    info.last_zip_name = str(state.get("source_zip", ""))
    info.last_backup_path = str(state.get("backup_path", ""))

    newest_mtime: float | None = None
    esdn_dates: list[dt.date] = []

    for item in target_dir.rglob("*"):
        if not item.is_file():
            continue
        if item.name == STATE_FILENAME:
            continue
        info.file_count += 1
        try:
            st = item.stat()
            info.total_size_bytes += st.st_size
            if newest_mtime is None or st.st_mtime > newest_mtime:
                newest_mtime = st.st_mtime
        except OSError:
            continue
        if item.name.lower() == "esdninfo.dat":
            info.esdninfo_paths.append(str(item))
            parsed = read_esdninfo_date(item)
            if parsed is not None:
                esdn_dates.append(parsed)

    if esdn_dates:
        info.release_date = max(esdn_dates)
        info.release_source = "esdninfo.dat"
    elif state.get("installed_date"):
        try:
            info.release_date = dt.date.fromisoformat(str(state["installed_date"]))
            info.release_source = "updater install record"
        except ValueError:
            pass
    elif newest_mtime is not None:
        info.release_date = dt.datetime.fromtimestamp(newest_mtime).date()
        info.release_source = "newest file modified date"

    return info


def _parse_http_date(lm_raw: str | None) -> dt.date | None:
    if not lm_raw:
        return None
    try:
        return email.utils.parsedate_to_datetime(lm_raw).date()
    except (TypeError, ValueError):
        return None


def _build_ok_remote_result(url: str, resp, lang: str = "en") -> RemoteCheckResult:
    status_code = getattr(resp, "status", 200)
    content_type = (resp.headers.get("Content-Type") or "").lower()
    if "text/html" in content_type:
        return RemoteCheckResult(
            url=url,
            status="blocked",
            http_status=status_code,
            message=tr(lang, "chk_html_blocked"),
        )
    last_mod = _parse_http_date(resp.headers.get("Last-Modified"))
    cl_raw = resp.headers.get("Content-Length")
    content_len = int(cl_raw) if cl_raw and cl_raw.isdigit() else None
    etag = resp.headers.get("ETag", "").strip()
    msg = (
        tr(lang, "chk_remote_modified", date=last_mod.isoformat())
        if last_mod
        else tr(lang, "chk_remote_ok")
    )
    return RemoteCheckResult(
        url=url,
        status="ok",
        message=msg,
        http_status=status_code,
        last_modified=last_mod,
        content_length=content_len,
        etag=etag,
    )


def check_remote_url(url: str, timeout: int = 12, *, lang: str = "en") -> RemoteCheckResult:
    """Perform a standard HTTP HEAD check (with ranged GET fallback on 405)."""
    clean = url.strip()
    if not clean:
        return RemoteCheckResult(
            url="",
            status="not_configured",
            message=tr(lang, "chk_not_configured"),
        )

    req = urllib.request.Request(clean, method="HEAD", headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return _build_ok_remote_result(clean, resp, lang=lang)
    except urllib.error.HTTPError as exc:
        if exc.code == 405:
            get_req = urllib.request.Request(
                clean,
                method="GET",
                headers={"User-Agent": _USER_AGENT, "Range": "bytes=0-0"},
            )
            try:
                with urllib.request.urlopen(get_req, timeout=timeout) as resp:
                    return _build_ok_remote_result(clean, resp, lang=lang)
            except urllib.error.HTTPError as get_exc:
                exc = get_exc
            except (urllib.error.URLError, TimeoutError, OSError) as get_exc:
                return RemoteCheckResult(
                    url=clean,
                    status="error",
                    message=tr(lang, "chk_network_error", err=get_exc),
                )
        if exc.code == 404:
            return RemoteCheckResult(
                url=clean,
                status="not_found",
                http_status=404,
                message=tr(lang, "chk_not_found_404"),
            )
        if exc.code in (403, 429):
            ctype = (exc.headers.get("Content-Type") or "").lower() if exc.headers else ""
            # S3 returns HTTP 403 application/xml when a key does not exist (listing disabled).
            if exc.code == 403 and "xml" in ctype:
                return RemoteCheckResult(
                    url=clean,
                    status="not_found",
                    http_status=403,
                    message=tr(lang, "chk_not_found_s3"),
                )
            return RemoteCheckResult(
                url=clean,
                status="blocked",
                http_status=exc.code,
                message=tr(lang, "chk_http_blocked", code=exc.code),
            )
        return RemoteCheckResult(
            url=clean,
            status="error",
            http_status=exc.code,
            message=tr(lang, "chk_http_error", code=exc.code, reason=exc.reason),
        )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return RemoteCheckResult(
            url=clean,
            status="error",
            message=tr(lang, "chk_network_error", err=exc),
        )


def discover_latest_remote_release(
    package_type: str = "CNH",
    *,
    disk: int = 1,
    today: dt.date | None = None,
    count: int = 6,
    cdn_base: str = INSITE_CDN_BASE,
    timeout: int = 10,
    lang: str = "en",
) -> RemoteCheckResult:
    """Probe Cummins' direct CDN (insite.cummins.com) newest-first for the latest published .zip."""
    candidates = recent_release_dates(today=today, count=count)
    last_error: RemoteCheckResult | None = None
    for rel_date in candidates:
        if package_type == "CNH":
            url = cnh_release_url(rel_date, cdn_base=cdn_base)
        else:
            url = full_dvd_release_url(rel_date, disk=disk, cdn_base=cdn_base)
        res = check_remote_url(url, timeout=timeout, lang=lang)
        if res.status == "ok":
            res.release_date = rel_date
            res.package_type = package_type
            res.disk = None if package_type == "CNH" else disk
            res.message = format_remote_message(res, lang=lang)
            return res
        if res.status == "not_found":
            continue
        last_error = res
        if res.status == "blocked":
            return res
    if last_error is not None:
        return last_error
    return RemoteCheckResult(
        url="",
        status="not_found",
        message=tr(lang, "chk_not_found_cycles", pkg=package_type, count=count),
    )


def evaluate_update_status(
    target_dir: Path,
    *,
    package_type: str = "CNH",
    disk: int = 1,
    remote_url: str = "",
    warn_days_before_expiry: int = 14,
    today: dt.date | None = None,
    check_remote: bool = True,
    cdn_base: str = INSITE_CDN_BASE,
    lang: str = "en",
) -> UpdateCheckReport:
    """Compare local calibration files against the INCAL schedule and remote release."""
    ref = today or dt.date.today()
    now = dt.datetime.now()
    local = inspect_local_folder(target_dir)
    expected = expected_latest_release(ref)
    next_rel = next_scheduled_release(ref)

    remote: RemoteCheckResult | None = None
    if check_remote:
        if remote_url.strip():
            remote = check_remote_url(remote_url, lang=lang)
        else:
            remote = discover_latest_remote_release(
                package_type, disk=disk, today=ref, cdn_base=cdn_base, lang=lang
            )

    if remote is not None and remote.status == "ok" and remote.release_date is not None:
        expected = remote.release_date

    details: list[str] = []
    if not local.exists:
        return UpdateCheckReport(
            checked_at=now,
            local=local,
            expected_latest=expected,
            next_release=next_rel,
            expires_on=None,
            days_until_expiry=None,
            status="missing",
            summary=tr(lang, "chk_missing_dir"),
            details=[tr(lang, "chk_missing_dir_detail", path=local.target_dir)],
            remote=remote,
            package_type=package_type,
            warn_days_before_expiry=warn_days_before_expiry,
            reference_date=ref,
        )

    if local.file_count == 0:
        return UpdateCheckReport(
            checked_at=now,
            local=local,
            expected_latest=expected,
            next_release=next_rel,
            expires_on=None,
            days_until_expiry=None,
            status="missing",
            summary=tr(lang, "chk_empty_dir"),
            details=[tr(lang, "chk_empty_dir_detail", path=local.target_dir)],
            remote=remote,
            package_type=package_type,
            warn_days_before_expiry=warn_days_before_expiry,
            reference_date=ref,
        )

    expires_on: dt.date | None = None
    days_left: int | None = None
    if local.release_date is not None:
        expires_on = add_months(local.release_date, INCAL_VALIDITY_MONTHS)
        days_left = (expires_on - ref).days
        details.append(
            tr(
                lang,
                "chk_detail_local",
                date=local.release_date.isoformat(),
                source=_source_label(local.release_source, lang),
            )
        )
        details.append(
            tr(lang, "chk_detail_expiry", date=expires_on.isoformat(), days=days_left)
        )
    else:
        details.append(tr(lang, "chk_detail_unknown_date"))

    details.append(
        tr(
            lang,
            "chk_detail_cycle",
            latest=format_month_year(expected.month, expected.year, lang),
            next=format_month_year(next_rel.month, next_rel.year, lang),
        )
    )

    if remote is not None:
        details.append(tr(lang, "chk_detail_remote", msg=remote.message))
        if remote.url and remote.status == "ok":
            details.append(tr(lang, "chk_detail_url", url=remote.url))

    # Determine status.
    remote_is_newer = False
    if remote is not None and remote.status == "ok" and local.release_date is not None:
        if remote.release_date is not None:
            remote_is_newer = local.release_date < (
                remote.release_date - dt.timedelta(days=INCAL_MASTERING_GRACE_DAYS)
            )
        elif remote.last_modified is not None:
            remote_is_newer = remote.last_modified > local.release_date

    if days_left is not None and days_left < 0:
        status = "expired"
    elif remote_is_newer:
        status = "update_available"
    elif (
        local.release_date is not None
        and local.release_date < (expected - dt.timedelta(days=INCAL_MASTERING_GRACE_DAYS))
    ):
        if days_left is not None and days_left <= warn_days_before_expiry:
            status = "expiring_soon"
        else:
            status = "update_available"
    elif days_left is not None and days_left <= warn_days_before_expiry:
        status = "expiring_soon"
    else:
        status = "up_to_date"

    report = UpdateCheckReport(
        checked_at=now,
        local=local,
        expected_latest=expected,
        next_release=next_rel,
        expires_on=expires_on,
        days_until_expiry=days_left,
        status=status,
        summary="",
        details=details,
        remote=remote,
        package_type=package_type,
        warn_days_before_expiry=warn_days_before_expiry,
        reference_date=ref,
    )
    report.summary = format_report_summary(report, lang=lang)
    return report
