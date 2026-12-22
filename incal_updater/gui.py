"""Tkinter desktop GUI for Cummins INSITE INCAL Updater (stdlib only)."""

from __future__ import annotations

import datetime as dt
import os
import platform
import subprocess
import tempfile
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from . import __version__
from .checker import (
    UpdateCheckReport,
    discover_latest_remote_release,
    evaluate_update_status,
    format_remote_message,
    format_report_source,
    format_report_summary,
)
from .config import AppConfig, PACKAGE_TYPES, load_config, save_config
from .i18n import SUPPORTED_LANGUAGES, format_month_year, tr
from .installer import (
    CancelledError,
    DownloadBlockedError,
    InstallError,
    InstallResult,
    download_zip,
    find_candidate_zips,
    install_zip,
)

STATUS_PALETTE = {
    "up_to_date": ("#e8f5e9", "#1b5e20", "status_up_to_date_label"),
    "update_available": ("#e3f2fd", "#0d47a1", "status_update_available_label"),
    "expiring_soon": ("#fff8e1", "#e65100", "status_expiring_soon_label"),
    "expired": ("#ffebee", "#b71c1c", "status_expired_label"),
    "missing": ("#f5f5f5", "#424242", "status_missing_label"),
    "idle": ("#f5f5f5", "#424242", "status_idle_label"),
}


def _format_size(num_bytes: int) -> str:
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{num_bytes} B"


class IncalUpdaterApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.cfg: AppConfig = load_config()
        self.lang: str = self.cfg.language if self.cfg.language in SUPPORTED_LANGUAGES else "en"

        self.root.geometry("880x840")
        self.root.minsize(520, 360)

        self.busy = False
        self.cancel_event = threading.Event()
        self.watch_active = False
        self.watch_seen: set[Path] = set()
        self.last_discovered_url: str = ""
        self.last_discovered_pkg: str = ""
        self.last_discovered_disk: int = 1
        self.last_discovered_size: int | None = None
        self.last_report: UpdateCheckReport | None = None
        self.current_status_key: str = "idle"
        self.progress_key: str | None = "progress_ready"

        # Tkinter variables
        self.target_var = tk.StringVar(value=self.cfg.target_dir)
        self.backup_var = tk.StringVar(value=self.cfg.backup_dir)
        self.package_var = tk.StringVar(value=self.cfg.selected_package)
        self.disk_var = tk.IntVar(value=max(1, min(14, self.cfg.selected_disk)))
        self.merge_var = tk.BooleanVar(value=False)
        self.cnh_url_var = tk.StringVar(value=self.cfg.cnh_direct_url)
        self.full_url_var = tk.StringVar(value=self.cfg.full_dvd_direct_url)
        self.flatten_var = tk.BooleanVar(value=self.cfg.flatten_single_root_folder)
        self.max_backups_var = tk.IntVar(value=self.cfg.max_backups)
        self.warn_days_var = tk.IntVar(value=self.cfg.warn_days_before_expiry)
        self.progress_var = tk.DoubleVar(value=0.0)
        self.progress_text_var = tk.StringVar(value=self._t("progress_ready"))

        self.local_release_var = tk.StringVar(value="—")
        self.expiry_var = tk.StringVar(value="—")
        self.expected_cycle_var = tk.StringVar(value="—")
        self.files_info_var = tk.StringVar(value="—")
        self.remote_info_var = tk.StringVar(value="—")
        self.last_backup_var = tk.StringVar(value="—")
        self.status_summary_var = tk.StringVar(value=self._t("status_idle_summary"))

        self._i18n_widgets: list[tuple[tk.Widget, str]] = []

        self._setup_style()
        self._build_ui()
        self._apply_language()
        self._log(self._t("log_ready"))
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _t(self, key: str, **kwargs: object) -> str:
        return tr(self.lang, key, **kwargs)

    def _reg(self, widget: tk.Widget, key: str) -> tk.Widget:
        self._i18n_widgets.append((widget, key))
        return widget

    def _setup_style(self) -> None:
        style = ttk.Style(self.root)
        available = style.theme_names()
        for preferred in ("vista", "xpnative", "clam"):
            if preferred in available:
                style.theme_use(preferred)
                break
        style.configure("Header.TLabel", font=("Segoe UI", 14, "bold"))
        style.configure("SubHeader.TLabel", font=("Segoe UI", 9))
        style.configure("Section.TLabelframe.Label", font=("Segoe UI", 10, "bold"))
        style.configure("Key.TLabel", font=("Segoe UI", 9, "bold"))
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"))

    def _build_ui(self) -> None:
        style = ttk.Style(self.root)
        bg_color = style.lookup("TFrame", "background") or "#f0f0f0"

        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=1)

        self.scroll_canvas = tk.Canvas(
            self.root, bg=bg_color, highlightthickness=0, borderwidth=0
        )
        self.scroll_canvas.grid(row=0, column=0, sticky=tk.NSEW)

        self.v_scroll = ttk.Scrollbar(
            self.root, orient=tk.VERTICAL, command=self.scroll_canvas.yview
        )
        self.v_scroll.grid(row=0, column=1, sticky=tk.NS)
        self.h_scroll = ttk.Scrollbar(
            self.root, orient=tk.HORIZONTAL, command=self.scroll_canvas.xview
        )
        self.h_scroll.grid(row=1, column=0, sticky=tk.EW)

        self.scroll_canvas.configure(
            yscrollcommand=self.v_scroll.set,
            xscrollcommand=self.h_scroll.set,
        )
        self._v_visible = True
        self._h_visible = True

        outer = ttk.Frame(self.scroll_canvas, padding=10)
        self._outer_frame = outer
        self._canvas_window = self.scroll_canvas.create_window(
            (0, 0), window=outer, anchor=tk.NW
        )

        outer.bind("<Configure>", lambda _e: self._update_scroll_region())
        self.scroll_canvas.bind("<Configure>", lambda _e: self._update_scroll_region())
        self.root.bind_all("<MouseWheel>", self._on_mousewheel, add="+")
        self.root.bind_all("<Button-4>", self._on_mousewheel, add="+")
        self.root.bind_all("<Button-5>", self._on_mousewheel, add="+")

        # Header + language toggle button
        header = ttk.Frame(outer)
        header.pack(fill=tk.X, pady=(0, 6))
        header_left = ttk.Frame(header)
        header_left.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self._reg(
            ttk.Label(header_left, style="Header.TLabel"), "header_title"
        ).pack(anchor=tk.W)
        self._reg(
            ttk.Label(header_left, style="SubHeader.TLabel", wraplength=700),
            "header_subtitle",
        ).pack(anchor=tk.W, pady=(2, 0))

        self.lang_btn = ttk.Button(
            header,
            text=self._t("lang_button"),
            command=self._toggle_language,
            width=15,
        )
        self.lang_btn.pack(side=tk.RIGHT, anchor=tk.N, padx=(8, 0))

        # Status card
        status_frame = self._reg(
            ttk.LabelFrame(outer, style="Section.TLabelframe", padding=8),
            "section_status",
        )
        status_frame.pack(fill=tk.X, pady=(0, 6))

        banner = tk.Frame(status_frame, bg=STATUS_PALETTE["idle"][0], padx=10, pady=6)
        banner.pack(fill=tk.X, pady=(0, 6))
        self.status_banner = banner

        self.status_badge = tk.Label(
            banner,
            text=self._t(STATUS_PALETTE["idle"][2]),
            bg=STATUS_PALETTE["idle"][0],
            fg=STATUS_PALETTE["idle"][1],
            font=("Segoe UI", 10, "bold"),
        )
        self.status_badge.pack(side=tk.LEFT)

        self.status_summary = tk.Label(
            banner,
            textvariable=self.status_summary_var,
            bg=STATUS_PALETTE["idle"][0],
            fg=STATUS_PALETTE["idle"][1],
            font=("Segoe UI", 9),
            anchor=tk.W,
            justify=tk.LEFT,
        )
        self.status_summary.pack(side=tk.LEFT, padx=(12, 0), fill=tk.X, expand=True)

        info_grid = ttk.Frame(status_frame)
        info_grid.pack(fill=tk.X)
        info_grid.columnconfigure(1, weight=1)
        info_grid.columnconfigure(3, weight=1)

        rows = [
            ("lbl_local_release", self.local_release_var, "lbl_expiry", self.expiry_var),
            ("lbl_latest_cycle", self.expected_cycle_var, "lbl_files_size", self.files_info_var),
            ("lbl_latest_remote", self.remote_info_var, None, None),
            ("lbl_last_backup", self.last_backup_var, None, None),
        ]
        for r_idx, (k1, v1, k2, v2) in enumerate(rows):
            self._reg(ttk.Label(info_grid, style="Key.TLabel"), k1).grid(
                row=r_idx, column=0, sticky=tk.W, padx=(0, 6), pady=2
            )
            ttk.Label(info_grid, textvariable=v1).grid(
                row=r_idx, column=1, columnspan=(3 if v2 is None else 1), sticky=tk.W, pady=2
            )
            if k2 is not None and v2 is not None:
                self._reg(ttk.Label(info_grid, style="Key.TLabel"), k2).grid(
                    row=r_idx, column=2, sticky=tk.W, padx=(16, 6), pady=2
                )
                ttk.Label(info_grid, textvariable=v2).grid(
                    row=r_idx, column=3, sticky=tk.W, pady=2
                )

        # Paths frame
        paths_frame = self._reg(
            ttk.LabelFrame(outer, style="Section.TLabelframe", padding=8),
            "section_folders",
        )
        paths_frame.pack(fill=tk.X, pady=(0, 6))
        paths_frame.columnconfigure(1, weight=1)

        self._reg(ttk.Label(paths_frame), "lbl_target_folder").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 8), pady=3
        )
        ttk.Entry(paths_frame, textvariable=self.target_var).grid(
            row=0, column=1, sticky=tk.EW, pady=3
        )
        self._reg(
            ttk.Button(paths_frame, command=self._browse_target, width=11), "btn_browse"
        ).grid(row=0, column=2, padx=(6, 0), pady=3)
        self._reg(
            ttk.Button(
                paths_frame,
                command=lambda: self._open_folder_in_os(Path(self.target_var.get().strip())),
                width=9,
            ),
            "btn_open",
        ).grid(row=0, column=3, padx=(4, 0), pady=3)

        self._reg(ttk.Label(paths_frame), "lbl_backup_folder").grid(
            row=1, column=0, sticky=tk.W, padx=(0, 8), pady=3
        )
        ttk.Entry(paths_frame, textvariable=self.backup_var).grid(
            row=1, column=1, sticky=tk.EW, pady=3
        )
        self._reg(
            ttk.Button(paths_frame, command=self._browse_backup, width=11), "btn_browse"
        ).grid(row=1, column=2, padx=(6, 0), pady=3)
        self._reg(
            ttk.Button(
                paths_frame,
                command=lambda: self._open_folder_in_os(Path(self.backup_var.get().strip())),
                width=9,
            ),
            "btn_open",
        ).grid(row=1, column=3, padx=(4, 0), pady=3)

        # Actions frame
        actions_frame = self._reg(
            ttk.LabelFrame(outer, style="Section.TLabelframe", padding=8),
            "section_actions",
        )
        actions_frame.pack(fill=tk.X, pady=(0, 6))

        pkg_row = ttk.Frame(actions_frame)
        pkg_row.pack(fill=tk.X, pady=(0, 8))
        self._reg(ttk.Label(pkg_row, style="Key.TLabel"), "lbl_package_type").pack(
            side=tk.LEFT, padx=(0, 10)
        )
        for pkg in PACKAGE_TYPES:
            ttk.Radiobutton(
                pkg_row,
                text=pkg,
                value=pkg,
                variable=self.package_var,
                command=self._on_package_changed,
            ).pack(side=tk.LEFT, padx=(0, 14))

        self._reg(ttk.Label(pkg_row), "lbl_disk").pack(side=tk.LEFT, padx=(4, 4))
        self.disk_spin = ttk.Spinbox(
            pkg_row, from_=1, to=14, width=4, textvariable=self.disk_var
        )
        self.disk_spin.pack(side=tk.LEFT, padx=(0, 10))
        self._on_package_changed()

        self.check_btn = self._reg(
            ttk.Button(pkg_row, style="Accent.TButton", command=self._start_check),
            "btn_check",
        )
        self.check_btn.pack(side=tk.RIGHT)

        btn_row = ttk.Frame(actions_frame)
        btn_row.pack(fill=tk.X, pady=(0, 4))

        self.download_btn = self._reg(
            ttk.Button(btn_row, command=self._start_download_and_install), "btn_download"
        )
        self.download_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.open_site_btn = self._reg(
            ttk.Button(btn_row, command=self._open_support_page), "btn_open_site"
        )
        self.open_site_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.install_zip_btn = self._reg(
            ttk.Button(btn_row, command=self._pick_and_install_zip), "btn_install_zip"
        )
        self.install_zip_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.find_dl_btn = self._reg(
            ttk.Button(btn_row, command=self._find_in_downloads), "btn_find_downloads"
        )
        self.find_dl_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.watch_btn = ttk.Button(btn_row, command=self._toggle_watch_downloads)
        self.watch_btn.pack(side=tk.LEFT)

        # Direct URLs & options
        opts_frame = self._reg(
            ttk.LabelFrame(outer, style="Section.TLabelframe", padding=8),
            "section_options",
        )
        opts_frame.pack(fill=tk.X, pady=(0, 6))
        opts_frame.columnconfigure(1, weight=1)

        self._reg(ttk.Label(opts_frame), "lbl_cnh_url").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 8), pady=2
        )
        ttk.Entry(opts_frame, textvariable=self.cnh_url_var).grid(
            row=0, column=1, columnspan=3, sticky=tk.EW, pady=2
        )

        self._reg(ttk.Label(opts_frame), "lbl_full_url").grid(
            row=1, column=0, sticky=tk.W, padx=(0, 8), pady=2
        )
        ttk.Entry(opts_frame, textvariable=self.full_url_var).grid(
            row=1, column=1, columnspan=3, sticky=tk.EW, pady=2
        )

        self._reg(
            ttk.Checkbutton(opts_frame, variable=self.flatten_var), "chk_flatten"
        ).grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=(6, 0))

        self._reg(
            ttk.Checkbutton(opts_frame, variable=self.merge_var), "chk_merge"
        ).grid(row=3, column=0, columnspan=4, sticky=tk.W, pady=(4, 0))

        mini_opts = ttk.Frame(opts_frame)
        mini_opts.grid(row=2, column=2, columnspan=2, sticky=tk.E, pady=(6, 0))
        self._reg(ttk.Label(mini_opts), "lbl_keep_backups").pack(side=tk.LEFT)
        ttk.Spinbox(mini_opts, from_=1, to=30, width=4, textvariable=self.max_backups_var).pack(
            side=tk.LEFT, padx=(4, 12)
        )
        self._reg(ttk.Label(mini_opts), "lbl_warn_days").pack(side=tk.LEFT)
        ttk.Spinbox(mini_opts, from_=1, to=90, width=4, textvariable=self.warn_days_var).pack(
            side=tk.LEFT, padx=(4, 0)
        )

        # Progress bar
        prog_frame = ttk.Frame(outer)
        prog_frame.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(prog_frame, textvariable=self.progress_text_var).pack(anchor=tk.W)
        prog_bar_row = ttk.Frame(prog_frame)
        prog_bar_row.pack(fill=tk.X, pady=(2, 0))
        self.progress_bar = ttk.Progressbar(
            prog_bar_row, variable=self.progress_var, maximum=100.0
        )
        self.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.cancel_btn = self._reg(
            ttk.Button(prog_bar_row, command=self._cancel_operation, state=tk.DISABLED),
            "btn_cancel",
        )
        self.cancel_btn.pack(side=tk.LEFT, padx=(8, 0))

        # Log panel with Clear Output button
        log_frame = self._reg(
            ttk.LabelFrame(outer, style="Section.TLabelframe", padding=6),
            "section_log",
        )
        log_frame.pack(fill=tk.BOTH, expand=True)

        log_toolbar = ttk.Frame(log_frame)
        log_toolbar.pack(fill=tk.X, pady=(0, 4))
        self.clear_log_btn = self._reg(
            ttk.Button(log_toolbar, command=self._clear_log), "btn_clear_log"
        )
        self.clear_log_btn.pack(side=tk.RIGHT)

        self.log_text = scrolledtext.ScrolledText(
            log_frame, height=7, wrap=tk.WORD, state=tk.DISABLED, font=("Consolas", 9)
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

    # --- Scrolling ---

    def _update_scroll_region(self) -> None:
        outer = self._outer_frame
        canvas = self.scroll_canvas
        cw = canvas.winfo_width()
        ch = canvas.winfo_height()
        if cw <= 1 or ch <= 1:
            return
        req_w = outer.winfo_reqwidth()
        req_h = outer.winfo_reqheight()

        need_v = req_h > ch
        need_h = req_w > cw
        if need_v != self._v_visible:
            self._v_visible = need_v
            if need_v:
                self.v_scroll.grid()
            else:
                self.v_scroll.grid_remove()
        if need_h != self._h_visible:
            self._h_visible = need_h
            if need_h:
                self.h_scroll.grid()
            else:
                self.h_scroll.grid_remove()

        target_w = max(req_w, cw)
        target_h = max(req_h, ch)
        canvas.itemconfigure(self._canvas_window, width=target_w, height=target_h)
        canvas.configure(scrollregion=(0, 0, target_w, target_h))

    def _is_inside_log(self, widget: tk.Misc | None) -> bool:
        cur = widget
        while cur is not None:
            if cur is self.log_text:
                return True
            cur = getattr(cur, "master", None)
        return False

    def _on_mousewheel(self, event: tk.Event) -> None:
        if not self._v_visible:
            return
        if self._is_inside_log(event.widget):
            return
        if getattr(event, "num", None) == 4:
            self.scroll_canvas.yview_scroll(-1, "units")
        elif getattr(event, "num", None) == 5:
            self.scroll_canvas.yview_scroll(1, "units")
        elif getattr(event, "delta", 0):
            step = int(-event.delta / 120)
            if step == 0:
                step = -1 if event.delta > 0 else 1
            self.scroll_canvas.yview_scroll(step, "units")

    # --- Localization ---

    def _toggle_language(self) -> None:
        self.lang = "ru" if self.lang == "en" else "en"
        self._sync_config()
        self._apply_language()
        self._log(self._t("log_lang_switched"))

    def _apply_language(self) -> None:
        self.root.title(self._t("window_title", version=__version__))
        for widget, key in self._i18n_widgets:
            widget.configure(text=self._t(key))
        self.lang_btn.configure(text=self._t("lang_button"))
        self.watch_btn.configure(
            text=self._t("btn_stop_watching" if self.watch_active else "btn_watch_downloads")
        )
        if self.progress_key:
            self.progress_text_var.set(self._t(self.progress_key))
        if self.last_report is not None:
            self._render_report(self.last_report)
        else:
            self._set_status_style(self.current_status_key, self._t("status_idle_summary"))
        self.root.after_idle(self._update_scroll_region)

    # --- Helpers ---

    def _open_folder_in_os(self, path: Path) -> None:
        if not path.exists():
            messagebox.showinfo(
                self._t("dlg_folder_missing_title"),
                self._t("dlg_folder_missing_msg", path=path),
            )
            return
        if platform.system() == "Windows":
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif platform.system() == "Darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])

    def _on_package_changed(self) -> None:
        is_full = self.package_var.get() == "Full INCAL DVD"
        self.disk_spin.configure(state=(tk.NORMAL if is_full else tk.DISABLED))

    def _safe_disk(self) -> int:
        try:
            return max(1, min(14, int(self.disk_var.get())))
        except (ValueError, tk.TclError):
            return 1

    def _sync_config(self) -> AppConfig:
        self.cfg.target_dir = self.target_var.get().strip()
        self.cfg.backup_dir = self.backup_var.get().strip()
        self.cfg.selected_package = self.package_var.get()
        self.cfg.selected_disk = self._safe_disk()
        self.cfg.language = self.lang
        self.cfg.cnh_direct_url = self.cnh_url_var.get().strip()
        self.cfg.full_dvd_direct_url = self.full_url_var.get().strip()
        self.cfg.flatten_single_root_folder = bool(self.flatten_var.get())
        try:
            self.cfg.max_backups = max(1, int(self.max_backups_var.get()))
        except (ValueError, tk.TclError):
            self.cfg.max_backups = 5
        try:
            self.cfg.warn_days_before_expiry = max(1, int(self.warn_days_var.get()))
        except (ValueError, tk.TclError):
            self.cfg.warn_days_before_expiry = 14
        save_config(self.cfg)
        return self.cfg

    def _log(self, message: str) -> None:
        stamp = dt.datetime.now().strftime("%H:%M:%S")
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{stamp}] {message}\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _clear_log(self) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _set_status_style(self, key: str, summary: str) -> None:
        self.current_status_key = key if key in STATUS_PALETTE else "idle"
        bg, fg, label_key = STATUS_PALETTE[self.current_status_key]
        self.status_banner.configure(bg=bg)
        self.status_badge.configure(text=self._t(label_key), bg=bg, fg=fg)
        self.status_summary.configure(bg=bg, fg=fg)
        self.status_summary_var.set(summary)

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        state = tk.DISABLED if busy else tk.NORMAL
        for btn in (
            self.check_btn,
            self.download_btn,
            self.install_zip_btn,
            self.find_dl_btn,
        ):
            btn.configure(state=state)
        self.cancel_btn.configure(state=(tk.NORMAL if busy else tk.DISABLED))

    def _update_progress(
        self, text: str, done: int, total: int, *, key: str | None = None
    ) -> None:
        def apply() -> None:
            self.progress_key = key
            self.progress_text_var.set(text)
            if total > 0:
                self.progress_bar.configure(mode="determinate")
                self.progress_var.set(min(100.0, (done / total) * 100.0))
            else:
                self.progress_bar.configure(mode="determinate")
                self.progress_var.set(0.0)

        self.root.after(0, apply)

    # --- Browse & open ---

    def _browse_target(self) -> None:
        chosen = filedialog.askdirectory(title=self._t("dlg_browse_target"))
        if chosen:
            self.target_var.set(chosen)
            self._sync_config()

    def _browse_backup(self) -> None:
        chosen = filedialog.askdirectory(title=self._t("dlg_browse_backup"))
        if chosen:
            self.backup_var.set(chosen)
            self._sync_config()

    def _open_support_page(self) -> None:
        cfg = self._sync_config()
        webbrowser.open(cfg.incal_page_url)
        self._log(self._t("log_opened_site", url=cfg.incal_page_url))

    def _cancel_operation(self) -> None:
        if self.busy:
            self.cancel_event.set()
            self._log(self._t("log_cancel_requested"))

    # --- Check updates ---

    def _start_check(self) -> None:
        if self.busy:
            return
        cfg = self._sync_config()
        pkg = cfg.selected_package
        disk = cfg.selected_disk
        target = Path(cfg.target_dir)
        remote_url = cfg.direct_url_for(pkg)

        self.cancel_event.clear()
        self._set_busy(True)
        self._update_progress(self._t("progress_checking"), 0, 1, key="progress_checking")
        disk_note = self._t("dlg_disk_note", disk=disk) if pkg != "CNH" else ""
        self._log(self._t("log_checking", pkg=pkg, disk_note=disk_note, target=target))

        lang = self.lang

        def worker() -> None:
            report = evaluate_update_status(
                target,
                package_type=pkg,
                disk=disk,
                remote_url=remote_url,
                warn_days_before_expiry=cfg.warn_days_before_expiry,
                check_remote=True,
                lang=lang,
            )
            self.root.after(0, lambda r=report: self._on_check_done(r))

        threading.Thread(target=worker, daemon=True).start()

    def _render_report(self, report: UpdateCheckReport) -> None:
        summary = format_report_summary(report, lang=self.lang)
        self._set_status_style(report.status, summary)
        local = report.local
        if local.release_date:
            src_label = format_report_source(report, lang=self.lang)
            self.local_release_var.set(f"{local.release_date.isoformat()} ({src_label})")
        else:
            self.local_release_var.set(self._t("val_unknown"))

        if report.expires_on is not None and report.days_until_expiry is not None:
            days_txt = self._t("val_days_left", days=report.days_until_expiry)
            self.expiry_var.set(f"{report.expires_on.isoformat()} ({days_txt})")
        else:
            self.expiry_var.set("—")

        self.expected_cycle_var.set(
            self._t(
                "val_next_cycle",
                latest=format_month_year(
                    report.expected_latest.month, report.expected_latest.year, self.lang
                ),
                next=format_month_year(
                    report.next_release.month, report.next_release.year, self.lang
                ),
            )
        )
        self.files_info_var.set(
            self._t(
                "val_files_size",
                count=local.file_count,
                size=_format_size(local.total_size_bytes),
            )
            if local.exists
            else self._t("val_missing_folder")
        )
        if report.remote is not None:
            self.remote_info_var.set(format_remote_message(report.remote, lang=self.lang))
        else:
            self.remote_info_var.set("—")
        self.last_backup_var.set(local.last_backup_path or self._t("val_none_recorded"))

    def _on_check_done(self, report: UpdateCheckReport) -> None:
        self.last_report = report
        self._set_busy(False)
        self._update_progress(self._t("progress_check_done"), 1, 1, key="progress_check_done")
        if report.remote is not None and report.remote.status == "ok" and report.remote.url:
            self.last_discovered_url = report.remote.url
            self.last_discovered_pkg = self.cfg.selected_package
            self.last_discovered_disk = self.cfg.selected_disk
            self.last_discovered_size = report.remote.content_length
        self._render_report(report)

        self._log(self._t("log_status", summary=report.summary))
        for line in report.details:
            self._log(f"  • {line}")

    # --- Download & install ---

    def _start_download_and_install(self) -> None:
        if self.busy:
            return
        cfg = self._sync_config()
        pkg = cfg.selected_package
        disk = cfg.selected_disk
        override_url = cfg.direct_url_for(pkg)

        if override_url:
            self._confirm_and_download_url(override_url, pkg, disk, None)
            return

        if (
            self.last_discovered_url
            and self.last_discovered_pkg == pkg
            and self.last_discovered_disk == disk
        ):
            self._confirm_and_download_url(
                self.last_discovered_url, pkg, disk, self.last_discovered_size
            )
            return

        self.cancel_event.clear()
        self._set_busy(True)
        self._update_progress(self._t("progress_discovering"), 0, 1, key="progress_discovering")
        self._log(self._t("log_discovering", pkg=pkg))

        lang = self.lang

        def discover_worker() -> None:
            res = discover_latest_remote_release(pkg, disk=disk, lang=lang)
            self.root.after(0, lambda r=res: self._on_discovery_for_download(r, pkg, disk))

        threading.Thread(target=discover_worker, daemon=True).start()

    def _on_discovery_for_download(self, res, pkg: str, disk: int) -> None:
        self._set_busy(False)
        if res.status != "ok" or not res.url:
            self._update_progress(
                self._t("progress_discover_failed"), 0, 1, key="progress_discover_failed"
            )
            self._log(self._t("log_discover_failed", msg=res.message))
            if messagebox.askyesno(
                self._t("dlg_discover_failed_title"),
                self._t("dlg_discover_failed_msg", msg=res.message),
            ):
                self._open_support_page()
            return
        self.last_discovered_url = res.url
        self.last_discovered_pkg = pkg
        self.last_discovered_disk = disk
        self.last_discovered_size = res.content_length
        self.remote_info_var.set(res.message)
        self._confirm_and_download_url(res.url, pkg, disk, res.content_length)

    def _confirm_and_download_url(
        self, url: str, pkg: str, disk: int, size_bytes: int | None
    ) -> None:
        cfg = self._sync_config()
        target = Path(cfg.target_dir)
        backup = Path(cfg.backup_dir)
        replace_existing = not bool(self.merge_var.get())
        size_note = _format_size(size_bytes) if size_bytes else self._t("dlg_unknown_size")
        disk_note = self._t("dlg_disk_note", disk=disk) if pkg != "CNH" else ""
        action_note = (
            self._t("dlg_action_replace", backup=backup)
            if replace_existing
            else self._t("dlg_action_merge")
        )
        if not messagebox.askyesno(
            self._t("dlg_confirm_dl_title"),
            self._t(
                "dlg_confirm_dl_msg",
                pkg=pkg,
                disk_note=disk_note,
                size=size_note,
                url=url,
                action=action_note,
                target=target,
            ),
        ):
            return

        self.cancel_event.clear()
        self._set_busy(True)
        self._log(self._t("log_start_download", pkg=pkg, disk_note=disk_note, url=url))

        lang = self.lang

        def worker() -> None:
            temp_dir = Path(tempfile.gettempdir()) / "incal_updater"
            temp_dir.mkdir(parents=True, exist_ok=True)
            filename = f"{pkg.lower().replace(' ', '_')}_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
            dest_zip = temp_dir / filename
            try:
                download_zip(
                    url,
                    dest_zip,
                    progress=self._update_progress,
                    cancel_event=self.cancel_event,
                    lang=lang,
                )
                result = install_zip(
                    dest_zip,
                    target,
                    backup,
                    package_type=pkg,
                    flatten_single_root=cfg.flatten_single_root_folder,
                    extract_esdn_only=(pkg == "CNH"),
                    replace_existing=replace_existing,
                    max_backups=cfg.max_backups,
                    progress=self._update_progress,
                    cancel_event=self.cancel_event,
                    lang=lang,
                )
                self.root.after(0, lambda res=result: self._on_install_success(res))
            except DownloadBlockedError as exc:
                msg = str(exc)
                self.root.after(0, lambda m=msg: self._on_download_blocked(m))
            except CancelledError as exc:
                msg = str(exc)
                self.root.after(0, lambda m=msg: self._on_install_cancelled(m))
            except InstallError as exc:
                msg = str(exc)
                self.root.after(0, lambda m=msg: self._on_install_error(m))
            finally:
                dest_zip.unlink(missing_ok=True)

        threading.Thread(target=worker, daemon=True).start()

    def _pick_and_install_zip(self) -> None:
        if self.busy:
            return
        cfg = self._sync_config()
        initial_dir = str(cfg.effective_downloads_dir())
        chosen = filedialog.askopenfilename(
            title=self._t("dlg_pick_zip_title", pkg=cfg.selected_package),
            initialdir=initial_dir if Path(initial_dir).is_dir() else None,
            filetypes=[
                (self._t("dlg_zip_filter"), "*.zip"),
                (self._t("dlg_all_files"), "*.*"),
            ],
        )
        if not chosen:
            return
        self._confirm_and_install_zip(Path(chosen))

    def _find_in_downloads(self) -> None:
        if self.busy:
            return
        cfg = self._sync_config()
        dl_dir = cfg.effective_downloads_dir()
        candidates = find_candidate_zips(dl_dir, cfg.selected_package)
        if not candidates:
            messagebox.showinfo(
                self._t("dlg_no_zip_title"),
                self._t("dlg_no_zip_msg", dir=dl_dir),
            )
            self._log(self._t("log_no_zip_found", dir=dl_dir))
            return
        self._confirm_and_install_zip(candidates[0])

    def _confirm_and_install_zip(self, zip_path: Path) -> None:
        cfg = self._sync_config()
        pkg = cfg.selected_package
        target = Path(cfg.target_dir)
        backup = Path(cfg.backup_dir)

        replace_existing = not bool(self.merge_var.get())
        action_line = (
            self._t("dlg_zip_action_replace", backup=backup, target=target)
            if replace_existing
            else self._t("dlg_zip_action_merge", target=target)
        )
        size_str = (
            _format_size(zip_path.stat().st_size)
            if zip_path.is_file()
            else self._t("dlg_unknown_size")
        )
        confirmed = messagebox.askyesno(
            self._t("dlg_confirm_zip_title"),
            self._t(
                "dlg_confirm_zip_msg",
                pkg=pkg,
                name=zip_path.name,
                size=size_str,
                action=action_line,
            ),
        )
        if not confirmed:
            return

        self.cancel_event.clear()
        self._set_busy(True)
        self._log(self._t("log_installing", name=zip_path.name, pkg=pkg, target=target))

        lang = self.lang

        def worker() -> None:
            try:
                result = install_zip(
                    zip_path,
                    target,
                    backup,
                    package_type=pkg,
                    flatten_single_root=cfg.flatten_single_root_folder,
                    extract_esdn_only=(pkg == "CNH"),
                    replace_existing=replace_existing,
                    max_backups=cfg.max_backups,
                    progress=self._update_progress,
                    cancel_event=self.cancel_event,
                    lang=lang,
                )
                self.root.after(0, lambda res=result: self._on_install_success(res))
            except CancelledError as exc:
                msg = str(exc)
                self.root.after(0, lambda m=msg: self._on_install_cancelled(m))
            except InstallError as exc:
                msg = str(exc)
                self.root.after(0, lambda m=msg: self._on_install_error(m))

        threading.Thread(target=worker, daemon=True).start()

    def _on_install_success(self, result: InstallResult) -> None:
        self._set_busy(False)
        self._update_progress(
            self._t("progress_done", count=result.extracted_files), 1, 1, key=None
        )
        backup_msg = result.backup_path or self._t("val_no_backup")
        self._log(
            self._t(
                "log_success",
                count=result.extracted_files,
                name=result.source_zip,
                backup=backup_msg,
            )
        )
        messagebox.showinfo(
            self._t("dlg_success_title"),
            self._t(
                "dlg_success_msg",
                count=result.extracted_files,
                pkg=result.package_type,
                target=result.target_dir,
                backup=backup_msg,
            ),
        )
        self._start_check()

    def _on_download_blocked(self, message: str) -> None:
        self._set_busy(False)
        self._update_progress(self._t("progress_blocked"), 0, 1, key="progress_blocked")
        self._log(self._t("log_blocked", msg=message))
        if messagebox.askyesno(
            self._t("dlg_blocked_title"),
            self._t("dlg_blocked_msg", msg=message),
        ):
            self._open_support_page()

    def _on_install_cancelled(self, message: str) -> None:
        self._set_busy(False)
        self._update_progress(self._t("progress_cancelled"), 0, 1, key="progress_cancelled")
        self._log(self._t("log_cancelled", msg=message))

    def _on_install_error(self, message: str) -> None:
        self._set_busy(False)
        self._update_progress(self._t("progress_failed"), 0, 1, key="progress_failed")
        self._log(self._t("log_error", msg=message))
        messagebox.showerror(self._t("dlg_error_title"), message)

    # --- Downloads folder watcher ---

    def _toggle_watch_downloads(self) -> None:
        if self.watch_active:
            self.watch_active = False
            self.watch_btn.configure(text=self._t("btn_watch_downloads"))
            self._log(self._t("log_watch_stopped"))
            return
        cfg = self._sync_config()
        dl_dir = cfg.effective_downloads_dir()
        if not dl_dir.is_dir():
            messagebox.showinfo(
                self._t("dlg_dl_dir_missing_title"),
                self._t("dlg_dl_dir_missing_msg", dir=dl_dir),
            )
            return
        self.watch_seen = set(find_candidate_zips(dl_dir, cfg.selected_package))
        self.watch_active = True
        self.watch_btn.configure(text=self._t("btn_stop_watching"))
        self._log(self._t("log_watch_started", dir=dl_dir))
        self._poll_downloads()

    def _poll_downloads(self) -> None:
        if not self.watch_active:
            return
        if not self.busy:
            dl_dir = self.cfg.effective_downloads_dir()
            current = find_candidate_zips(dl_dir, self.package_var.get())
            for candidate in current:
                if candidate not in self.watch_seen:
                    self.watch_seen.add(candidate)
                    self._log(self._t("log_watch_detected", name=candidate.name))
                    self.root.deiconify()
                    self.root.lift()
                    self._confirm_and_install_zip(candidate)
                    break
        self.root.after(3000, self._poll_downloads)

    def _on_close(self) -> None:
        self.watch_active = False
        self.cancel_event.set()
        self._sync_config()
        self.root.destroy()


def run_app() -> None:
    root = tk.Tk()
    IncalUpdaterApp(root)
    root.mainloop()
