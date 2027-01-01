# wp-taxonomy-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/wp-taxonomy-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/wp-taxonomy-doctor/issues)

A zero-dependency Python CLI that audits a
WordPress terms CSV export for the term
problems that WordPress taxonomy cleanup
guides flag: duplicate slugs in one taxonomy,
the same slug in two taxonomies, near-duplicate
names that should be merged, the same name
used as both a category and a tag, empty terms
with no posts, single-post terms, the default
Uncategorized category still in use, orphaned
child terms, self-parent terms, parent cycles,
invalid slugs, names with surrounding
whitespace, hierarchies deeper than a cap,
categories with no description, and non-default
terms reusing the reserved uncategorized slug.
With an optional posts CSV it also flags posts
with too many tags, posts with too many
categories, and posts whose only category is
Uncategorized. It prints a merge groups table
with a suggested canonical term for each group,
an empty terms table, and an orphan and cycle
table, so a site owner can see what to merge
and delete before anything is touched.

A site that has run for years usually collects
near-duplicate tags (SEO Tips, seo-tips, seo
tips, SEO Tip), empty tags from one-off posts,
and a category tree that grew one level at a
time. Merging the duplicates and deleting the
empty terms makes the category and tag admin
screens usable again, and stops new posts
picking the wrong variant of a term. WP-CLI
lists terms but never judges them, and the term
admin screens show one term at a time, so this
tool audits the whole export offline, before
anything is merged or deleted, and suggests
the canonical term for each merge group.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install wp-taxonomy-doctor
```

Or run it straight from the source checkout:

```bash
python3 wp_taxonomy_doctor.py examples/sample.csv --as-of 2026-12-10
```

## Input format

A CSV export with a header row, one row per term.
Required columns: `term_id`, `name`, `slug`,
`taxonomy`, `count` (posts assigned). Optional
columns: `parent_id`, `parent_slug`,
`description`, `created_date`. The WP All Export
header variants `Term ID`, `Term Name`, `Term Slug`,
`Taxonomy`, `Count`, `Parent ID`, `Parent Slug`,
`Description`, and `Created Date` are accepted too,
so a raw export works without renaming the header
row. Header matching is case-insensitive after
trimming, and the canonical lowercase names keep
working. Extra columns are ignored, so a full terms
export works as-is. A UTF-8 BOM header is handled,
as are CRLF line endings and quoted commas inside
descriptions. A blank count is treated as 0 with a
taxonomy.missing-count warning. A count that is
not a whole number, or a negative count, is a
usage error, exit code 2.

Taxonomy values are `category`, `post_tag`, or
any custom taxonomy slug (letters, digits,
underscore, hyphen). An empty taxonomy is a
taxonomy.missing-taxonomy error. A taxonomy
value containing spaces or uppercase letters is
a taxonomy.invalid-taxonomy error.

## Producing the export

WordPress has no native term export, so the
export comes from WP All Export or WP-CLI.

With WP All Export, export Terms and pick these
columns; the WP All Export headers are accepted
as-is, so there is no need to rename the header row:
Term ID maps to `term_id`, Term Name to `name`,
Term Slug to `slug`, Taxonomy to `taxonomy`, Count
to `count`, Parent ID to `parent_id`, Parent Slug to
`parent_slug`, Description to `description`, and
Created Date to `created_date`. Export each
taxonomy you want audited into one file, or
export them separately and audit each file.

With WP-CLI, list one taxonomy at a time:

```bash
wp term list category --fields=term_id,name,slug,taxonomy,count,parent,description --format=csv > category.csv
```

The WP-CLI column is named `parent`; rename it
to `parent_id` in the header row, or drop the
column, since it is optional. Repeat for
`post_tag` and each custom taxonomy, then
concatenate the files, keeping one header row.

## Posts CSV

The `--posts` file enables the three post
checks. It has a header row and one row per
post: `post_id`, `post_title` (optional),
`categories`, and `tags`, where categories and
tags are semicolon-separated slugs, such as
`seo-tips;tutorials` and `wordpress;guides`.
Build it from WP All Export the same way as the
terms export, with the category and tag slugs
joined by semicolons. Without `--posts` the
three post checks are skipped with the note
"post checks skipped (no posts file)". Post
slugs are not checked against the terms export,
since a posts export can predate the terms
export.

## Checks

| Rule | Severity | What it flags |
| ---- | -------- | ------------- |
| taxonomy.duplicate-slug | error | Same slug twice in one taxonomy, compared case-insensitively |
| taxonomy.slug-collision | warning | Same slug in two different taxonomies |
| taxonomy.near-duplicate | warning | Two or more terms in one taxonomy with the same normalized name, reported as a merge group |
| taxonomy.fuzzy-near-duplicate | warning with `--fuzzy` | Distinct normalized names in one taxonomy are one or two edits apart. Review the pair for typos. |
| taxonomy.category-tag-collision | warning | Same normalized name used as both a category and a tag |
| taxonomy.empty-term | warning (error with --empty-error) | Term with a count of 0 |
| taxonomy.single-post-term | info (warning with --strict) | Term with a count of exactly 1 |
| taxonomy.uncategorized-used | warning | Default category (slug uncategorized) with a count greater than 0 |
| taxonomy.orphan-child | error | Parent id set but no row has that term id |
| taxonomy.self-parent | error | Parent id equal to the term's own term id |
| taxonomy.parent-cycle | error | Parent chain loops back to a visited term, one finding per cycle |
| taxonomy.invalid-slug | error | Slug with uppercase, spaces, or any character outside [a-z0-9-] |
| taxonomy.whitespace-name | error | Name with leading or trailing whitespace |
| taxonomy.deep-hierarchy | warning | Term deeper than --max-depth (default 3), depth in edges from top-level |
| taxonomy.missing-description | info (warning with --require-descriptions) | Category with an empty description; tags never flagged |
| taxonomy.over-tagged-post | warning | Post with more than --max-tags (default 10) tags |
| taxonomy.over-categorized-post | warning | Post with more than --max-categories (default 3) categories |
| taxonomy.uncategorized-only-post | warning | Post whose only category is uncategorized |
| taxonomy.reserved-slug | warning | Non-default term using the slug uncategorized |
| taxonomy.missing-count | warning | Blank count, treated as 0 |
| taxonomy.missing-taxonomy | error | Empty taxonomy |
| taxonomy.invalid-taxonomy | error | Taxonomy containing spaces or uppercase letters |
| taxonomy.malformed-row | error | Row with the wrong number of fields, skipped |
| taxonomy.invalid-term-id | error | Term id that is not a whole number, skipped |
| taxonomy.missing-name | error | Row with a blank name, skipped |
| taxonomy.duplicate-term-id | error | Term id appearing more than once |
| taxonomy.invalid-parent-id | error | Parent id that is not a whole number, treated as top-level |
| taxonomy.malformed-post-row | error | Post row with the wrong number of fields, skipped |
| taxonomy.invalid-post-id | error | Post id that is not a whole number, skipped |

## Example: sample audit

```bash
python3 wp_taxonomy_doctor.py examples/sample.csv --as-of 2026-12-10
```

```
wp-taxonomy-doctor 1.0.0
file: examples/sample.csv
as of: 2026-12-10
rows read: 35
terms: 35
terms by taxonomy: category 26, post_tag 5, Post_Tag 1, (missing) 1, product_type 2
post checks skipped (no posts file)

Findings: 26, errors: 11, warnings: 12, info: 3

Terms by taxonomy:
taxonomy          terms  empty single-post  total posts
category             26      3           2          202
post_tag              5      1           0           55
Post_Tag              1      0           0            2
(missing)             1      0           0            2
product_type          2      0           0           16

Merge groups:
canonical: 2 SEO Tips (seo-tips, 42 posts), combined 66 posts
  duplicates: 3 seo-tips (seo-tips, 12); 4 seo tips (seo-tips-2, 8); 5 SEO Tip (seo-tip, 3); 24 SEO Tips (seo-tips-3, 1)

Empty terms:
term_id  name                         slug                 taxonomy
7        Tutorials                    tutorials            category
9        Reviews                      reviews              category
25       No Count                     no-count             category
31       Plugins                      plugins              post_tag

Orphan and cycle terms:
term_id  name                         problem        parent_id/cycle
15       Lost Child                   orphan-child   parent_id 999
16       Loop Self                    self-parent    parent_id 16
17       Cycle A                      parent-cycle   17 -> 18 -> 17
19       Tri A                        parent-cycle   19 -> 20 -> 21 -> 19

Findings:
ERROR taxonomy.duplicate-slug: 2 finding(s). Fix: Keep one term per slug in each taxonomy and merge the rest into it.
  e.g. term 3 (seo-tips)
  e.g. term 22 (Upper Slug)
ERROR taxonomy.invalid-slug: 2 finding(s). Fix: Rewrite the slug with lowercase letters, digits, and hyphens only.
  e.g. term 22 (Upper Slug)
  e.g. term 23 (Space Slug)
ERROR taxonomy.invalid-taxonomy: 1 finding(s). Fix: Rewrite the taxonomy with lowercase letters, digits, underscores, and hyphens only.
  e.g. term 32 (Bad Taxonomy)
ERROR taxonomy.missing-taxonomy: 1 finding(s). Fix: Fill in the taxonomy for the term.
  e.g. term 33 (No Taxonomy)
ERROR taxonomy.orphan-child: 1 finding(s). Fix: Point the term at a parent that exists, or make it top-level.
  e.g. term 15 (Lost Child)
ERROR taxonomy.parent-cycle: 2 finding(s). Fix: Break the cycle by clearing one parent link in the loop.
  e.g. cycle 17 -> 18 -> 17
  e.g. cycle 19 -> 20 -> 21 -> 19
ERROR taxonomy.self-parent: 1 finding(s). Fix: Clear the parent, or point the term at a real parent.
  e.g. term 16 (Loop Self)
ERROR taxonomy.whitespace-name: 1 finding(s). Fix: Trim the leading and trailing spaces from the name.
  e.g. term 24 (SEO Tips)
WARNING taxonomy.category-tag-collision: 1 finding(s). Fix: Use the name as a category or a tag, not both, and merge the posts onto one.
  e.g. name guide
WARNING taxonomy.deep-hierarchy: 1 finding(s). Fix: Flatten the tree, or merge a level into its parent.
  e.g. term 14 (Montmartre)
WARNING taxonomy.empty-term: 4 finding(s). Fix: Delete the term, or assign it to posts that need it.
  e.g. term 7 (Tutorials)
  e.g. term 9 (Reviews)
  e.g. term 25 (No Count)
  e.g. term 31 (Plugins)
WARNING taxonomy.missing-count: 1 finding(s). Fix: Re-export with a count for every term.
  e.g. term 25 (No Count)
WARNING taxonomy.near-duplicate: 1 finding(s). Fix: Merge the group into the canonical term and delete the duplicates.
  e.g. term 2 (SEO Tips)
WARNING taxonomy.reserved-slug: 1 finding(s). Fix: Rename the term so it does not reuse the default category slug.
  e.g. term 27 (Uncategorized Tag)
WARNING taxonomy.slug-collision: 2 finding(s). Fix: Give the term a different slug in one taxonomy, or move the posts to one of them.
  e.g. slug uncategorized
  e.g. slug guides
WARNING taxonomy.uncategorized-used: 1 finding(s). Fix: Assign the posts a real category and leave Uncategorized empty.
  e.g. term 1 (Uncategorized)
INFO taxonomy.missing-description: 1 finding(s). Fix: Write a short description for the category.
  e.g. term 26 (No Desc)
INFO taxonomy.single-post-term: 2 finding(s). Fix: Check whether the term earns its place, or merge it into a broader term.
  e.g. term 8 (News)
  e.g. term 24 (SEO Tips)
```

The sample file holds 35 data rows: 26 categories,
5 tags, 1 term with an uppercase taxonomy, 1 term
with a blank taxonomy, and 2 custom taxonomy terms.
It is written with a UTF-8 BOM, CRLF line endings,
and a quoted comma inside one description, to prove
the parser handles real-world exports. The headline
cases are the SEO Tips merge group (terms 2, 3, 4, 5,
and 24, canonical term 2 with 42 posts, 66 posts
combined); the duplicate slug seo-tips shared by
terms 2, 3, and 22, where term 22 also has an
uppercase slug; the two-term cycle 17 to 18 and the
three-term cycle 19 to 20 to 21; the self-parent term
16; the orphan term 15 pointing at parent 999; the
deep hierarchy Destinations to Europe to France to
Paris to Montmartre, where Montmartre sits at depth
4; Uncategorized still holding 5 posts; the tag
reusing the uncategorized slug; the guides category
and guides tag colliding on both slug and name, while
guide-posts does not collide with guides; and the
blank count on term 25. The boundary rows pass on
purpose: Paris sits at depth exactly 3, seo-tips-2
is a valid slug, and the empty description on the
custom taxonomy term 34 is never flagged.

## Example: sample audit with posts

```bash
python3 wp_taxonomy_doctor.py examples/sample.csv --as-of 2026-12-10 --posts examples/posts.csv
```

```
wp-taxonomy-doctor 1.0.0
file: examples/sample.csv
as of: 2026-12-10
rows read: 35
terms: 35
terms by taxonomy: category 26, post_tag 5, Post_Tag 1, (missing) 1, product_type 2
posts checked: 5

Findings: 30, errors: 11, warnings: 16, info: 3

Terms by taxonomy:
taxonomy          terms  empty single-post  total posts
category             26      3           2          202
post_tag              5      1           0           55
Post_Tag              1      0           0            2
(missing)             1      0           0            2
product_type          2      0           0           16

Merge groups:
canonical: 2 SEO Tips (seo-tips, 42 posts), combined 66 posts
  duplicates: 3 seo-tips (seo-tips, 12); 4 seo tips (seo-tips-2, 8); 5 SEO Tip (seo-tip, 3); 24 SEO Tips (seo-tips-3, 1)

Empty terms:
term_id  name                         slug                 taxonomy
7        Tutorials                    tutorials            category
9        Reviews                      reviews              category
25       No Count                     no-count             category
31       Plugins                      plugins              post_tag

Orphan and cycle terms:
term_id  name                         problem        parent_id/cycle
15       Lost Child                   orphan-child   parent_id 999
16       Loop Self                    self-parent    parent_id 16
17       Cycle A                      parent-cycle   17 -> 18 -> 17
19       Tri A                        parent-cycle   19 -> 20 -> 21 -> 19

Posts with problems:
post_id  title                            problem             tags categories
101      First post, no category          over-tagged           11          1
101      First post, no category          uncategorized-only    11          1
103      Too many categories              over-categorized       2          4
104      Uncategorized only               uncategorized-only     1          1

Findings:
ERROR taxonomy.duplicate-slug: 2 finding(s). Fix: Keep one term per slug in each taxonomy and merge the rest into it.
  e.g. term 3 (seo-tips)
  e.g. term 22 (Upper Slug)
ERROR taxonomy.invalid-slug: 2 finding(s). Fix: Rewrite the slug with lowercase letters, digits, and hyphens only.
  e.g. term 22 (Upper Slug)
  e.g. term 23 (Space Slug)
ERROR taxonomy.invalid-taxonomy: 1 finding(s). Fix: Rewrite the taxonomy with lowercase letters, digits, underscores, and hyphens only.
  e.g. term 32 (Bad Taxonomy)
ERROR taxonomy.missing-taxonomy: 1 finding(s). Fix: Fill in the taxonomy for the term.
  e.g. term 33 (No Taxonomy)
ERROR taxonomy.orphan-child: 1 finding(s). Fix: Point the term at a parent that exists, or make it top-level.
  e.g. term 15 (Lost Child)
ERROR taxonomy.parent-cycle: 2 finding(s). Fix: Break the cycle by clearing one parent link in the loop.
  e.g. cycle 17 -> 18 -> 17
  e.g. cycle 19 -> 20 -> 21 -> 19
ERROR taxonomy.self-parent: 1 finding(s). Fix: Clear the parent, or point the term at a real parent.
  e.g. term 16 (Loop Self)
ERROR taxonomy.whitespace-name: 1 finding(s). Fix: Trim the leading and trailing spaces from the name.
  e.g. term 24 (SEO Tips)
WARNING taxonomy.category-tag-collision: 1 finding(s). Fix: Use the name as a category or a tag, not both, and merge the posts onto one.
  e.g. name guide
WARNING taxonomy.deep-hierarchy: 1 finding(s). Fix: Flatten the tree, or merge a level into its parent.
  e.g. term 14 (Montmartre)
WARNING taxonomy.empty-term: 4 finding(s). Fix: Delete the term, or assign it to posts that need it.
  e.g. term 7 (Tutorials)
  e.g. term 9 (Reviews)
  e.g. term 25 (No Count)
  e.g. term 31 (Plugins)
WARNING taxonomy.missing-count: 1 finding(s). Fix: Re-export with a count for every term.
  e.g. term 25 (No Count)
WARNING taxonomy.near-duplicate: 1 finding(s). Fix: Merge the group into the canonical term and delete the duplicates.
  e.g. term 2 (SEO Tips)
WARNING taxonomy.over-categorized-post: 1 finding(s). Fix: Remove categories from the post until it is under the limit.
  e.g. post 103 (Too many categories)
WARNING taxonomy.over-tagged-post: 1 finding(s). Fix: Remove tags from the post until it is under the limit.
  e.g. post 101 (First post, no category)
WARNING taxonomy.reserved-slug: 1 finding(s). Fix: Rename the term so it does not reuse the default category slug.
  e.g. term 27 (Uncategorized Tag)
WARNING taxonomy.slug-collision: 2 finding(s). Fix: Give the term a different slug in one taxonomy, or move the posts to one of them.
  e.g. slug uncategorized
  e.g. slug guides
WARNING taxonomy.uncategorized-only-post: 2 finding(s). Fix: Assign the post a real category.
  e.g. post 101 (First post, no category)
  e.g. post 104 (Uncategorized only)
WARNING taxonomy.uncategorized-used: 1 finding(s). Fix: Assign the posts a real category and leave Uncategorized empty.
  e.g. term 1 (Uncategorized)
INFO taxonomy.missing-description: 1 finding(s). Fix: Write a short description for the category.
  e.g. term 26 (No Desc)
INFO taxonomy.single-post-term: 2 finding(s). Fix: Check whether the term earns its place, or merge it into a broader term.
  e.g. term 8 (News)
  e.g. term 24 (SEO Tips)
```

The posts file holds 5 posts. Post 101 has 11 tags
and Uncategorized as its only category, so it is
flagged twice. Post 103 has 4 categories. Post 104
has Uncategorized as its only category. Post 102 is
the boundary post: exactly 10 tags and exactly 3
categories, so it passes both limits. Post 105 is a
normal post and passes.

## Example: clean run

`examples/clean.csv` holds 2 categories and 2 tags
with sensible counts, valid slugs, and descriptions
on the categories. It passes with 0 findings. Note
there is no Uncategorized term at all: a count of 0
would be an empty term, and a count above 0 would
be Uncategorized in use, so a clean export either
omits it or keeps it out of the audit.

```bash
python3 wp_taxonomy_doctor.py examples/clean.csv --as-of 2026-12-10
```

```
wp-taxonomy-doctor 1.0.0
file: examples/clean.csv
as of: 2026-12-10
rows read: 4
terms: 4
terms by taxonomy: category 2, post_tag 2
post checks skipped (no posts file)

Findings: 0, errors: 0, warnings: 0, info: 0

Terms by taxonomy:
taxonomy          terms  empty single-post  total posts
category              2      0           0           20
post_tag              2      0           0           16

All terms clean.
```

## Example: warnings only

`examples/warnings-only.csv` holds 4 categories and
1 tag with three warnings and one info finding and
nothing else: an empty term, a slug collision plus a
category-tag collision on guides, and a single-post
term. That is 4 findings, 0 errors, 3 warnings, 1
info. It passes `--check` and fails
`--check --strict`, since --strict escalates the
single-post term to a warning.

```bash
python3 wp_taxonomy_doctor.py examples/warnings-only.csv --as-of 2026-12-10 --check
```

```
wp-taxonomy-doctor 1.0.0
file: examples/warnings-only.csv
as of: 2026-12-10
rows read: 5
terms: 5
terms by taxonomy: category 4, post_tag 1
post checks skipped (no posts file)

Findings: 4, errors: 0, warnings: 3, info: 1

Terms by taxonomy:
taxonomy          terms  empty single-post  total posts
category              4      1           1           14
post_tag              1      0           0            6

Empty terms:
term_id  name                         slug                 taxonomy
2        Archive                      archive              category

Findings:
WARNING taxonomy.category-tag-collision: 1 finding(s). Fix: Use the name as a category or a tag, not both, and merge the posts onto one.
  e.g. name guide
WARNING taxonomy.empty-term: 1 finding(s). Fix: Delete the term, or assign it to posts that need it.
  e.g. term 2 (Archive)
WARNING taxonomy.slug-collision: 1 finding(s). Fix: Give the term a different slug in one taxonomy, or move the posts to one of them.
  e.g. slug guides
INFO taxonomy.single-post-term: 1 finding(s). Fix: Check whether the term earns its place, or merge it into a broader term.
  e.g. term 3 (Drafts)
```

Exit code 0 with `--check`, exit code 1 with
`--check --strict`.

## Example: flag variations

Auditing only the tags skips every cross-taxonomy
check and the category checks, so the sample drops
to 2 warnings:

```bash
python3 wp_taxonomy_doctor.py examples/sample.csv --as-of 2026-12-10 --taxonomy post_tag
```

```
Findings: 2, errors: 0, warnings: 2, info: 0
```

Escalating empty terms and missing descriptions
moves 4 empty terms to errors and the missing
description to a warning, and --strict escalates
the 2 single-post terms as well:

```bash
python3 wp_taxonomy_doctor.py examples/sample.csv --as-of 2026-12-10 --empty-error --require-descriptions --check --strict
```

```
Findings: 26, errors: 15, warnings: 11, info: 0
```

Lowering the depth cap to 2 flags Paris as well,
since it sits at depth 3:

```bash
python3 wp_taxonomy_doctor.py examples/sample.csv --as-of 2026-12-10 --max-depth 2
```

```
Findings: 27, errors: 11, warnings: 13, info: 3
```

Lowering the tag cap to 5 flags the boundary post
102 as well, since it has exactly 10 tags:

```bash
python3 wp_taxonomy_doctor.py examples/sample.csv --as-of 2026-12-10 --posts examples/posts.csv --max-tags 5
```

```
Findings: 31, errors: 11, warnings: 17, info: 3
```

Hiding the merge groups table keeps the
near-duplicate finding but drops the table:

```bash
python3 wp_taxonomy_doctor.py examples/sample.csv --as-of 2026-12-10 --no-merge-suggest
```

```
Findings: 26, errors: 11, warnings: 12, info: 3
```

To look for possible typos such as `WordPress Tips`
and `Wordpress Tipz`, run:

```bash
python3 wp_taxonomy_doctor.py examples/sample.csv --fuzzy
```

The sample keeps its 26 original findings and adds
four warnings: Cycle A and Cycle B, plus the three
pairs among Tri A, Tri B and Tri C. These are distinct
terms, which is why fuzzy matching is off by default.
The **Fuzzy suggestions** section lists the pairs for
review, not as merge groups. With `--json`, each entry
in `fuzzy_suggestions` includes the taxonomy, both
term IDs and names, and the edit distance.

## Flags

```bash
python3 wp_taxonomy_doctor.py terms.csv [options]
```

| Flag | Default | Meaning |
| ---- | ------- | ------- |
| `terms.csv` | required | Terms CSV to audit |
| `--json` | off | Emit JSON instead of text, with the same summary counts, grouped and detailed findings, merge groups, empty terms, orphan and cycle rows, and post problems |
| `--check` | off | Exit 1 when any error is found |
| `--strict` | off | With `--check`, also exit 1 on warnings, and escalate single-post terms to warnings |
| `--out` | none | Write the report to a file instead of stdout |
| `--as-of` | today | Date shown in the report header; changes no check |
| `--posts` | none | Posts CSV (post_id, post_title, categories, tags) enabling the three post checks |
| `--taxonomy` | all | Audit only one taxonomy, for example post_tag |
| `--max-tags` | 10 | Tags per post above which a post counts as over-tagged |
| `--max-categories` | 3 | Categories per post above which a post counts as over-categorized |
| `--max-depth` | 3 | Depth in edges from top-level above which a term counts as too deep |
| `--empty-error` | off | Escalate empty terms to errors |
| `--require-descriptions` | off | Escalate missing category descriptions to warnings |
| `--merge-suggest` | on | Print the merge groups table |
| `--no-merge-suggest` | off | Hide the merge groups table |
| `--fuzzy` | off | Suggest similar names separately from exact merge groups |

Exit codes: 0 means the audit ran and, with `--check`,
no error was found; 1 means `--check` found an error
(or a warning with `--strict`); 2 means the input,
a flag value, or the `--posts` file could not be read,
a required column is missing, or a count is not a
whole number.

## Judgment calls

* Name normalization lowercases the name, strips
  leading and trailing whitespace, replaces hyphens
  and underscores with a space, collapses internal
  whitespace, then strips a trailing s from each
  word unless the word ends in ss, so "SEO Tips",
  "seo-tips", "seo tips", and "SEO Tip" all
  normalize to "seo tip", while "guides" and
  "guide-posts" stay different ("guide" versus
  "guide post"). The per-word plural strip can
  collide words that are not plurals, for example
  "news" normalizes to "new"; that is a known
  limitation of the simple rule.
* `--fuzzy` compares distinct, nonempty normalized
  names within each taxonomy. It counts up to two
  character insertions, deletions or substitutions
  (Levenshtein distance). Each exact group contributes
  only its canonical term, even with `--no-merge-suggest`.
* A duplicate slug is the same slug twice in one
  taxonomy, compared case-insensitively, so
  "seo-tips" and "SEO-Tips" in the same taxonomy
  are one duplicate-slug error after lowercase
  normalization, and the uppercase one is also an
  invalid-slug error. Empty slugs are excluded from
  duplicate and collision grouping, since they are
  already invalid-slug errors.
* A near-duplicate merge group is two or more terms
  in one taxonomy with the same normalized name key
  but different term ids. The canonical term is the
  one with the highest post count, ties break by
  lowest term id, and the combined post count is the
  sum of the group. A term whose name has surrounding
  whitespace still joins its merge group, since
  normalization trims it.
* A slug collision is the same slug in two different
  taxonomies, compared case-insensitively, one
  warning per slug. A category-tag collision is the
  same normalized name used as both a category and a
  tag, one warning per name, so a "guides" category
  and a "guides" tag produce both a slug collision
  and a category-tag collision, while "guides" and
  "guide-posts" produce neither.
* An empty term is a term with a count of 0. A
  single-post term is a term with a count of exactly
  1, info by default and warning with --strict. A
  blank count is treated as 0 with a
  taxonomy.missing-count warning, while a count that
  is not a whole number is a usage error, exit code
  2, since the export cannot be trusted. A negative
  count is also a usage error, exit code 2.
* The default category is the category term with the
  slug uncategorized and the lowest term id. It is
  flagged by taxonomy.uncategorized-used when its
  count is greater than 0, and it is the one term
  exempt from taxonomy.reserved-slug. Any other term
  using the slug uncategorized, in any taxonomy, is
  a reserved-slug warning.
* An orphaned child is a term whose parent id is set
  but no row has that term id. An empty parent id
  means top-level and is never an orphan. A
  self-parent term (parent id equal to its own term
  id) is an error, not a cycle, and the cycle walk
  stops at a self-parent link. A parent cycle is
  reported once per cycle, listing term ids in order
  starting from the lowest term id in the cycle, for
  example "17 -> 18 -> 17". A chain that leads into
  a cycle reports the cycle once, not once per term
  in the chain.
* Depth counts edges from a top-level term, so a
  direct child of a top-level term has depth 1. A
  term deeper than --max-depth (default 3) warns, so
  depth exactly 3 passes and depth 4 fails. Depth is
  computed for every term with a resolvable parent
  chain, in any taxonomy, not only categories, since
  custom taxonomies can be hierarchical too. A term
  in a cycle, a self-parent term, or a term whose
  chain leads into a cycle has no defined depth and
  skips the check. An orphaned child counts as depth
  1, one edge to a parent that does not exist.
* A missing description is a category term with a
  blank description, info by default and warning
  with --require-descriptions. Tags and custom
  taxonomies are never flagged, since descriptions
  are rarely written for them.
* A taxonomy value is category, post_tag, or any
  custom taxonomy slug (letters, digits, underscore,
  hyphen). An empty taxonomy is a
  taxonomy.missing-taxonomy error. A taxonomy value
  containing spaces or uppercase letters is a
  taxonomy.invalid-taxonomy error. Other characters
  are not checked, since the export is trusted to
  carry real taxonomy slugs.
* Parent resolution is by term id only, in any
  taxonomy. The optional parent_slug column is
  accepted and ignored, since parent id is
  authoritative and slugs can repeat across
  taxonomies.
* Post checks need a posts CSV with post id,
  categories, and tags columns, where categories and
  tags are semicolon-separated slugs. A post with
  more than --max-tags (default 10) tags warns, so
  exactly 10 tags passes and 11 fails; a post with
  more than --max-categories (default 3) categories
  warns, so exactly 3 passes and 4 fails; a post
  whose only category is uncategorized warns. A post
  with an empty categories list is not flagged as
  uncategorized-only, since the export says nothing
  about its category. Post slugs are not checked
  against the terms export, since a posts export can
  predate the terms export. Without --posts the three
  post checks are skipped with the note "post checks
  skipped (no posts file)". With --taxonomy, the post
  checks run only for the matching kind: post_tag
  runs the tag check only, category runs the
  category checks only, and any other taxonomy runs
  none.
* --taxonomy filters the terms before any check runs,
  so cross-taxonomy checks cannot fire when only one
  taxonomy is audited. Rows read still counts the
  whole file, while terms counts the filtered set.
* A duplicate term id is a
  taxonomy.duplicate-term-id error, one per extra
  row, and both rows are still audited. Parent
  lookups use the first row with a given term id.
* Rows with the wrong number of fields, no term id,
  a term id that is not a whole number, or a blank
  name are reported as bad-data errors and skipped,
  one finding each, so one bad row never crashes the
  run. A row with a blank slug is kept and flagged
  as an invalid slug.
* Only term_id, name, slug, taxonomy, and count are
  required. The other columns are optional, and the
  checks that need a missing column are skipped.
  Header names match case-insensitively after
  trimming, and the WP All Export variants Term ID,
  Term Name, Term Slug, Taxonomy, Count, Parent ID,
  Parent Slug, Description, and Created Date are
  accepted alongside the canonical lowercase names.
* --as-of only appears in the report header; it
  changes no check. A date-only value means the
  export date it labels.
* Findings are grouped by severity and code in the
  text report, with a count, a one-line fix, and up
  to 5 example subjects, since a site can have
  hundreds of empty terms and listing each one would
  bury the merge groups, the empty-terms table, and
  the orphan and cycle table that carry the detail.
  The JSON report carries both the grouped list and
  the full detail list.

## Tests

102 tests, covering name normalization (the four SEO
variants collide, guides and guide-posts do not, ss
endings are kept), optional fuzzy suggestions, every
check, the boundary cases
(a count of exactly 0 flags empty-term and exactly 1
flags single-post-term as info, a post with exactly
10 tags passes and 11 fails, exactly 3 categories
passes and 4 fails, depth exactly 3 passes and depth
4 fails, seo-tips and SEO-Tips count as one
duplicate-slug error, "SEO Tips", "seo-tips",
"seo tips", and "SEO Tip" form one merge group with
canonical term 2, an empty parent id is top-level
while parent id 999 is an orphan error, a
self-parent is an error and not a cycle, a two-term
cycle and a three-term cycle are each reported once
with the full path, an uppercase slug and a slug
with a space are invalid-slug errors while
seo-tips-2 passes, a name with surrounding spaces is
a whitespace-name error and still joins its merge
group, a blank count is treated as 0 with a
missing-count warning, post checks are skipped with
the note when --posts is absent, --taxonomy post_tag
audits tags only, BOM, CRLF, and quoted commas parse,
and Uncategorized with a count of 0 is not flagged
while a count of 5 is flagged), malformed rows, the
sample files with their exact counts, the flag
variations with their exact counts, the JSON output
mirroring the text output, the WP All Export header
variants matching the canonical headers, and the
CLI exit codes.

```bash
python3 -m unittest discover -s tests
```
