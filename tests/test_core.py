"""Unit tests for incal_updater core logic (config, checker, installer)."""

from __future__ import annotations

import datetime as dt
import http.server
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

from incal_updater.checker import (
    add_months,
    check_remote_url,
    cnh_release_url,
    discover_latest_remote_release,
    evaluate_update_status,
    expected_latest_release,
    full_dvd_release_url,
    inspect_local_folder,
    next_scheduled_release,
    parse_julian_date,
)
from incal_updater.config import AppConfig, load_config, save_config
from incal_updater.i18n import STRINGS, tr
from incal_updater.installer import (
    DownloadBlockedError,
    InstallError,
    backup_target_folder,
    download_zip,
    find_candidate_zips,
    find_esdn_prefix,
    install_zip,
    validate_zip_archive,
)


def _create_zip(path: Path, files: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return path


class _MockServerHandler(http.server.BaseHTTPRequestHandler):
    payload = b""
    status_code = 200
    last_modified = "Wed, 01 Apr 2026 12:00:00 GMT"
    content_type = "application/zip"
    reject_head = False

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        pass

    def _respond(self, send_body: bool, status_override: int | None = None) -> None:
        self.send_response(status_override or self.status_code)
        self.send_header("Content-Type", self.content_type)
        self.send_header("Content-Length", str(len(self.payload)))
        if self.last_modified:
            self.send_header("Last-Modified", self.last_modified)
        self.end_headers()
        if send_body:
            self.wfile.write(self.payload)

    def do_HEAD(self) -> None:
        if self.reject_head:
            self.send_response(405)
            self.end_headers()
            return
        self._respond(send_body=False)

    def do_GET(self) -> None:
        self._respond(send_body=True)


def _start_mock_server(
    payload: bytes,
    status_code: int = 200,
    *,
    content_type: str = "application/zip",
    reject_head: bool = False,
):
    handler = type(
        "TestHandler",
        (_MockServerHandler,),
        {
            "payload": payload,
            "status_code": status_code,
            "content_type": content_type,
            "reject_head": reject_head,
        },
    )
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}/incal.zip"


class TestChecker(unittest.TestCase):
    def test_parse_julian_date(self) -> None:
        self.assertEqual(parse_julian_date("26001"), dt.date(2026, 1, 1))
        self.assertEqual(parse_julian_date("2026060"), dt.date(2026, 3, 1))
        self.assertEqual(parse_julian_date("24366"), dt.date(2024, 12, 31))
        self.assertIsNone(parse_julian_date("26366"))  # 2026 is not a leap year
        self.assertIsNone(parse_julian_date("abc"))
        self.assertIsNone(parse_julian_date("123"))

    def test_bimonthly_schedule(self) -> None:
        self.assertEqual(expected_latest_release(dt.date(2026, 1, 15)), dt.date(2025, 12, 1))
        self.assertEqual(next_scheduled_release(dt.date(2026, 1, 15)), dt.date(2026, 2, 1))
        self.assertEqual(expected_latest_release(dt.date(2026, 12, 22)), dt.date(2026, 12, 1))
        self.assertEqual(next_scheduled_release(dt.date(2026, 12, 22)), dt.date(2027, 2, 1))

    def test_add_months_clamps_day(self) -> None:
        self.assertEqual(add_months(dt.date(2026, 1, 31), 1), dt.date(2026, 2, 28))
        self.assertEqual(add_months(dt.date(2026, 4, 15), 7), dt.date(2026, 11, 15))

    def test_evaluate_statuses(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "intelect"
            report = evaluate_update_status(target, today=dt.date(2026, 12, 22), check_remote=False)
            self.assertEqual(report.status, "missing")

            target.mkdir()
            (target / "esdninfo.dat").write_text("Name=INCAL\nDate=26335\n", encoding="utf-8")
            report_ok = evaluate_update_status(target, today=dt.date(2026, 12, 22), check_remote=False)
            self.assertEqual(report_ok.status, "up_to_date")
            self.assertEqual(report_ok.local.release_date, dt.date(2026, 12, 1))

            # April 1 release checked on Dec 22 -> past 7 months (expires Nov 1).
            (target / "esdninfo.dat").write_text("Name=INCAL\nDate=26091\n", encoding="utf-8")
            report_exp = evaluate_update_status(target, today=dt.date(2026, 12, 22), check_remote=False)
            self.assertEqual(report_exp.status, "expired")

            # June 1 release checked on Dec 22 -> expires Jan 1 (10 days left <= 14).
            (target / "esdninfo.dat").write_text("Name=INCAL\nDate=26152\n", encoding="utf-8")
            report_soon = evaluate_update_status(
                target, today=dt.date(2026, 12, 22), warn_days_before_expiry=14, check_remote=False
            )
            self.assertEqual(report_soon.status, "expiring_soon")

            # August 1 release checked on Dec 22 -> not expiring soon, newer Dec cycle expected.
            (target / "esdninfo.dat").write_text("Name=INCAL\nDate=26213\n", encoding="utf-8")
            report_upd = evaluate_update_status(target, today=dt.date(2026, 12, 22), check_remote=False)
            self.assertEqual(report_upd.status, "update_available")

            # Nov 18 mastering date for Dec cycle -> treated as up_to_date within 15-day grace window.
            (target / "esdninfo.dat").write_text("Name=INCAL\nDate=26322\n", encoding="utf-8")
            report_grace = evaluate_update_status(target, today=dt.date(2026, 12, 22), check_remote=False)
            self.assertEqual(report_grace.status, "up_to_date")

    def test_release_url_builders_and_discovery(self) -> None:
        self.assertEqual(
            cnh_release_url(dt.date(2026, 10, 1)),
            "https://insite.cummins.com/INCAL/CNH/CNH_Oct2026INCAL.zip",
        )
        self.assertEqual(
            full_dvd_release_url(dt.date(2026, 12, 1), disk=14),
            "https://insite.cummins.com/INCAL/Dec_2026_INCAL_14.zip",
        )

        # Simulate S3 returning 403 application/xml for unpublished Feb 2027 & Dec 2026 CNH,
        # and 200 application/zip for Oct 2026 CNH.
        class _DiscoveryHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args) -> None:  # noqa: A002
                pass

            def do_HEAD(self) -> None:
                if self.path.endswith("CNH_Oct2026INCAL.zip"):
                    self.send_response(200)
                    self.send_header("Content-Type", "application/zip")
                    self.send_header("Content-Length", "109334925")
                    self.send_header("Last-Modified", "Mon, 28 Sep 2026 19:03:06 GMT")
                    self.end_headers()
                else:
                    self.send_response(403)
                    self.send_header("Content-Type", "application/xml")
                    self.end_headers()

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _DiscoveryHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        host, port = server.server_address
        try:
            res = discover_latest_remote_release(
                "CNH",
                today=dt.date(2026, 12, 22),
                cdn_base=f"http://{host}:{port}/INCAL",
            )
            self.assertEqual(res.status, "ok")
            self.assertEqual(res.release_date, dt.date(2026, 10, 1))
            self.assertTrue(res.url.endswith("CNH_Oct2026INCAL.zip"))
        finally:
            server.shutdown()
            server.server_close()

    def test_remote_check_ok_and_403(self) -> None:
        server, url = _start_mock_server(b"PK\x03\x04test", status_code=200)
        try:
            res = check_remote_url(url)
            self.assertEqual(res.status, "ok")
            self.assertEqual(res.last_modified, dt.date(2026, 4, 1))
        finally:
            server.shutdown()
            server.server_close()

        server403, url403 = _start_mock_server(b"challenge", status_code=403)
        try:
            res403 = check_remote_url(url403)
            self.assertEqual(res403.status, "blocked")
            self.assertEqual(res403.http_status, 403)
        finally:
            server403.shutdown()
            server403.server_close()

        server405, url405 = _start_mock_server(b"PK\x03\x04test", status_code=200, reject_head=True)
        try:
            res405 = check_remote_url(url405)
            self.assertEqual(res405.status, "ok")
        finally:
            server405.shutdown()
            server405.server_close()

        server_html, url_html = _start_mock_server(
            b"<html>login</html>", status_code=200, content_type="text/html; charset=utf-8"
        )
        try:
            res_html = check_remote_url(url_html)
            self.assertEqual(res_html.status, "blocked")
        finally:
            server_html.shutdown()
            server_html.server_close()


class TestInstaller(unittest.TestCase):
    def test_validate_zip_rejects_zip_slip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            evil_zip = _create_zip(Path(td) / "evil.zip", {"../escape.txt": b"boom"})
            with self.assertRaises(InstallError):
                validate_zip_archive(evil_zip)

            abs_zip = _create_zip(Path(td) / "abs.zip", {"/etc/passwd": b"boom"})
            with self.assertRaises(InstallError):
                validate_zip_archive(abs_zip)

    def test_install_zip_backs_up_and_writes_state(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            target = base / "intelect"
            backup_root = base / "cal.backup"
            target.mkdir()
            (target / "old.cal").write_bytes(b"old-version")

            pkg = _create_zip(
                base / "cnh_dec2026.zip",
                {
                    "wrapper/esdninfo.dat": b"Date=26335\n",
                    "wrapper/data/engine.cal": b"new-version",
                },
            )
            result = install_zip(
                pkg,
                target,
                backup_root,
                package_type="CNH",
                flatten_single_root=True,
                max_backups=2,
            )
            self.assertEqual(result.extracted_files, 2)
            self.assertIsNotNone(result.backup_path)
            backup_path = Path(result.backup_path)  # type: ignore[arg-type]
            self.assertEqual((backup_path / "old.cal").read_bytes(), b"old-version")
            self.assertFalse((target / "old.cal").exists())
            self.assertEqual((target / "data" / "engine.cal").read_bytes(), b"new-version")

            info = inspect_local_folder(target)
            self.assertEqual(info.installed_package, "CNH")
            self.assertEqual(info.release_date, dt.date(2026, 12, 1))
            self.assertEqual(info.file_count, 2)

            # Merge mode (replace_existing=False) keeps previous files intact.
            disk2 = _create_zip(base / "disk2.zip", {"data/disk2.cal": b"d2"})
            install_zip(
                disk2,
                target,
                backup_root,
                package_type="Full INCAL DVD",
                replace_existing=False,
                max_backups=3,
            )
            self.assertEqual((target / "data" / "engine.cal").read_bytes(), b"new-version")
            self.assertEqual((target / "data" / "disk2.cal").read_bytes(), b"d2")

    def test_install_cnh_extracts_esdn_folder_directly(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            target = base / "CalibrationWorkspace" / "intelect"
            backup_root = base / "CalibrationWorkspace" / "cal.backup"
            (target / "esdn").mkdir(parents=True)
            (target / "esdn" / "old.cal").write_bytes(b"old-cnh")

            # Mirrors the exact real CNH_Oct2026INCAL.zip archive structure.
            cnh_zip = _create_zip(
                base / "CNH_Oct2026INCAL.zip",
                {
                    "CNH_Oct2026INCAL.zip/Oct2026_CNH_DVD.pdf": b"%PDF",
                    "CNH_Oct2026INCAL.zip/Oct2026_CNH_DVD_fr.pdf": b"%PDF",
                    "CNH_Oct2026INCAL.zip/intelect/esdn/esdninfo.dat": b"Date=26274\n",
                    "CNH_Oct2026INCAL.zip/intelect/esdn/data/engine.cal": b"cnh-oct2026",
                },
            )
            with zipfile.ZipFile(cnh_zip, "r") as zf:
                self.assertEqual(
                    find_esdn_prefix(zf.infolist()),
                    ("CNH_Oct2026INCAL.zip/intelect/", "esdn"),
                )

            result = install_zip(
                cnh_zip,
                target,
                backup_root,
                package_type="CNH",
                extract_esdn_only=True,
                max_backups=3,
            )
            self.assertEqual(result.extracted_files, 2)
            self.assertTrue((target / "esdn" / "esdninfo.dat").is_file())
            self.assertEqual(
                (target / "esdn" / "data" / "engine.cal").read_bytes(), b"cnh-oct2026"
            )
            self.assertFalse((target / "CNH_Oct2026INCAL.zip").exists())
            self.assertFalse((target / "intelect").exists())
            self.assertFalse((target / "Oct2026_CNH_DVD.pdf").exists())
            self.assertFalse((target / "esdn" / "old.cal").exists())
            self.assertIsNotNone(result.backup_path)
            self.assertEqual(
                (Path(result.backup_path) / "esdn" / "old.cal").read_bytes(), b"old-cnh"  # type: ignore[arg-type]
            )
            info = inspect_local_folder(target)
            self.assertEqual(info.release_date, dt.date(2026, 10, 1))

    def test_backup_pruning(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            target = base / "intelect"
            backup_root = base / "cal.backup"
            target.mkdir()
            (target / "f.cal").write_bytes(b"1")
            b1 = backup_target_folder(target, backup_root, max_backups=2)
            b2 = backup_target_folder(target, backup_root, max_backups=2)
            b3 = backup_target_folder(target, backup_root, max_backups=2)
            self.assertIsNotNone(b1)
            self.assertIsNotNone(b2)
            self.assertIsNotNone(b3)
            remaining = [p for p in backup_root.iterdir() if p.is_dir()]
            self.assertEqual(len(remaining), 2)

    def test_download_zip_and_403(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            zip_file = _create_zip(Path(td) / "src.zip", {"a.cal": b"hello"})
            data = zip_file.read_bytes()
            server, url = _start_mock_server(data, status_code=200)
            try:
                out = download_zip(url, Path(td) / "dst.zip")
                self.assertEqual(out.read_bytes(), data)
            finally:
                server.shutdown()
                server.server_close()

            server403, url403 = _start_mock_server(b"blocked", status_code=403)
            try:
                with self.assertRaises(DownloadBlockedError):
                    download_zip(url403, Path(td) / "blocked.zip")
                self.assertFalse((Path(td) / "blocked.zip").exists())
            finally:
                server403.shutdown()
                server403.server_close()

            server_html, url_html = _start_mock_server(
                b"<html>challenge</html>", status_code=200, content_type="text/html"
            )
            try:
                with self.assertRaises(DownloadBlockedError):
                    download_zip(url_html, Path(td) / "html.zip")
                self.assertFalse((Path(td) / "html.zip").exists())
            finally:
                server_html.shutdown()
                server_html.server_close()

    def test_find_candidate_zips(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            dl = Path(td)
            (dl / "random.zip").write_bytes(b"x")
            (dl / "CNH_INCAL_Dec2026.zip.crdownload").write_bytes(b"x")
            cnh = dl / "CNH_INCAL_Dec2026.zip"
            full = dl / "INCAL_Full_DVD_Dec2026.zip"
            cnh.write_bytes(b"x")
            full.write_bytes(b"x")

            cnh_first = find_candidate_zips(dl, "CNH")
            self.assertEqual(cnh_first[0], cnh)
            full_first = find_candidate_zips(dl, "Full INCAL DVD")
            self.assertEqual(full_first[0], full)


class TestConfig(unittest.TestCase):
    def test_config_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "config.json"
            original = AppConfig(
                target_dir=r"C:\Intelect\INSITE\CalibrationWorkspace\intelect",
                backup_dir=r"C:\Intelect\INSITE\CalibrationWorkspace\cal.backup",
                selected_package="Full INCAL DVD",
                selected_disk=2,
                language="ru",
                max_backups=3,
            )
            save_config(original, cfg_path)
            loaded = load_config(cfg_path)
            self.assertEqual(loaded, original)

    def test_i18n_key_parity(self) -> None:
        en_keys = set(STRINGS["en"].keys())
        ru_keys = set(STRINGS["ru"].keys())
        self.assertEqual(en_keys, ru_keys)
        self.assertIn("Очистить", tr("ru", "btn_clear_log"))
        self.assertIn("Clear", tr("en", "btn_clear_log"))

    def test_russian_and_english_core_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "missing_dir"
            rep_ru = evaluate_update_status(target, check_remote=False, lang="ru")
            rep_en = evaluate_update_status(target, check_remote=False, lang="en")
            self.assertIn("не существует", rep_ru.summary)
            self.assertIn("Ожидаемый путь", rep_ru.details[0])
            self.assertIn("does not exist", rep_en.summary)
            self.assertIn("Expected path", rep_en.details[0])

            bad_zip = Path(td) / "bad.zip"
            bad_zip.write_bytes(b"not a zip")
            with self.assertRaises(InstallError) as ctx_ru:
                validate_zip_archive(bad_zip, lang="ru")
            self.assertIn("Некорректный архив", str(ctx_ru.exception))
            with self.assertRaises(InstallError) as ctx_en:
                validate_zip_archive(bad_zip, lang="en")
            self.assertIn("Not a valid .zip", str(ctx_en.exception))


if __name__ == "__main__":
    unittest.main()
