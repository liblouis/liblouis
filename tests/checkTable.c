/* liblouis Braille Translation and Back-Translation Library

Copyright (C) 2012 James Teh <jamie@nvaccess.org>
Copyright (C) 2015 Davy Kager <mail@davykager.nl>

Copying and distribution of this file, with or without modification,
are permitted in any medium without royalty provided the copyright
notice and this notice are preserved. This file is offered as-is,
without any warranty. */

#include <config.h>

#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "liblouis.h"

int
main(int argc, char **argv)
{
  const char *goodTable = "tables/en-us-g1.ctb";
  const char *badTable = "tests/tables/bad.ctb";
  const char *badPassVariable = "tests/tables/bad-pass-variable.ctb";
  int result = 0;

  if (lou_checkTable(goodTable) == 0)
  {
    printf("Getting %s failed, expected success\n", goodTable);
    result = 1;
  }

  if (lou_checkTable(badTable) != 0)
  {
    printf("Getting %s succeeded, expected failure\n", badTable);
    result = 1;
  }

  /* A variable holds a value from 0 to 255 (issue #2219). */
  if (lou_checkTable(badPassVariable) != 0)
  {
    printf("Getting %s succeeded, expected failure\n", badPassVariable);
    result = 1;
  }

  /* compbrl, nocont and literal only match text between spaces, so a
   * string containing a space is rejected (issue #2281). */
  const char *badSpaceTables[] = {
    "tests/tables/bad-compbrl-space.ctb",
    "tests/tables/bad-nocont-space.ctb",
    "tests/tables/bad-literal-space.ctb",
  };
  for (int i = 0; i < 3; i++)
  {
    if (lou_checkTable(badSpaceTables[i]) != 0)
    {
      printf("Getting %s succeeded, expected failure\n", badSpaceTables[i]);
      result = 1;
    }
  }

  if (lou_checkTable(goodTable) == 0)
  {
    printf("Getting %s failed, expected success\n", goodTable);
    result = 1;
  }

  lou_free();

  return result;
}
