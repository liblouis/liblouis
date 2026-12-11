/* liblouis Braille Translation and Back-Translation Library

Copyright (C) 2026 Bhavya H

Copying and distribution of this file, with or without modification,
are permitted in any medium without royalty provided the copyright
notice and this notice are preserved. This file is offered as-is,
without any warranty. */

#include <config.h>

#include <stdio.h>
#include "liblouis.h"

/* *inlen is the maximum input length on entry and the number of cells
 * consumed on return. Back-translation stops at the first NUL, so the two
 * differ whenever the braille is shorter than the buffer, and the caller's
 * maximum must not be used to index posMapping. */

#define INLEN 2048
#define OUTLEN 1024

int
main(int argc, char **argv) {
	const char *table = "tables/en-ueb-g1.ctb";
	widechar inbuf[INLEN];
	widechar outbuf[OUTLEN];
	int inlen = INLEN;
	int outlen = OUTLEN;
	int result = 0;
	int k;

	for (k = 0; k < INLEN; k++) inbuf[k] = 0;
	/* "hello" in UEB */
	inbuf[0] = 0x2813;
	inbuf[1] = 0x2811;
	inbuf[2] = 0x2807;
	inbuf[3] = 0x2807;
	inbuf[4] = 0x2815;
	if (!lou_backTranslateString(table, inbuf, &inlen, outbuf, &outlen, NULL, NULL, 0)) {
		fprintf(stderr, "Back-translation failed.\n");
		result = 1;
	} else if (inlen != 5) {
		fprintf(stderr, "Expected inlen 5, got %d\n", inlen);
		result = 1;
	}
	lou_free();
	return result;
}
