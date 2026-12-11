# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a --fix dry-run mode that writes a merge plan CSV

Title: Add a --fix dry-run mode that writes a merge plan CSV

Description: Add a `--fix` flag that takes a
dry-run mode and writes a merge plan CSV, one
row per term to merge, with the canonical
term id plus the term ids to merge into it, so
a site owner can review the plan in a
spreadsheet before running any merge. The
columns are `canonical_term_id`,
`canonical_name`, `canonical_slug`,
`merge_term_id`, `merge_name`, `merge_slug`,
and `merge_count`. The plan covers every term
in a merge group except the canonical term,
and nothing is changed on the site: this
version only writes the plan, it never merges.
Running without any merge groups writes a
header-only file and reports 0 merges planned.

Difficulty: Easy

Acceptance criteria: the sample file with
`--fix merge-plan.csv` writes 4 rows (terms 3,
4, 5, and 24 merging into canonical term 2)
plus the header, and the report still shows 26
findings, 11 errors, and 12 warnings; the
clean file writes a header-only plan and
reports 0 merges planned; the README flags
table and CHANGELOG gain the new flag; a test
checks both files.

## 2. Add Levenshtein-based fuzzy near-duplicate suggestions

Title: Add Levenshtein-based fuzzy near-duplicate suggestions behind --fuzzy

Description: Add a `--fuzzy` flag that adds
Levenshtein-based fuzzy near-duplicate
suggestions for names that normalize to
different keys but are close, for example
"WordPress Tips" and "Wordpress Tipz", so
typos and near-misses are caught alongside
the exact normalization groups. Suggestions
use a distance of 2 or less on the normalized
name key, are reported as
taxonomy.fuzzy-near-duplicate warnings, and
never merge with the exact groups: they appear
in a separate "Fuzzy suggestions" section of
the text report and as `fuzzy_suggestions` in
JSON. The check runs only with --fuzzy, so the
default run is unchanged.

Difficulty: Medium

Acceptance criteria: a test builds a CSV with
"WordPress Tips" and "Wordpress Tipz" in one
taxonomy and checks it gets one
fuzzy-near-duplicate warning with --fuzzy and
none without it; the sample file with --fuzzy
keeps the same 26 exact findings and lists 4
fuzzy suggestion pairs (Cycle A with Cycle B,
and Tri A, Tri B, and Tri C in pairs), which
are false positives from the cycle terms and
show why the check stays opt-in; the README
checks table and CHANGELOG gain the new rule;
a test checks both cases.

## 3. Add a --min-count flag to ignore terms below a post count

Title: Add a --min-count flag to ignore terms below a post count

Description: Add a `--min-count` flag taking
the minimum post count a term must have to be
audited, defaulting to 0, so a site owner can
ignore the long tail of barely-used terms and
focus on the terms that matter. Terms below the
threshold are excluded before any check runs,
and the report header gains a "min count" line
when the flag is given, so the exclusion is
visible. The counts table and terms by
taxonomy reflect only the audited terms.

Difficulty: Easy

Acceptance criteria: the sample file with
`--min-count 5` audits 19 terms and shows 11
findings, 6 errors, 4 warnings, and 1 info,
since the empty terms, the single-post terms,
the blank count term, and the low-count merge
duplicates drop out, leaving the duplicate
slugs, the uppercase slug, the orphan, the
self-parent, the two-term cycle, the guides
collisions, the Uncategorized use, and the
missing description, with the merge group
reduced to canonical term 2 at a combined
count of 62; the default run is unchanged at
26 findings; the README flags table and
CHANGELOG gain the new flag; a test checks
both cases.

## 4. Support WP All Export column header variants

Title: Support WP All Export column header variants (Term Name, Term Slug)

Description: Accept WP All Export header
variants so a raw export works without
renaming the header row: `Term ID` for
term_id, `Term Name` for name, `Term Slug`
for slug, `Taxonomy` for taxonomy, `Count`
for count, `Parent ID` for parent_id, `Parent
Slug` for parent_slug, `Description` for
description, and `Created Date` for
created_date. Matching is case-insensitive
after trimming, and the canonical lowercase
names keep working. The README input format
section documents both sets of headers.

Difficulty: Easy

Acceptance criteria: a test builds a CSV with
the header `Term ID,Term Name,Term Slug,Taxonomy,
Count,Parent ID,Parent Slug,Description,Created
Date` holding the four SEO variants and checks
it gives the same merge group as the canonical
header file, with canonical term 2 and a
combined count of 65; the sample file counts
are unchanged; the README input format section
and CHANGELOG gain the new headers; a test
checks both cases.
