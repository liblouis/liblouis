#!/usr/bin/perl
use warnings;
use strict;
use Cwd 'abs_path';
$|++;

# lou_translate with a display table (-d) and a table given as a query.
#
# With -d, lou_translate used to drop the table that a query with a single
# feature had found, and tried to compile the query itself as a table name
# (https://github.com/liblouis/liblouis/issues/2225).
#
# Copyright (C) 2026 by Anthony Tibbs
#
# Copying and distribution of this file, with or without modification,
# are permitted in any medium without royalty provided the copyright
# notice and this notice are preserved. This file is offered as-is,
# without any warranty.

my $abs_top_srcdir = abs_path("$ENV{srcdir}/..");

$ENV{"LOUIS_TABLEPATH"} = join(",",
    "$abs_top_srcdir/tables",
    "$abs_top_srcdir/tests/tablesWithMetadata");

system("sh", "-c", "echo a | ../tools/lou_translate -d unicode.dis id:foo > /dev/null") == 0
    or die "lou_translate -d unicode.dis id:foo failed\n";
