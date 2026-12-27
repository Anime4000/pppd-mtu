/* SPDX-License-Identifier: GPL-2.0-only */
/* SPDX-FileCopyrightText: 2026 Anime4000, ryukura (https://github.com/ryukora) */
/* uClibc-ng has no getauxval(). pppd asks one thing: does it run with more rights than its caller. */
#ifndef NIJIKA_AUXV_H
#define NIJIKA_AUXV_H
#include <unistd.h>
#define AT_SECURE 23
static inline unsigned long getauxval(unsigned long type)
{
	return type != AT_SECURE || getuid() != geteuid() || getgid() != getegid();
}
#endif
