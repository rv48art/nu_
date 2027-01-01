CC ?= gcc
CFLAGS ?= -O2 -std=c11 -Wall -Wextra
native: native.c container_native.h np1_native.h
	$(CC) $(CFLAGS) -o native native.c -lm -lz -lcrypto
