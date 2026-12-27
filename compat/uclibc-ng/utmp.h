/* SPDX-License-Identifier: GPL-2.0-only */
/* SPDX-FileCopyrightText: 2026 Anime4000, ryukura (https://github.com/ryukora) */
/* uClibc-ng of this firmware has no login records. pppd writes some: they go nowhere. */
#ifndef NIJIKA_UTMP_H
#define NIJIKA_UTMP_H
#include <stddef.h>
#include <sys/time.h>
#include <sys/types.h>

#define USER_PROCESS 7
#define DEAD_PROCESS 8
struct utmp {
	short ut_type;
	pid_t ut_pid;
	char ut_line[32], ut_id[4], ut_user[32], ut_host[256];
	struct timeval ut_tv;
	int ut_addr;
};
#define ut_time ut_tv.tv_sec
struct lastlog { time_t ll_time; char ll_line[32], ll_host[256]; };

static inline void utmpname(const char *f) { (void)f; }
static inline void setutent(void) { }
static inline void endutent(void) { }
static inline struct utmp *getutent(void) { return NULL; }
static inline void pututline(const struct utmp *u) { (void)u; }
static inline void updwtmp(const char *f, const struct utmp *u) { (void)f; (void)u; }
#endif
