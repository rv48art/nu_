// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef NU_PORTAL_ENGINE_H
#define NU_PORTAL_ENGINE_H
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#define VIEW_W 512
#define VIEW_H 1024
#define VIEW_SIZE ((size_t)VIEW_W * VIEW_H * sizeof(uint32_t))
typedef struct Portal Portal;
Portal *portal_boot(const char *firmware, const char *image, const char *rom, const char *store);
bool portal_live(Portal *vm);
bool portal_pause(Portal *vm, bool pause);
void portal_stop(Portal *vm);
bool portal_input(Portal *vm, const char *bytes, size_t count);
size_t portal_log(Portal *vm, char *bytes, size_t limit);
const uint32_t *portal_pixels(Portal *vm);
#endif
