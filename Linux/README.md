# 7-Zip File Manager for Linux

An independent Qt 6 front end for the 7zz or 7z executable on PATH.
The Windows source and command-line build remain unchanged.

## CachyOS / Arch Linux

From the repository root on the linux-gui branch, run

```sh
sudo pacman -S --needed 7zip pyside6 glib2 make
make -C Linux install
~/.local/bin/7zFM
```

The user install adds a desktop menu entry and Open With support.
You can also run `python3 Linux/7zFM.py [path]` without installing.
Run `make -C Linux test` for headless archive round trips.

## Controls

* Use Ctrl+O to open an archive or enter a path. Alt+Up leaves the archive or goes up a directory.
* Select files or folders and use Add to create a new .7z, .zip or .tar. Type the extension in the save dialog.
* Extract with no archive members selected to unpack everything. Select individual members for partial extraction. Existing files are skipped. Use a new empty destination for unfamiliar archives.
* Test checks the whole archive. F5 copies files or extracts members. F6 moves filesystem items.
* Delete sends local items to the desktop trash via gio. Archive deletion is permanent after confirmation and requires a writable archive format.

This first version has one pane. Password prompts, nested archive browsing and adding to existing archives are unsupported. The CLI listing parser expects ordinary single-line filenames. Large listings are held in memory. Do not use archive editing with ambiguous or duplicate member names.
