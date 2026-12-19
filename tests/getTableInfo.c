/* liblouis Braille Translation and Back-Translation Library

Copyright (C) 2026 Anthony Tibbs

Copying and distribution of this file, with or without modification,
are permitted in any medium without royalty provided the copyright
notice and this notice are preserved. This file is offered as-is,
without any warranty. */

#include <config.h>

#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "liblouis.h"

/* A key that appears more than once gives the value of its first line
   (#2222). Run under LeakSanitizer, this also checks that the values of
   the later lines are freed. */

static int
check(const char *key, const char *expected) {
	char *value = lou_getTableInfo("tests/tablesWithMetadata/duplicate_keys", key);
	int failed = !value || strcmp(value, expected) != 0;
	if (failed)
		fprintf(stderr, "%s: expected '%s', got '%s'\n", key, expected,
				value ? value : "(null)");
	lou_freeTableInfo(value);
	return failed;
}

int
main(int argc, char **argv) {
	int result = 0;
	result |= check("mymeta", "ZZZ");
	result |= check("language", "fr");
	lou_free();
	return result;
}
