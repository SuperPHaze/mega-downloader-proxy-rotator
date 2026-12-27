import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QDialog

from src.core.mega_links import build_folder_job_url
from src.gui import main_window as mw
from src.gui.folder_pick_dialog import FolderPickDialog, needs_picker

PLAIN = "https://mega.nz/file/ABC#KEY"


def _job(node, *path, size=1000):
    return build_folder_job_url("FOLD", node, "S2V5", path, size)


A = _job("N1", "Top", "Sub", "a.bin")
B = _job("N2", "Top", "Sub", "b.bin")
C = _job("N3", "Top", "c.bin")


@pytest.fixture(scope="module", autouse=True)
def app():
    yield QApplication.instance() or QApplication([])


def _tick(dlg, name, state=Qt.CheckState.Checked):
    [item] = dlg.tree.findItems(
        name, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive
    )
    item.setCheckState(0, state)
    QApplication.processEvents()


def test_picker_only_when_there_is_a_choice():
    assert not needs_picker([PLAIN, A])
    assert not needs_picker([PLAIN, PLAIN])
    assert needs_picker([A, B])


def test_one_file_can_be_picked_and_plain_links_are_kept():
    dlg = FolderPickDialog([A, PLAIN, B, C])
    assert not dlg.ok_btn.isEnabled()
    assert dlg.selected_links() == [PLAIN]
    _tick(dlg, "b.bin")
    assert dlg.ok_btn.isEnabled()
    assert dlg.selected_links() == [PLAIN, B]


def test_folder_tick_and_select_all_none():
    dlg = FolderPickDialog([A, B, C])
    _tick(dlg, "Sub")
    assert dlg.selected_links() == [A, B]
    dlg.all_btn.click()
    assert dlg.selected_links() == [A, B, C]
    dlg.none_btn.click()
    QApplication.processEvents()
    assert dlg.selected_links() == []
    assert not dlg.ok_btn.isEnabled()


def test_limit_applies_to_the_selection():
    dlg = FolderPickDialog([A, B, C], max_files=2)
    _tick(dlg, "Top")
    assert not dlg.ok_btn.isEnabled()
    _tick(dlg, "a.bin", Qt.CheckState.Unchecked)
    assert dlg.ok_btn.isEnabled()


@pytest.mark.parametrize("accepted", [True, False])
@pytest.mark.parametrize("position", [None, "top"])
def test_main_window_uses_only_the_chosen_files(monkeypatch, accepted, position):
    class Window:
        _expansion_position = position
        started = None
        added = None

        class controls:
            set_start_enabled = staticmethod(lambda on: None)

        def _close_expand_dialog(self): ...
        def _set_status_t(self, *a, **k): ...
        def _set_status_tn(self, *a, **k): ...
        def _start_with_links(self, links): self.started = links
        def _add_links_to_session(self, links, at_top): self.added = links

    class Picker:
        DialogCode = QDialog.DialogCode

        def __init__(self, links, report, parent): ...
        def exec(self):
            return self.DialogCode.Accepted if accepted else self.DialogCode.Rejected
        def selected_links(self): return [B]

    monkeypatch.setattr(mw, "FolderPickDialog", Picker)
    win = Window()
    mw.MainWindow._on_expansion_done(win, [A, B, C], ["ok"], 0)
    chosen = [B] if accepted else None
    assert win.started == (chosen if position is None else None)
    assert win.added == (chosen if position else None)
