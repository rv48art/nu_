/* SPDX-License-Identifier: GPL-3.0-or-later */
#define NU_APP_HOST 1
#include "../../sdk/native.c"

extern void nu_output(const void *, size_t);
extern void nu_failed(void);

_Noreturn static void fail(void) { nu_failed(); exit(1); }
static void app_write(const void *src, size_t length) { nu_output(src,length); }
int nu_run(const void *data, size_t length) { return run_embedded(data,length); }
