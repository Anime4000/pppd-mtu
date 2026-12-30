#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# SPDX-FileCopyrightText: 2026 Anime4000
#
# Applies, builds and runs the patched pppd:  tests/run.sh <ppp-2.5.5.tar.gz>
# Three builds: upstream without a patch, patched with the plug-in pppoe.so, and patched with
# PPPoE inside pppd (0001). Each runs against the server of session.py, when this is root with
# /dev/ppp and /dev/net/tun. Else only the builds are tested, and it says so.
set -eu
[ $# = 1 ] || { echo "usage: tests/run.sh <ppp-2.5.5.tar.gz>" >&2; exit 1; }
tar=$(readlink -f "$1")
top=$(cd "$(dirname "$0")/.." && pwd)
echo "0ebbcfef906d16cfbb9cbdd19c0d92aa3df2fd8fdd29731f614c58d16a279aa5  $tar" | sha256sum -c - ||
	{ echo "not the ppp-2.5.5.tar.gz that is tested" >&2; exit 1; }
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
step() { # step <log> <command...>
	log=$w/$1.log; shift
	"$@" >"$log" 2>&1 || { tail -30 "$log"; echo "FAILED: $*"; exit 1; }
}

# Each file in patches/ is in the series, one time
ls "$top/patches" | grep '\.patch$' | sort >"$w/files"
sort "$top/patches/series" | cmp - "$w/files" || { echo "patches/series and patches/ differ"; exit 1; }

opt="--without-openssl --without-pcap --without-pam --disable-eaptls --disable-peap --disable-microsoft-extensions"
jobs=$(($(nproc) / 3 + 1))
build() { # build <variant>
	b=$1
	mkdir "$w/$b"
	tar xzf "$tar" -C "$w/$b" --strip-components=1
	[ $b = upstream ] || step $b-apply "$top/apply.sh" "$w/$b"
	cd "$w/$b"
	if [ $b != builtin ]; then
		# shellcheck disable=SC2086 # the options are words
		step $b-configure ./configure $opt
		step $b-make make -j$jobs
	else
		# As in the README
		# shellcheck disable=SC2086
		step $b-configure ./configure $opt --disable-plugins CFLAGS="-O2 -DNIJIKA_PPPOE"
		o=""
		for f in plugin discovery if common; do
			step $b-$f ${CC:-gcc} -O2 -DHAVE_CONFIG_H -DPLUGIN -DSYSCONFDIR='"/etc"' \
				-Dplugin_init=nijika_pppoe_init -Dpppd_version=nijika_pppoe_version \
				-I. -Ipppd/plugins/pppoe -c -o "pppoe_$f.o" "pppd/plugins/pppoe/$f.c"
			o="$o $w/$b/pppoe_$f.o"
		done
		step $b-make make -C pppd -j$jobs pppd LIBS="$o -lcrypt"
	fi
	echo "ok   build $b"
}
# At the same time, each in its own tree
build upstream & p1=$!
build plugin & p2=$!
build builtin & p3=$!
rc=0
for p in $p1 $p2 $p3; do wait $p || rc=1; done
[ $rc = 0 ] || exit 1
cd "$top"
if [ "$(id -u)" != 0 ] || ! [ -c /dev/ppp ] || ! [ -c /dev/net/tun ]; then
	echo "SKIP sessions: they need root, /dev/ppp and /dev/net/tun"
	exit 0
fi
for b in upstream plugin builtin; do
	python3 tests/session.py $b "$w/$b" || rc=1
done
exit $rc
