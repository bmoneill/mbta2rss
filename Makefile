.POSIX:
include config.mk

all:

install:
	@case "${PREFIX}/" in /*) ;; *) echo "PREFIX must be an absolute path" 1>&2; exit 1;; esac
	mkdir -p "${DESTDIR}${PREFIX}/bin" "${DESTDIR}${PREFIX}/lib" "${DESTDIR}${MANPREFIX}/man1"
	rm -rf "${DESTDIR}${PREFIX}/lib/mbta2rss" "${DESTDIR}${PREFIX}/bin/mbta2rss"
	mkdir "${DESTDIR}${PREFIX}/lib/mbta2rss"
	cp -f src/*.py "${DESTDIR}${PREFIX}/lib/mbta2rss"
	printf '#!/bin/sh\nexec "%s" "%s/lib/mbta2rss" "$$@"\n' "${PYTHON}" "${PREFIX}" >"${DESTDIR}${PREFIX}/bin/mbta2rss"
	cp -f headmail "${DESTDIR}${PREFIX}/bin/headmail"
	cp -f mbta2rss.1 "${DESTDIR}${MANPREFIX}/man1/mbta2rss.1"
	chmod 755 "${DESTDIR}${PREFIX}/bin/mbta2rss" "${DESTDIR}${PREFIX}/bin/headmail"
	chmod 644 "${DESTDIR}${PREFIX}/lib/mbta2rss/"*.py "${DESTDIR}${MANPREFIX}/man1/mbta2rss.1"

uninstall:
	rm -rf "${DESTDIR}${PREFIX}/lib/mbta2rss"
	rm -f "${DESTDIR}${PREFIX}/bin/mbta2rss" "${DESTDIR}${PREFIX}/bin/headmail"
	rm -f "${DESTDIR}${MANPREFIX}/man1/mbta2rss.1"

.PHONY: all install uninstall
