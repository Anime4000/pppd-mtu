#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# SPDX-FileCopyrightText: 2026 Anime4000
#
# Applies patches/series to an unpacked ppp source tree:  ./apply.sh <ppp source>
set -eu
die() { echo "apply.sh: $*" >&2; exit 1; }
[ $# = 1 ] || die "usage: ./apply.sh <ppp source directory>"
top=$(cd "$(dirname "$0")" && pwd)
src=$1
[ -f "$src/pppd/lcp.c" ] || die "$src is not a ppp source tree"
! grep -q lcp_send_mru "$src/pppd/lcp.c" || die "$src has the patches already"
grep -q '2\.5\.5' "$src/configure.ac" || echo "apply.sh: warning: only ppp 2.5.5 is tested" >&2
while read -r p; do
	case $p in ''|'#'*) continue ;; esac
	echo "$p"
	patch -d "$src" -p1 --batch --forward --fuzz=0 <"$top/patches/$p" ||
		die "$p does not apply. The tree is patched in part now: unpack it again"
done <"$top/patches/series"
