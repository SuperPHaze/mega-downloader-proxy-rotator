# Modal dialog shown after a Mega folder has been listed: the user ticks the
# files to download. Pure input, like PasteLinksDialog: it returns the chosen
# links and changes nothing else.
from __future__ import annotations

from collections.abc import Sequence

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.core.config import MEGA_FOLDER_MAX_FILES
from src.core.mega_links import parse_folder_job_url
from src.gui.format_helpers import fmt_bytes
from src.gui.i18n import t, tn

_URL_ROLE = Qt.ItemDataRole.UserRole
_SIZE_ROLE = Qt.ItemDataRole.UserRole + 1
# Above this many files the tree opens collapsed (first level only).
_EXPAND_ALL_MAX = 200
_MAX_REPORT_LINES = 6


def needs_picker(links: Sequence[str]) -> bool:
    """With a single file from folders there is nothing to choose."""
    return sum(1 for u in links if parse_folder_job_url(u) is not None) > 1


class FolderPickDialog(QDialog):
    """`links` may mix folder files and plain file links: only the former are
    listed, the latter are always part of `selected_links()`."""

    def __init__(
        self,
        links: Sequence[str],
        report: Sequence[str] = (),
        parent: QWidget | None = None,
        max_files: int = MEGA_FOLDER_MAX_FILES,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("folder_pick.title"))
        self.setModal(True)
        self.resize(720, 480)
        self._links = list(links)
        self._max_files = max_files
        self._file_items: list[QTreeWidgetItem] = []

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(t("folder_pick.instructions")))
        if report:
            shown = list(report[:_MAX_REPORT_LINES])
            if len(report) > len(shown):
                shown.append("…")
            report_lbl = QLabel("\n".join(shown))
            report_lbl.setTextFormat(Qt.TextFormat.PlainText)
            report_lbl.setWordWrap(True)
            report_lbl.setToolTip("\n".join(report))
            layout.addWidget(report_lbl)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(2)
        self.tree.setHeaderLabels([t("folder_pick.col_name"), t("folder_pick.col_size")])
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._fill_tree()
        layout.addWidget(self.tree, 1)

        row = QHBoxLayout()
        self.all_btn = QPushButton(t("folder_pick.select_all"))
        self.none_btn = QPushButton(t("folder_pick.select_none"))
        self.all_btn.clicked.connect(lambda: self._set_all(Qt.CheckState.Checked))
        self.none_btn.clicked.connect(lambda: self._set_all(Qt.CheckState.Unchecked))
        self.summary_lbl = QLabel()
        row.addWidget(self.all_btn)
        row.addWidget(self.none_btn)
        row.addStretch(1)
        row.addWidget(self.summary_lbl)
        layout.addLayout(row)

        buttons = QDialogButtonBox()
        buttons.addButton(t("folder_pick.cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        self.ok_btn = buttons.addButton(
            t("folder_pick.download"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.ok_btn.setProperty("primary", "true")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        # Ticking a folder emits one signal per file: recount once at the end.
        self._recount = QTimer(self)
        self._recount.setSingleShot(True)
        self._recount.setInterval(0)
        self._recount.timeout.connect(self._update_summary)
        self.tree.itemChanged.connect(lambda *_: self._recount.start())
        self._update_summary()

    def selected_links(self) -> list[str]:
        """Ticked files plus the plain links, in the original order."""
        ticked = {i.data(0, _URL_ROLE) for i in self._checked()}
        return [
            u for u in self._links if u in ticked or parse_folder_job_url(u) is None
        ]

    def _fill_tree(self) -> None:
        folders: dict[tuple[str, ...], QTreeWidgetItem] = {}
        sizes: dict[tuple[str, ...], int] = {}

        def folder_item(path: tuple[str, ...]) -> QTreeWidgetItem:
            if path not in folders:
                parent = folder_item(path[:-1]) if len(path) > 1 else self.tree
                item = QTreeWidgetItem(parent, [path[-1], ""])
                item.setFlags(
                    item.flags()
                    | Qt.ItemFlag.ItemIsUserCheckable
                    | Qt.ItemFlag.ItemIsAutoTristate
                )
                item.setCheckState(0, Qt.CheckState.Unchecked)
                folders[path] = item
            return folders[path]

        for url in self._links:
            job = parse_folder_job_url(url)
            if job is None:
                continue
            path = job.rel_path
            size = job.size or 0
            parent = folder_item(path[:-1]) if len(path) > 1 else self.tree
            item = QTreeWidgetItem(parent, [path[-1], fmt_bytes(size)])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Unchecked)
            item.setToolTip(0, "/".join(path))
            item.setData(0, _URL_ROLE, url)
            item.setData(0, _SIZE_ROLE, size)
            item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight)
            self._file_items.append(item)
            for depth in range(1, len(path)):
                sizes[path[:depth]] = sizes.get(path[:depth], 0) + size
        for path, item in folders.items():
            item.setText(1, fmt_bytes(sizes[path]))
            item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight)
        if len(self._file_items) <= _EXPAND_ALL_MAX:
            self.tree.expandAll()
        else:
            self.tree.expandToDepth(0)

    def _checked(self) -> list[QTreeWidgetItem]:
        return [
            i for i in self._file_items if i.checkState(0) == Qt.CheckState.Checked
        ]

    def _set_all(self, state: Qt.CheckState) -> None:
        for index in range(self.tree.topLevelItemCount()):
            self.tree.topLevelItem(index).setCheckState(0, state)

    def _update_summary(self) -> None:
        checked = self._checked()
        too_many = 0 < self._max_files < len(checked)
        if too_many:
            text = t("folder_pick.too_many", n=len(checked), max=self._max_files)
        else:
            size = sum(i.data(0, _SIZE_ROLE) for i in checked)
            text = tn("folder_pick.summary", len(checked), size=fmt_bytes(size))
        self.summary_lbl.setText(text)
        self.ok_btn.setEnabled(bool(checked) and not too_many)
