PREFIX ?= $(HOME)/.local

install:
	install -Dm755 7zFM.py "$(DESTDIR)$(PREFIX)/bin/7zFM"
	install -Dm644 7zFM.desktop "$(DESTDIR)$(PREFIX)/share/applications/7zFM.desktop"
	sed -i 's|^Exec=.*|Exec="$(PREFIX)/bin/7zFM" %f|' "$(DESTDIR)$(PREFIX)/share/applications/7zFM.desktop"

test:
	QT_QPA_PLATFORM=offscreen python3 test_gui.py

.PHONY: install test
