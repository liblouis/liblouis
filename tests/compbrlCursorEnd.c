/* liblouis Braille Translation and Back-Translation Library

Copyright (C) 2026 Bhavya H

Copying and distribution of this file, with or without modification,
are permitted in any medium without royalty provided the copyright
notice and this notice are preserved. This file is offered as-is,
without any warranty. */

#include <config.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "internal.h"

/* In compbrlAtCursor and compbrlLeftCursor mode the computer braille span is taken
 * from the character under the cursor. A cursor at the end of the input has no
 * character under it; it counts as being in the last word, and the character past the
 * input must not be read. */

static const char *table = "tables/en-ueb-g2.ctb";
static const widechar word[] = { 'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j' };

#define WORDLEN ((int)(sizeof(word) / sizeof(word[0])))
#define OUTLEN (2 * WORDLEN)

/* The whole word ends up in computer braille, so the output is the input; contracted
 * it would be 'abcdef<ij'. */
static int
checkCursorAtEnd(int mode, widechar next) {
	widechar inbuf[WORDLEN + 1];
	widechar outbuf[OUTLEN];
	int inlen = WORDLEN;
	int outlen = OUTLEN;
	int cursorPos = WORDLEN;
	memcpy(inbuf, word, sizeof(word));
	inbuf[WORDLEN] = next;
	if (!lou_translate(table, inbuf, &inlen, outbuf, &outlen, NULL, NULL, NULL, NULL,
				&cursorPos, mode)) {
		fprintf(stderr, "translation failed\n");
		return 1;
	}
	if (outlen != WORDLEN || memcmp(outbuf, word, sizeof(word)) != 0) {
		fprintf(stderr,
				"mode %d, cursor at %d, '%c' after the input: expected the whole word, "
				"got %s\n",
				mode, WORDLEN, (char)next, _lou_showString(outbuf, outlen, 0));
		return 1;
	}
	return 0;
}

/* An input of exactly inlen characters must not be read past its end. */
static int
translateExactInput(int mode) {
	widechar outbuf[OUTLEN];
	widechar *inbuf = malloc(WORDLEN * sizeof(widechar));
	int inlen = WORDLEN;
	int outlen = OUTLEN;
	int cursorPos = WORDLEN;
	int result = 0;
	memcpy(inbuf, word, sizeof(word));
	if (!lou_translate(table, inbuf, &inlen, outbuf, &outlen, NULL, NULL, NULL, NULL,
				&cursorPos, mode)) {
		fprintf(stderr, "translation failed\n");
		result = 1;
	}
	free(inbuf);
	return result;
}

int
main(int argc, char **argv) {
	int modes[] = { compbrlAtCursor, compbrlLeftCursor };
	int i;
	int result = 0;

	for (i = 0; i < 2; i++) {
		result |= checkCursorAtEnd(modes[i], 'x');
		result |= checkCursorAtEnd(modes[i], ' ');
		result |= translateExactInput(modes[i]);
	}

	lou_free();
	return result;
}
