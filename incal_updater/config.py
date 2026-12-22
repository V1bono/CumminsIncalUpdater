"""Configuration and default paths for INCAL Updater."""

from __future__ import annotations

import json
import os
import platform
from dataclasses import asdict, dataclass
from pathlib import Path

OFFICIAL_INCAL_URL = (
    "https://www.cummins.com/en-na/support/digital-products-and-services-support/incal-support"
)
INSITE_CDN_BASE = "https://insite.cummins.com/INCAL"

DEFAULT_TARGET_DIR = (
    r"C:\Intelect\INSITE\CalibrationWorkspace\intelect"
    if platform.system() == "Windows"
    else str(Path.home() / "Intelect" / "INSITE" / "CalibrationWorkspace" / "intelect")
)

DEFAULT_BACKUP_DIR = (
    r"C:\Intelect\INSITE\CalibrationWorkspace\cal.backup"
    if platform.system() == "Windows"
    else str(Path.home() / "Intelect" / "INSITE" / "CalibrationWorkspace" / "cal.backup")
)

STATE_FILENAME = ".incal_updater_state.json"

PACKAGE_TYPES = ("CNH", "Full INCAL DVD")


def get_config_path() -> Path:
    if platform.system() == "Windows":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / "INCALUpdater" / "config.json"
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "incal-updater" / "config.json"


def get_downloads_dir() -> Path:
    return Path.home() / "Downloads"


@dataclass
class AppConfig:
    target_dir: str = DEFAULT_TARGET_DIR
    backup_dir: str = DEFAULT_BACKUP_DIR
    downloads_dir: str = ""
    selected_package: str = "CNH"
    selected_disk: int = 1
    language: str = "en"
    incal_page_url: str = OFFICIAL_INCAL_URL
    cnh_direct_url: str = ""
    full_dvd_direct_url: str = ""
    warn_days_before_expiry: int = 14
    max_backups: int = 5
    flatten_single_root_folder: bool = False

    def effective_downloads_dir(self) -> Path:
        if self.downloads_dir.strip():
            return Path(self.downloads_dir.strip())
        return get_downloads_dir()

    def direct_url_for(self, package_type: str) -> str:
        if package_type == "CNH":
            return self.cnh_direct_url.strip()
        return self.full_dvd_direct_url.strip()


def load_config(path: Path | None = None) -> AppConfig:
    cfg_path = path or get_config_path()
    if not cfg_path.is_file():
        return AppConfig()
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return AppConfig()
    defaults = asdict(AppConfig())
    filtered = {k: raw[k] for k in defaults if k in raw and type(raw[k]) is type(defaults[k])}
    return AppConfig(**filtered)


def save_config(cfg: AppConfig, path: Path | None = None) -> Path:
    cfg_path = path or get_config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
    return cfg_path
