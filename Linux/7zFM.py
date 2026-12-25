#!/usr/bin/env python3
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import QFileInfo, QProcess, QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QFileIconProvider,
    QInputDialog,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QStyle,
    QToolBar,
    QTreeWidget,
    QTreeWidgetItem,
)

ENGINE = shutil.which("7zz") or shutil.which("7z")
ROLE = Qt.UserRole
EXTENSIONS = [
    ".7z",
    ".zip",
    ".rar",
    ".tar",
    ".gz",
    ".xz",
    ".bz2",
    ".zst",
    ".tgz",
    ".iso",
    ".cab",
    ".deb",
    ".rpm",
    ".jar",
    ".apk",
    ".001",
    ".wim",
]


def members(output):
    for block in output.strip("\n").split("\n\n"):
        fields = dict(
            line.split(" = ", 1) for line in block.splitlines() if " = " in line
        )
        name = fields.get("Path", "")
        if not name:
            continue
        if name.startswith("/") or ".." in name.split("/"):
            raise ValueError("Unsafe archive path: " + name)
        yield name.rstrip("/"), fields


class Row(QTreeWidgetItem):
    def __lt__(self, other):
        column = self.treeWidget().sortColumn()
        if column in (1, 2):
            return int(self.text(column).replace(",", "") or -1) < int(
                other.text(column).replace(",", "") or -1
            )
        return self.text(column).casefold() < other.text(column).casefold()


class Manager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(960, 590)
        self.setWindowIcon(QIcon.fromTheme("package-x-generic"))
        self.folder = Path.home()
        self.archive = None
        self.job = None
        self.icons = QFileIconProvider()
        self.list = QTreeWidget()
        self.setCentralWidget(self.list)
        self.list.setHeaderLabels(["Name", "Size", "Packed", "Modified", "CRC"])
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.list.setUniformRowHeights(True)
        self.list.setAlternatingRowColors(True)
        for i, width in enumerate([370, 130, 120, 190]):
            self.list.setColumnWidth(i, width)
        self.list.itemActivated.connect(self.activate)
        self.list.itemSelectionChanged.connect(self.status)
        self.list.sortItems(0, Qt.AscendingOrder)
        bar = QToolBar()
        bar.setMovable(False)
        bar.setIconSize(QSize(32, 32))
        bar.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.addToolBar(bar)
        file = self.menuBar().addMenu("&File")
        edit = self.menuBar().addMenu("&Edit")
        view = self.menuBar().addMenu("&View")
        file.addAction("Open archive…", self.choose, "Ctrl+O")
        for label, icon, fallback, callback, key in [
            ("Add", "list-add", "SP_FileDialogNewFolder", self.add, "Alt+A"),
            (
                "Extract",
                "archive-extract",
                "SP_DialogSaveButton",
                self.extract,
                "Ctrl+E",
            ),
            (
                "Test",
                "tools-check-spelling",
                "SP_DialogApplyButton",
                self.test,
                "Ctrl+T",
            ),
            (
                "Copy",
                "edit-copy",
                "SP_FileDialogContentsView",
                lambda: self.transfer(False),
                "F5",
            ),
            ("Move", "go-next", "SP_ArrowRight", lambda: self.transfer(True), "F6"),
            ("Delete", "user-trash", "SP_TrashIcon", self.delete, "Delete"),
            (
                "Info",
                "dialog-information",
                "SP_MessageBoxInformation",
                self.info,
                "Alt+Return",
            ),
        ]:
            if label in ("Copy", "Info"):
                bar.addSeparator()
            action = bar.addAction(
                QIcon.fromTheme(
                    icon, self.style().standardIcon(getattr(QStyle, fallback))
                ),
                label,
            )
            action.setShortcut(key)
            action.triggered.connect(callback)
            file.addAction(action)
        file.addAction("Exit", self.close, "Ctrl+Q")
        edit.addAction("Select all", self.list.selectAll, "Ctrl+A")
        view.addAction("Refresh", self.refresh, "Ctrl+R")
        view.addAction("Home", lambda: self.open(Path.home()), "Alt+Home")
        self.addToolBarBreak()
        nav = self.addToolBar("Location")
        nav.setMovable(False)
        up = nav.addAction(self.style().standardIcon(QStyle.SP_ArrowUp), "Up", self.up)
        up.setShortcut("Alt+Up")
        view.addAction(up)
        self.path = QLineEdit()
        self.path.returnPressed.connect(
            lambda: self.open(Path(self.path.text()).expanduser())
        )
        nav.addWidget(self.path)
        nav.addAction("Open…", self.choose)
        self.open(self.folder)

    def status(self):
        self.statusBar().showMessage(
            f"{self.list.topLevelItemCount()} items     |     {len(self.list.selectedItems())} selected"
        )

    def error(self, msg):
        QMessageBox.warning(self, "7-Zip", str(msg))

    def choose(self):
        name, _ = QFileDialog.getOpenFileName(self, "Open archive", str(self.folder))
        if name:
            self.open(Path(name))

    def up(self):
        self.open(self.folder if self.archive else self.folder.parent)

    def refresh(self):
        self.open(self.archive or self.folder)

    def open(self, path):
        path = path.absolute()
        if path.is_file():
            self.run(
                ["l", "-slt", "-ba", "--", str(path)],
                lambda out: self.show_archive(path, out),
            )
            return
        try:
            entries = list(path.iterdir())
        except OSError as e:
            self.error(e)
            return
        self.folder, self.archive = path, None
        self.reset(path)
        for p in entries:
            meta = QFileInfo(str(p))
            self.row(
                None,
                p.name,
                p,
                meta.isDir(),
                "" if meta.isDir() else str(meta.size()),
                "",
                meta.lastModified().toString("yyyy-MM-dd HH:mm:ss"),
                "",
            )
        self.finish()

    def reset(self, path):
        self.path.setText(str(path))
        self.setWindowTitle(f"{path} — 7-Zip File Manager")
        self.list.setSortingEnabled(False)
        self.list.clear()
        self.list.setRootIsDecorated(bool(self.archive))
        for i in (2, 4):
            self.list.setColumnHidden(i, not self.archive)

    def row(self, parent, label, value, directory, size="", packed="", date="", crc=""):
        def number(s):
            return f"{int(s):,}" if s.isdecimal() else ""

        item = Row([label, number(size), number(packed), date[:19], crc])
        item.setData(0, ROLE, value)
        item.setIcon(
            0,
            self.icons.icon(
                QFileIconProvider.Folder if directory else QFileIconProvider.File
            ),
        )
        for i in (1, 2):
            item.setTextAlignment(i, Qt.AlignRight | Qt.AlignVCenter)
        (parent or self.list.invisibleRootItem()).addChild(item)
        return item

    def finish(self):
        self.list.setSortingEnabled(True)
        self.list.setFocus()
        self.status()

    def show_archive(self, path, out):
        try:
            entries = list(members(out))
        except ValueError as e:
            self.error(e)
            return
        self.folder, self.archive = path.parent, path
        self.reset(path)
        nodes = {}
        for name, data in entries:
            parent = None
            parts = name.split("/")
            for i, part in enumerate(parts):
                key = "/".join(parts[: i + 1])
                if key not in nodes:
                    folder = (
                        i < len(parts) - 1
                        or data.get("Folder") == "+"
                        or data.get("Attributes", "").startswith("D")
                    )
                    nodes[key] = (
                        self.row(parent, part, key, True)
                        if folder
                        else self.row(
                            parent,
                            part,
                            key,
                            False,
                            *[
                                data.get(k, "")
                                for k in ("Size", "Packed Size", "Modified", "CRC")
                            ],
                        )
                    )
                parent = nodes[key]
        self.finish()

    def selected(self):
        return [i.data(0, ROLE) for i in self.list.selectedItems()]

    def activate(self, item, column):
        if self.archive:
            if not item.childCount():
                self.extract()
            return
        p = item.data(0, ROLE)
        if p.is_dir() or p.suffix.lower() in EXTENSIONS:
            self.open(p)
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))

    def target(self):
        if self.archive:
            return self.archive
        paths = self.selected()
        if len(paths) == 1 and paths[0].is_file():
            return paths[0]
        self.error("Select one archive.")

    def add(self):
        paths = self.selected()
        if self.archive or not paths:
            return self.error("Select files or folders in the filesystem first.")
        name, _ = QFileDialog.getSaveFileName(
            self,
            "Add to archive",
            str(self.folder / (paths[0].stem + ".7z")),
            "Archives (*.7z *.zip *.tar)",
        )
        if not name:
            return
        dest = Path(name)
        if dest.exists() or dest.is_symlink():
            return self.error("Choose a new archive name.")
        if dest.suffix.lower() not in (".7z", ".zip", ".tar"):
            return self.error("Use .7z, .zip or .tar")
        if any(p.resolve() in dest.resolve().parents for p in paths):
            return self.error("Save outside the selected folders.")
        opts = []
        if dest.suffix.lower() != ".tar":
            level, ok = QInputDialog.getItem(
                self,
                "Add to archive",
                "Compression level",
                ["0 Store", "1 Fastest", "3 Fast", "5 Normal", "7 Maximum", "9 Ultra"],
                3,
                False,
            )
            if not ok:
                return
            opts = ["-mx=" + level[0]]
        self.run(
            ["a", *opts, "-spd", "--", name, *[p.name for p in paths]],
            lambda _: self.refresh(),
        )

    def extract(self):
        source = self.target()
        if not source:
            return
        dest = QFileDialog.getExistingDirectory(
            self, "Extract to (skip existing files)", str(self.folder)
        )
        if dest:
            names = self.selected() if self.archive else []
            self.run(
                ["x", "-aos", "-spd", "-o" + dest, "--", str(source), *names],
                self.report,
            )

    def test(self):
        source = self.target()
        if source:
            self.run(["t", "--", str(source)], self.report)

    def report(self, out):
        if not self.archive:
            self.refresh()
        QMessageBox.information(self, "7-Zip", out.strip()[-800:])

    def transfer(self, move):
        if self.archive:
            if move:
                return self.error("Move is available in filesystem folders.")
            return self.extract()
        paths = self.selected()
        if not paths:
            return
        dest = QFileDialog.getExistingDirectory(self, "Destination", str(self.folder))
        if not dest:
            return
        for p in paths:
            target = Path(dest) / p.name
            if (
                target.exists()
                or target.is_symlink()
                or p.resolve() in target.resolve().parents
            ):
                return self.error("Conflicting destination: " + str(target))
        self.run(
            ["-n" if move else "-a", "--", *[str(p) for p in paths], dest],
            lambda _: self.refresh(),
            "mv" if move else "cp",
        )

    def delete(self):
        paths = self.selected()
        if not paths:
            return
        msg = "Permanently remove from archive" if self.archive else "Move to Trash"
        if (
            QMessageBox.question(
                self,
                msg,
                f"{msg}: {len(paths)} selected?\n" + "\n".join(map(str, paths[:6])),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        if self.archive:
            self.run(
                ["d", "-spd", "--", str(self.archive), *paths], lambda _: self.refresh()
            )
        else:
            self.run(
                ["trash", "--", *[str(p) for p in paths]],
                lambda _: self.refresh(),
                "gio",
            )

    def info(self):
        items = self.list.selectedItems()
        if not items:
            return self.error("Select an item.")
        item = items[0]
        QMessageBox.information(
            self,
            "Properties",
            str(item.data(0, ROLE))
            + "\n"
            + "\n".join(
                self.list.headerItem().text(i) + ": " + item.text(i)
                for i in range(1, 5)
                if item.text(i)
            ),
        )

    def closeEvent(self, event):
        if self.job:
            event.ignore()
        else:
            event.accept()

    def run(self, args, done, program=ENGINE):
        if self.job:
            return
        if not program:
            return self.error("Install 7-Zip (7zz or 7z).")
        job = self.job = QProcess(self)
        job.setWorkingDirectory(str(self.folder))
        job.setStandardInputFile(QProcess.nullDevice())
        progress = QProgressDialog("Working…", "Cancel", 0, 0, self)
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(0)
        progress.canceled.connect(job.terminate)

        def finish(code, *unused):
            if self.job is not job:
                return
            self.job = None
            cancelled = progress.wasCanceled()
            progress.hide()
            progress.deleteLater()
            out = bytes(job.readAllStandardOutput()).decode(errors="replace")
            err = bytes(job.readAllStandardError()).decode(errors="replace")
            job.deleteLater()
            if cancelled:
                return self.error("Cancelled. Partial output may remain.")
            if code:
                return self.error((err or out or job.errorString())[-1600:])
            done(out)

        job.finished.connect(finish)
        job.errorOccurred.connect(
            lambda e: finish(-1) if e == QProcess.FailedToStart else None
        )
        progress.show()
        job.start(program, args)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Manager()
    window.show()
    if len(sys.argv) > 1:
        window.open(Path(sys.argv[1]))
    sys.exit(app.exec())
