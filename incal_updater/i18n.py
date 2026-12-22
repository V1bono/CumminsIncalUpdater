"""English and Russian UI localization strings for INCAL Updater."""

from __future__ import annotations

SUPPORTED_LANGUAGES = ("en", "ru")

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "window_title": "Cummins INSITE INCAL Updater v{version}",
        "header_title": "Cummins INSITE — INCAL Updater",
        "header_subtitle": (
            "Check bimonthly calibration status, back up previous files to cal.backup, "
            "and install CNH or Full INCAL DVD .zip packages."
        ),
        "lang_button": "Русский (RU)",
        "section_status": "Calibration Status",
        "section_folders": "Folders",
        "section_actions": "Check & Update",
        "section_options": "Optional Direct .zip URLs & Options",
        "section_log": "Activity Log",
        "status_idle_label": "NOT CHECKED",
        "status_up_to_date_label": "UP TO DATE",
        "status_update_available_label": "UPDATE AVAILABLE",
        "status_expiring_soon_label": "EXPIRING SOON",
        "status_expired_label": "EXPIRED",
        "status_missing_label": "NOT INSTALLED",
        "status_idle_summary": "Click 'Check for Updates' to inspect your local calibration folder.",
        "lbl_local_release": "Local Release:",
        "lbl_expiry": "Est. Expiration:",
        "lbl_latest_cycle": "Latest Cycle:",
        "lbl_files_size": "Files / Size:",
        "lbl_latest_remote": "Latest Remote:",
        "lbl_last_backup": "Last Backup:",
        "lbl_target_folder": "Calibration folder:",
        "lbl_backup_folder": "Backup folder:",
        "btn_browse": "Browse…",
        "btn_open": "Open",
        "lbl_package_type": "Package type:",
        "lbl_disk": "Disk:",
        "btn_check": "Check for Updates",
        "btn_download": "Download & Install Latest",
        "btn_open_site": "Open INCAL Support Page",
        "btn_install_zip": "Install from .zip…",
        "btn_find_downloads": "Find in Downloads",
        "btn_watch_downloads": "Watch Downloads",
        "btn_stop_watching": "Stop Watching",
        "lbl_cnh_url": "CNH direct .zip URL:",
        "lbl_full_url": "Full DVD direct .zip URL:",
        "chk_flatten": "Strip single wrapper folder inside .zip when extracting",
        "chk_merge": "Merge into folder (keep existing files for multi-disk Full INCAL DVD)",
        "lbl_keep_backups": "Keep backups:",
        "lbl_warn_days": "Warn days:",
        "btn_cancel": "Cancel",
        "btn_clear_log": "Clear Output",
        "progress_ready": "Ready.",
        "progress_checking": "Checking local folder and Cummins CDN…",
        "progress_check_done": "Check complete.",
        "progress_discovering": "Finding latest release on insite.cummins.com…",
        "progress_discover_failed": "Could not locate direct download.",
        "progress_blocked": "Direct download blocked — use browser.",
        "progress_cancelled": "Cancelled.",
        "progress_failed": "Failed — see activity log.",
        "progress_done": "Done — {count} files installed.",
        "val_unknown": "Unknown",
        "val_missing_folder": "Folder missing",
        "val_none_recorded": "None recorded yet",
        "val_days_left": "{days} days left",
        "val_next_cycle": "{latest} (next: {next})",
        "val_files_size": "{count} files / {size}",
        "val_no_backup": "No previous files to back up.",
        "dlg_folder_missing_title": "Folder not found",
        "dlg_folder_missing_msg": "Folder does not exist yet:\n{path}",
        "dlg_browse_target": "Select INSITE Calibration Folder",
        "dlg_browse_backup": "Select Backup Folder (cal.backup)",
        "dlg_pick_zip_title": "Select {pkg} .zip Archive",
        "dlg_zip_filter": "ZIP archives",
        "dlg_all_files": "All files",
        "dlg_no_zip_title": "No matching .zip found",
        "dlg_no_zip_msg": (
            "No INCAL/CNH .zip files were found in:\n{dir}\n\n"
            "Use 'Install from .zip…' to select any file manually."
        ),
        "dlg_dl_dir_missing_title": "Downloads folder missing",
        "dlg_dl_dir_missing_msg": "Folder not found:\n{dir}",
        "dlg_discover_failed_title": "Could Not Find Direct Release",
        "dlg_discover_failed_msg": (
            "{msg}\n\nOpen the Cummins INCAL Support page in your browser instead?"
        ),
        "dlg_confirm_dl_title": "Confirm Download & Install",
        "dlg_confirm_dl_msg": (
            "Package: {pkg}{disk_note}\n"
            "Size: {size}\n"
            "Source: {url}\n\n"
            "{action}\n\n"
            "Target: {target}\n\n"
            "Proceed?"
        ),
        "dlg_action_replace": "Previous files will be backed up to:\n{backup}\nand replaced.",
        "dlg_action_merge": "Files will be MERGED into the target folder (existing files kept).",
        "dlg_confirm_zip_title": "Confirm Calibration Update",
        "dlg_confirm_zip_msg": (
            "Package type: {pkg}\n"
            "Archive: {name} ({size})\n\n"
            "{action}\n\n"
            "Proceed?"
        ),
        "dlg_zip_action_replace": (
            "Previous files will be backed up to:\n{backup}\n\n"
            "New files will be extracted to:\n{target}"
        ),
        "dlg_zip_action_merge": (
            "Existing files will be kept (merge mode) and new files extracted to:\n{target}"
        ),
        "dlg_success_title": "Update Complete",
        "dlg_success_msg": (
            "Installed {count} files ({pkg}).\n\nTarget: {target}\nBackup: {backup}"
        ),
        "dlg_blocked_title": "Browser Download Required",
        "dlg_blocked_msg": "{msg}\n\nOpen the Cummins INCAL Support page now?",
        "dlg_error_title": "Update Failed",
        "dlg_disk_note": " (Disk {disk})",
        "dlg_unknown_size": "unknown size",
        "log_ready": "Ready. Default folder set to your configured calibration workspace.",
        "log_opened_site": "Opened INCAL support page in browser: {url}",
        "log_cancel_requested": "Cancellation requested…",
        "log_checking": "Checking calibration status for {pkg}{disk_note} in {target}",
        "log_status": "Status: {summary}",
        "log_discovering": "Looking up latest published {pkg} release on Cummins CDN…",
        "log_discover_failed": "DISCOVER FAILED: {msg}",
        "log_start_download": "Starting download for {pkg}{disk_note}: {url}",
        "log_no_zip_found": "No INCAL/CNH .zip found in {dir}.",
        "log_installing": "Installing {name} ({pkg}) → {target}",
        "log_success": "SUCCESS: Installed {count} files from {name}. Backup: {backup}",
        "log_blocked": "BLOCKED: {msg}",
        "log_cancelled": "CANCELLED: {msg}",
        "log_error": "ERROR: {msg}",
        "log_watch_started": "Watching {dir} for newly downloaded INCAL/CNH .zip files…",
        "log_watch_stopped": "Stopped watching Downloads folder.",
        "log_watch_detected": "Detected new archive in Downloads: {name}",
        "log_lang_switched": "Language switched to English.",
        # Checker / remote output
        "src_esdninfo": "esdninfo.dat",
        "src_install_record": "updater install record",
        "src_newest_mtime": "newest file modified date",
        "chk_not_configured": "No direct .zip URL configured for this package.",
        "chk_html_blocked": (
            "Server returned an HTML page instead of a .zip file "
            "(likely a sign-in or browser check). Open the official page in your browser."
        ),
        "chk_remote_ok": "Direct download reachable.",
        "chk_remote_modified": "Remote file last modified {date}.",
        "chk_not_found_404": "File not found on server (HTTP 404).",
        "chk_not_found_s3": "Release file not published at this URL yet (HTTP 403 XML).",
        "chk_http_blocked": (
            "Server returned HTTP {code} (browser check/access restriction). "
            "Open the official page in your browser to download the .zip."
        ),
        "chk_http_error": "HTTP error {code}: {reason}",
        "chk_network_error": "Network error: {err}",
        "chk_latest_cdn": "Latest {pkg}{disk_label} on Cummins CDN: {month_year}{size}",
        "chk_not_found_cycles": "Could not find a published {pkg} release in the last {count} cycles.",
        "chk_missing_dir": "Target calibration folder does not exist yet.",
        "chk_missing_dir_detail": "Expected path: {path}",
        "chk_empty_dir": "Target calibration folder is empty.",
        "chk_empty_dir_detail": "No calibration files found in {path}",
        "chk_detail_local": "Local release date: {date} ({source})",
        "chk_detail_expiry": "Estimated 7-month validity ends: {date} ({days} days left)",
        "chk_detail_unknown_date": "Could not determine release date from folder contents.",
        "chk_detail_cycle": "Latest scheduled bimonthly cycle: {latest} (next: {next})",
        "chk_detail_remote": "Remote check: {msg}",
        "chk_detail_url": "Direct download URL: {url}",
        "chk_sum_expired": "Calibration files appear EXPIRED ({days} days past 7-month window).",
        "chk_sum_newer_remote": "Newer {pkg} package available ({label}).",
        "chk_sum_expiring_update": "Calibration files expire soon ({days} days left) — update recommended.",
        "chk_sum_newer_cycle": "Newer bimonthly release expected ({expected}). Local set is from {local}.",
        "chk_sum_maybe_newer": "A newer bimonthly cycle ({expected}) may be available.",
        "chk_sum_expiring": "Calibration files expire soon ({days} days left).",
        "chk_sum_up_to_date": "Calibration files appear up to date for the current bimonthly cycle.",
        # Installer / download output
        "ins_zip_not_found": "Zip file not found: {path}",
        "ins_not_valid_zip": "Not a valid .zip archive: {name}",
        "ins_corrupt_member": "Corrupted file inside zip archive: {name}",
        "ins_empty_zip": "The .zip archive is empty.",
        "ins_unsafe_abs": "Unsafe absolute path in zip archive: {name}",
        "ins_unsafe_traversal": "Unsafe path traversal entry in zip archive: {name}",
        "ins_unsafe_path": "Unsafe path in archive: {name}",
        "ins_validating": "Validating {name}…",
        "ins_esdn_detected": "Found '{folder}' folder in archive — installing to {dest}",
        "ins_cancelled": "Installation cancelled.",
        "ins_cancelled_after_backup": "Installation cancelled after backup (existing files untouched).",
        "ins_backing_up": "Backing up previous version to {path}…",
        "ins_extracting": "Extracting {done}/{total}: {name}",
        "ins_installed": "Installed {count} files successfully.",
        "ins_restoring": "Error occurred — restoring previous calibration files from backup…",
        "ins_empty_url": "Download URL is empty.",
        "ins_html_blocked": (
            "Server returned an HTML page instead of a .zip archive "
            "(likely a sign-in or browser check). Use 'Open INCAL Support Page' "
            "to download in your browser, then install the .zip."
        ),
        "ins_dl_cancelled": "Download cancelled.",
        "ins_dl_progress_total": "Downloading: {done:.1f} / {total:.1f} MB",
        "ins_dl_progress": "Downloading: {done:.1f} MB",
        "ins_dl_blocked_403": (
            "Direct download was blocked by HTTP 403 (browser check/Cloudflare). "
            "Use 'Open INCAL Support Page' to download in your browser, then install the .zip."
        ),
        "ins_dl_http_error": "HTTP error {code}: {reason}",
        "ins_dl_failed": "Download failed: {err}",
    },
    "ru": {
        "window_title": "Cummins INSITE INCAL Updater v{version}",
        "header_title": "Cummins INSITE — Обновление INCAL",
        "header_subtitle": (
            "Проверка статуса калибровок (цикл 2 мес.), резервная копия в cal.backup "
            "и установка пакетов CNH или Full INCAL DVD (.zip)."
        ),
        "lang_button": "English (EN)",
        "section_status": "Статус калибровок",
        "section_folders": "Папки",
        "section_actions": "Проверка и обновление",
        "section_options": "Прямые ссылки .zip и параметры",
        "section_log": "Журнал событий",
        "status_idle_label": "НЕ ПРОВЕРЕНО",
        "status_up_to_date_label": "АКТУАЛЬНО",
        "status_update_available_label": "ЕСТЬ ОБНОВЛЕНИЕ",
        "status_expiring_soon_label": "СКОРО ИСТЕКАЕТ",
        "status_expired_label": "ИСТЁК СРОК",
        "status_missing_label": "НЕ УСТАНОВЛЕНО",
        "status_idle_summary": "Нажмите «Проверить обновления» для проверки локальной папки.",
        "lbl_local_release": "Локальный релиз:",
        "lbl_expiry": "Срок действия:",
        "lbl_latest_cycle": "Актуальный цикл:",
        "lbl_files_size": "Файлы / Размер:",
        "lbl_latest_remote": "На сервере:",
        "lbl_last_backup": "Последняя копия:",
        "lbl_target_folder": "Папка калибровок:",
        "lbl_backup_folder": "Папка резервных копий:",
        "btn_browse": "Обзор…",
        "btn_open": "Открыть",
        "lbl_package_type": "Тип пакета:",
        "lbl_disk": "Диск:",
        "btn_check": "Проверить обновления",
        "btn_download": "Скачать и установить",
        "btn_open_site": "Открыть сайт INCAL",
        "btn_install_zip": "Установить из .zip…",
        "btn_find_downloads": "Найти в Загрузках",
        "btn_watch_downloads": "Следить за Загрузками",
        "btn_stop_watching": "Остановить слежение",
        "lbl_cnh_url": "Прямой URL CNH .zip:",
        "lbl_full_url": "Прямой URL Full DVD .zip:",
        "chk_flatten": "Убрать одну корневую папку внутри .zip при распаковке",
        "chk_merge": "Объединить с папкой (сохранить файлы для многодискового Full INCAL DVD)",
        "lbl_keep_backups": "Хранить копий:",
        "lbl_warn_days": "Предупр. (дн.):",
        "btn_cancel": "Отмена",
        "btn_clear_log": "Очистить вывод",
        "progress_ready": "Готово.",
        "progress_checking": "Проверка локальной папки и CDN Cummins…",
        "progress_check_done": "Проверка завершена.",
        "progress_discovering": "Поиск последнего релиза на insite.cummins.com…",
        "progress_discover_failed": "Не удалось найти прямую ссылку.",
        "progress_blocked": "Прямая загрузка заблокирована — используйте браузер.",
        "progress_cancelled": "Отменено.",
        "progress_failed": "Ошибка — см. журнал событий.",
        "progress_done": "Готово — установлено файлов: {count}.",
        "val_unknown": "Неизвестно",
        "val_missing_folder": "Папка отсутствует",
        "val_none_recorded": "Пока не создавалась",
        "val_days_left": "осталось {days} дн.",
        "val_next_cycle": "{latest} (след.: {next})",
        "val_files_size": "{count} ф. / {size}",
        "val_no_backup": "Предыдущих файлов для копирования нет.",
        "dlg_folder_missing_title": "Папка не найдена",
        "dlg_folder_missing_msg": "Папка пока не существует:\n{path}",
        "dlg_browse_target": "Выберите папку калибровок INSITE",
        "dlg_browse_backup": "Выберите папку резервных копий (cal.backup)",
        "dlg_pick_zip_title": "Выберите архив .zip ({pkg})",
        "dlg_zip_filter": "Архивы ZIP",
        "dlg_all_files": "Все файлы",
        "dlg_no_zip_title": "Подходящий .zip не найден",
        "dlg_no_zip_msg": (
            "Файлы INCAL/CNH .zip не найдены в папке:\n{dir}\n\n"
            "Нажмите «Установить из .zip…», чтобы выбрать файл вручную."
        ),
        "dlg_dl_dir_missing_title": "Папка Загрузок не найдена",
        "dlg_dl_dir_missing_msg": "Папка не найдена:\n{dir}",
        "dlg_discover_failed_title": "Не удалось найти релиз",
        "dlg_discover_failed_msg": (
            "{msg}\n\nОткрыть страницу поддержки Cummins INCAL в браузере?"
        ),
        "dlg_confirm_dl_title": "Подтверждение загрузки и установки",
        "dlg_confirm_dl_msg": (
            "Пакет: {pkg}{disk_note}\n"
            "Размер: {size}\n"
            "Источник: {url}\n\n"
            "{action}\n\n"
            "Целевая папка: {target}\n\n"
            "Продолжить?"
        ),
        "dlg_action_replace": (
            "Предыдущие файлы будут скопированы в:\n{backup}\nи заменены."
        ),
        "dlg_action_merge": (
            "Файлы будут ОБЪЕДИНЕНЫ с целевой папкой (существующие файлы сохранятся)."
        ),
        "dlg_confirm_zip_title": "Подтверждение обновления калибровок",
        "dlg_confirm_zip_msg": (
            "Тип пакета: {pkg}\n"
            "Архив: {name} ({size})\n\n"
            "{action}\n\n"
            "Продолжить?"
        ),
        "dlg_zip_action_replace": (
            "Предыдущие файлы будут скопированы в:\n{backup}\n\n"
            "Новые файлы будут распакованы в:\n{target}"
        ),
        "dlg_zip_action_merge": (
            "Существующие файлы сохранятся (режим объединения), новые распакуются в:\n{target}"
        ),
        "dlg_success_title": "Обновление завершено",
        "dlg_success_msg": (
            "Установлено файлов: {count} ({pkg}).\n\nПапка: {target}\nКопия: {backup}"
        ),
        "dlg_blocked_title": "Требуется загрузка через браузер",
        "dlg_blocked_msg": "{msg}\n\nОткрыть страницу поддержки Cummins INCAL сейчас?",
        "dlg_error_title": "Ошибка обновления",
        "dlg_disk_note": " (Диск {disk})",
        "dlg_unknown_size": "размер неизвестен",
        "log_ready": "Готово. Папка по умолчанию задана для вашего рабочего каталога калибровок.",
        "log_opened_site": "Открыта страница поддержки INCAL в браузере: {url}",
        "log_cancel_requested": "Запрошена отмена…",
        "log_checking": "Проверка статуса калибровок для {pkg}{disk_note} в {target}",
        "log_status": "Статус: {summary}",
        "log_discovering": "Поиск последнего опубликованного релиза {pkg} на CDN Cummins…",
        "log_discover_failed": "ОШИБКА ПОИСКА: {msg}",
        "log_start_download": "Запуск загрузки для {pkg}{disk_note}: {url}",
        "log_no_zip_found": "Файлы INCAL/CNH .zip не найдены в {dir}.",
        "log_installing": "Установка {name} ({pkg}) → {target}",
        "log_success": "УСПЕХ: установлено файлов {count} из {name}. Копия: {backup}",
        "log_blocked": "ЗАБЛОКИРОВАНО: {msg}",
        "log_cancelled": "ОТМЕНЕНО: {msg}",
        "log_error": "ОШИБКА: {msg}",
        "log_watch_started": "Слежение за новыми файлами INCAL/CNH .zip в {dir}…",
        "log_watch_stopped": "Слежение за папкой Загрузок остановлено.",
        "log_watch_detected": "Обнаружен новый архив в Загрузках: {name}",
        "log_lang_switched": "Язык интерфейса переключён на русский.",
        # Checker / remote output
        "src_esdninfo": "esdninfo.dat",
        "src_install_record": "запись установщика",
        "src_newest_mtime": "дата изменения новейшего файла",
        "chk_not_configured": "Прямой URL .zip для этого пакета не указан.",
        "chk_html_blocked": (
            "Сервер вернул HTML-страницу вместо файла .zip "
            "(вероятно, требуется вход или проверка браузера). Откройте официальную страницу в браузере."
        ),
        "chk_remote_ok": "Прямая ссылка доступна.",
        "chk_remote_modified": "Файл на сервере изменён {date}.",
        "chk_not_found_404": "Файл не найден на сервере (HTTP 404).",
        "chk_not_found_s3": "Релиз по этой ссылке ещё не опубликован (HTTP 403 XML).",
        "chk_http_blocked": (
            "Сервер вернул HTTP {code} (проверка браузера / ограничение доступа). "
            "Откройте официальную страницу в браузере, чтобы скачать .zip."
        ),
        "chk_http_error": "Ошибка HTTP {code}: {reason}",
        "chk_network_error": "Ошибка сети: {err}",
        "chk_latest_cdn": "Последний {pkg}{disk_label} на CDN Cummins: {month_year}{size}",
        "chk_not_found_cycles": "Не удалось найти опубликованный релиз {pkg} за последние циклы ({count}).",
        "chk_missing_dir": "Целевая папка калибровок пока не существует.",
        "chk_missing_dir_detail": "Ожидаемый путь: {path}",
        "chk_empty_dir": "Целевая папка калибровок пуста.",
        "chk_empty_dir_detail": "Файлы калибровок не найдены в {path}",
        "chk_detail_local": "Локальная дата релиза: {date} ({source})",
        "chk_detail_expiry": "Примерный конец 7-мес. срока действия: {date} (осталось {days} дн.)",
        "chk_detail_unknown_date": "Не удалось определить дату релиза по содержимому папки.",
        "chk_detail_cycle": "Актуальный 2-мес. цикл: {latest} (следующий: {next})",
        "chk_detail_remote": "Проверка сервера: {msg}",
        "chk_detail_url": "Прямая ссылка для скачивания: {url}",
        "chk_sum_expired": "Срок действия калибровок ИСТЁК ({days} дн. сверх 7-мес. окна).",
        "chk_sum_newer_remote": "Доступен более новый пакет {pkg} ({label}).",
        "chk_sum_expiring_update": "Срок действия калибровок скоро истекает (осталось {days} дн.) — рекомендуется обновление.",
        "chk_sum_newer_cycle": "Ожидается более новый 2-мес. релиз ({expected}). Локальный набор от {local}.",
        "chk_sum_maybe_newer": "Возможно, доступен более новый 2-мес. цикл ({expected}).",
        "chk_sum_expiring": "Срок действия калибровок скоро истекает (осталось {days} дн.).",
        "chk_sum_up_to_date": "Файлы калибровок актуальны для текущего 2-мес. цикла.",
        # Installer / download output
        "ins_zip_not_found": "Файл .zip не найден: {path}",
        "ins_not_valid_zip": "Некорректный архив .zip: {name}",
        "ins_corrupt_member": "Повреждённый файл внутри архива .zip: {name}",
        "ins_empty_zip": "Архив .zip пуст.",
        "ins_unsafe_abs": "Небезопасный абсолютный путь в архиве .zip: {name}",
        "ins_unsafe_traversal": "Небезопасный выход за пределы папки в архиве .zip: {name}",
        "ins_unsafe_path": "Небезопасный путь в архиве: {name}",
        "ins_validating": "Проверка {name}…",
        "ins_esdn_detected": "В архиве найдена папка '{folder}' — установка в {dest}",
        "ins_cancelled": "Установка отменена.",
        "ins_cancelled_after_backup": "Установка отменена после создания копии (текущие файлы не изменены).",
        "ins_backing_up": "Создание резервной копии в {path}…",
        "ins_extracting": "Распаковка {done}/{total}: {name}",
        "ins_installed": "Успешно установлено файлов: {count}.",
        "ins_restoring": "Произошла ошибка — восстановление предыдущих калибровок из копии…",
        "ins_empty_url": "URL для скачивания пуст.",
        "ins_html_blocked": (
            "Сервер вернул HTML-страницу вместо архива .zip "
            "(вероятно, требуется вход или проверка браузера). Нажмите «Открыть сайт INCAL», "
            "скачайте файл в браузере и установите .zip."
        ),
        "ins_dl_cancelled": "Загрузка отменена.",
        "ins_dl_progress_total": "Скачивание: {done:.1f} / {total:.1f} МБ",
        "ins_dl_progress": "Скачивание: {done:.1f} МБ",
        "ins_dl_blocked_403": (
            "Прямая загрузка заблокирована HTTP 403 (проверка браузера / Cloudflare). "
            "Нажмите «Открыть сайт INCAL», скачайте файл в браузере и установите .zip."
        ),
        "ins_dl_http_error": "Ошибка HTTP {code}: {reason}",
        "ins_dl_failed": "Ошибка скачивания: {err}",
    },
}


_MONTH_NAMES = {
    "en": (
        "",
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ),
    "ru": (
        "",
        "Январь",
        "Февраль",
        "Март",
        "Апрель",
        "Май",
        "Июнь",
        "Июль",
        "Август",
        "Сентябрь",
        "Октябрь",
        "Ноябрь",
        "Декабрь",
    ),
}


def format_month_year(month: int, year: int, lang: str = "en") -> str:
    names = _MONTH_NAMES.get(lang, _MONTH_NAMES["en"])
    if 1 <= month <= 12:
        return f"{names[month]} {year}"
    return f"{month:02d}/{year}"


def tr(lang: str, key: str, **kwargs: object) -> str:
    table = STRINGS.get(lang, STRINGS["en"])
    template = table.get(key, STRINGS["en"].get(key, key))
    return template.format(**kwargs) if kwargs else template
