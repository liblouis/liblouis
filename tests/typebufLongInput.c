/* liblouis Braille Translation and Back-Translation Library

Copyright (C) 2026 Bhavya H

Copying and distribution of this file, with or without modification,
are permitted in any medium without royalty provided the copyright
notice and this notice are preserved. This file is offered as-is,
without any warranty. */

#include <config.h>

#include <stdio.h>
#include "liblouis.h"

/* The internal typebuf is indexed by input position, so an input that is
 * longer than the output buffer must not make lou_translateString write
 * past it. */

#define INLEN 4096
#define OUTLEN 40

int
main(int argc, char **argv) {
	const char *table = "tables/unicode.dis,tables/en-us-g2.ctb";
	widechar inbuf[INLEN];
	widechar outbuf[OUTLEN];
	int inlen = INLEN;
	int outlen = OUTLEN;
	int result = 0;
	int k;

	for (k = 0; k < INLEN; k++) inbuf[k] = 'a' + (k % 26);
	if (!lou_translateString(table, inbuf, &inlen, outbuf, &outlen, NULL, NULL, 0)) {
		fprintf(stderr, "Translation failed.\n");
		result = 1;
	} else if (outlen > OUTLEN || inlen > INLEN) {
		fprintf(stderr, "Unexpected lengths: inlen %d, outlen %d\n", inlen, outlen);
		result = 1;
	}
	lou_free();
	return result;
}
