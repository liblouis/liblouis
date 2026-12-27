/* liblouis Braille Translation and Back-Translation Library
   Copyright (C) 2026 SLIME

   Copying and distribution of this file, with or without modification,
   are permitted in any medium without royalty provided the copyright
   notice and this notice are preserved. This file is offered as-is,
   without any warranty. */

#include <config.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "internal.h"

/* Regression test for a heap-buffer-overflow in printRule(): a rule whose
   dots are not mapped to a display rule produced an error message longer
   than the 50-byte buffer it was written into. Run under AddressSanitizer
   (or valgrind) to make the overflow visible. */

/* Internal functions, not declared in a public header. */
extern void loadTable(const char *tableList);
extern void findRelevantRules(widechar *text, widechar **rules_str);

int
main (int argc, char **argv) {
	static const char *table_name = "findRelevantRules.utb";
	static const char *table_text =
		"lowercase x 1\n"
		"always x 123456789abcde-1\n";
	FILE *f = fopen(table_name, "w");
	widechar text[] = {'x', 0};
	widechar buf[4][256];
	widechar *out[4];
	int ok;

	if (!f) {
		perror(table_name);
		return 1;
	}
	fputs(table_text, f);
	fclose(f);

	loadTable(table_name);

	out[0] = buf[0];
	out[1] = NULL;
	findRelevantRules(text, out);
	ok = out[0] != NULL;

	remove(table_name);
	return ok ? 0 : 1;
}
