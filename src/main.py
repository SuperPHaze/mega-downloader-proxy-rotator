# Entry point: avvia QApplication e mostra la MainWindow.
from __future__ import annotations

import logging
import sys

from PyQt6.QtGui import QFont, QFontDatabase
from PyQt6.QtWidgets import QApplication

from src.core import diagnostics
from src.core.config import APP_VERSION
from src.core.icon_loader import build_app_icon
from src.core.logging_setup import (
    install_qt_message_handler,
    log_unhandled_main_exception,
    setup_logging,
)
from src.gui.i18n import TR
from src.gui.main_window import MainWindow


def _set_windows_app_user_model_id() -> None:
    # Senza un AppUserModelID esplicito, Windows mostra nella taskbar l'icona
    # generica di Python invece di quella dell'app (le finestre vengono
    # raggruppate sotto il processo host, non sotto l'identita' dell'app).
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "megaproxydownloader.app"
        )
    except Exception:
        pass


def _setup_linux_desktop(app: QApplication) -> None:
    # Must match the name of the .desktop file written by install.sh: it is how
    # GNOME/KDE tie the window to its launcher icon (on Wayland, the only way).
    if not sys.platform.startswith("linux"):
        return
    app.setApplicationName("mdpr")
    app.setApplicationDisplayName("Mega Proxy Downloader")
    app.setDesktopFileName("mdpr")
    # The widgets ask for the Windows fonts by name. Where those are missing,
    # name an installed replacement so that Consolas stays monospaced.
    installed = set(QFontDatabase.families())
    for wanted, candidates in {
        "Segoe UI": ("Inter", "Ubuntu", "Noto Sans", "Cantarell", "DejaVu Sans"),
        "Consolas": (
            "Ubuntu Mono", "Noto Sans Mono", "DejaVu Sans Mono", "Liberation Mono",
        ),
    }.items():
        found = [name for name in candidates if name in installed]
        if wanted not in installed and found:
            QFont.insertSubstitutions(wanted, found)


def main() -> int:
    log_file = setup_logging()
    log = logging.getLogger("main")
    log.info("Avvio applicazione. Log: %s", log_file)
    diagnostics.log_session_start(APP_VERSION)

    # Hook globale: cattura eccezioni non gestite e le scrive nel log. Con
    # l'avvio silenzioso (pythonw) non c'e' console dove guardare, quindi il
    # traceback va anche in crash.log, accanto ai crash nativi: e' cio' che
    # legge tools/report.py.
    def excepthook(exc_type, exc_value, exc_tb):
        log.critical("Eccezione non gestita", exc_info=(exc_type, exc_value, exc_tb))
        log_unhandled_main_exception(exc_type, exc_value, exc_tb)
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = excepthook

    # Messaggi interni di Qt (warning/critical/fatal) sul logger Python:
    # PRIMA di creare la QApplication, cosi' anche eventuali warning di
    # inizializzazione finiscono in app.log invece che solo su console.
    install_qt_message_handler()

    _set_windows_app_user_model_id()

    app = QApplication(sys.argv)
    _setup_linux_desktop(app)
    # Con l'icona nell'area di notifica la finestra puo' essere NASCOSTA senza
    # che l'applicazione debba morire: senza questa riga, nascondere l'unica
    # finestra fa terminare il processo (e' il default di Qt). Effetto
    # collaterale da tenere a mente: da qui in poi l'uscita non e' piu'
    # automatica — la X e la voce «Esci» dell'icona passano entrambe da
    # `MainWindow.closeEvent`, che chiude l'applicazione esplicitamente.
    app.setQuitOnLastWindowClosed(False)
    icon = build_app_icon()
    app.setWindowIcon(icon)

    # Lingua dell'interfaccia PRIMA di costruire la finestra: i pannelli leggono
    # i testi alla costruzione, quindi l'app deve gia' partire nella lingua
    # giusta (dopo la QApplication, che serve a installare il .qm di Qt).
    TR.initialize()

    window = MainWindow()
    window.setWindowIcon(icon)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
