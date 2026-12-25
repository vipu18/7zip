import runpy
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox

Manager = runpy.run_path(str(Path(__file__).with_name("7zFM.py")))["Manager"]
app = QApplication([])
window = Manager()
window.show()
errors = []
window.error = errors.append


def wait():
    end = time.monotonic() + 10
    while window.job and time.monotonic() < end:
        app.processEvents()
    assert not window.job and not errors, errors


with (
    tempfile.TemporaryDirectory() as tmp,
    patch.object(QMessageBox, "information"),
    patch.object(QMessageBox, "question", return_value=QMessageBox.Yes),
    patch.object(QInputDialog, "getItem", return_value=("5 Normal", True)),
):
    for kind in ("zip", "7z", "tar"):
        root = Path(tmp) / kind
        folder = root / "sub folder"
        folder.mkdir(parents=True)
        for name in ("a*.txt", "abc.txt"):
            (folder / name).write_text(name)
        window.open(root)
        window.list.topLevelItem(0).setSelected(True)
        archive = root / ("test." + kind)
        with patch.object(
            QFileDialog, "getSaveFileName", return_value=(str(archive), "")
        ):
            window.add()
            wait()
        window.open(archive)
        wait()
        assert window.archive == archive
        window.test()
        wait()
        node = window.list.topLevelItem(0)
        assert node.childCount() == 2
        item = node.child(0)
        assert item.text(0) == "a*.txt"
        item.setSelected(True)
        dest = root / "out"
        dest.mkdir()
        with patch.object(QFileDialog, "getExistingDirectory", return_value=str(dest)):
            window.extract()
            wait()
        assert (dest / folder.name / "a*.txt").read_text() == "a*.txt"
        assert not (dest / folder.name / "abc.txt").exists()
        window.delete()
        wait()
        node = window.list.topLevelItem(0)
        assert node.childCount() == 1 and node.child(0).text(0) == "abc.txt"
        print(kind, "passed")
