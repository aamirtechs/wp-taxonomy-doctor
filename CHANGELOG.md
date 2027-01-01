# Changelog

## Unreleased

* Add `--fuzzy` to the CLI and browser demo. The
  `taxonomy.fuzzy-near-duplicate` warning flags
  distinct normalized names one or two edits apart
  in the same taxonomy. Suggestions appear separately
  in the text report and in `fuzzy_suggestions` in
  JSON, without changing the exact merge groups.
* Accept the WP All Export term header variants
  `Term ID`, `Term Name`, `Term Slug`, `Taxonomy`,
  `Count`, `Parent ID`, `Parent Slug`, `Description`,
  and `Created Date` as aliases for the canonical
  `term_id`, `name`, `slug`, `taxonomy`, `count`,
  `parent_id`, `parent_slug`, `description`, and
  `created_date` headers. Matching is case-insensitive
  after trimming, and the canonical lowercase names
  keep working, so a raw WP All Export works without
  renaming the header row.

## 1.0.0 - 2026-12-10

Initial release.

* WordPress terms and taxonomy audit over a
  terms CSV export: duplicate slugs in one
  taxonomy (case-insensitive), the same slug in
  two taxonomies, near-duplicate names reported
  as merge groups with a suggested canonical
  term, the same name used as both a category
  and a tag, empty terms, single-post terms,
  the default Uncategorized category still in
  use, orphaned child terms, self-parent terms,
  parent cycles reported once each with the
  full path, invalid slugs, names with
  surrounding whitespace, hierarchies deeper
  than --max-depth (default 3), categories with
  no description, non-default terms reusing the
  reserved uncategorized slug, blank counts,
  missing and invalid taxonomies, plus bad
  data. With an optional posts CSV: posts with
  too many tags (--max-tags, default 10), posts
  with too many categories (--max-categories,
  default 3), and posts whose only category is
  Uncategorized.
* Report sections: header block (name, version,
  file, rows read, terms by taxonomy, as-of);
  counts table (taxonomy, terms, empty terms,
  single-post terms, total posts assigned);
  merge groups table (canonical term name,
  slug, and count, duplicate terms, combined
  post count); empty terms table; orphan and
  cycle table (term id, name, problem, parent
  id or cycle path); over-tagged posts table
  (only with --posts); findings list grouped by
  severity and code, with a count, a one-line
  fix, and up to 5 example rows.
* Thresholds are strict: a count of exactly 0
  flags an empty term and exactly 1 flags a
  single-post term, a post with exactly 10 tags
  passes and 11 fails, exactly 3 categories
  passes and 4 fails, depth exactly 3 passes
  and depth 4 fails.
* Judgment calls: name normalization lowercases,
  strips surrounding whitespace, replaces
  hyphens and underscores with a space,
  collapses internal whitespace, then strips a
  trailing s from each word unless the word
  ends in ss, so "SEO Tips", "seo-tips",
  "seo tips", and "SEO Tip" all normalize to
  "seo tip", while "guides" and "guide-posts"
  stay different; the canonical term of a merge
  group has the highest count, ties break by
  lowest term id; the default category is the
  category term with the slug uncategorized and
  the lowest term id, and it is the one term
  exempt from the reserved-slug check; an empty
  parent id means top-level and is never an
  orphan, a self-parent is an error and not a
  cycle, a parent cycle is reported once per
  cycle starting from its lowest term id, depth
  counts edges from top-level and is undefined
  for terms in or leading into a cycle, an
  orphaned child counts as depth 1; missing
  descriptions are info by default and warning
  with --require-descriptions, and tags and
  custom taxonomies are never flagged; parent
  resolution is by term id only and the optional
  parent_slug column is accepted and ignored;
  a post with an empty categories list is not
  flagged as uncategorized-only; post slugs are
  not checked against the terms export; with
  --taxonomy the post checks run only for the
  matching kind; a blank count is treated as 0
  with a missing-count warning while a count
  that is not a whole number is a usage error,
  exit code 2; --as-of only appears in the
  report header and changes no check.
* Data quality checks: malformed rows, term ids
  that are not whole numbers, blank names,
  duplicate term ids, non-integer parent ids,
  and malformed post rows. A bad row is
  reported and skipped, one finding each, so
  one bad row never crashes the run. A UTF-8
  BOM header, CRLF line endings, and quoted
  commas inside descriptions all parse.
* Text and --json output, --out file output,
  --as-of, --posts, --taxonomy, --max-tags,
  --max-categories, --max-depth, --empty-error,
  --require-descriptions, --merge-suggest, and
  --no-merge-suggest flags, and a --check CI
  gate that exits 1 on errors (and on warnings
  with --strict).
* Zero dependencies, Python 3.9 or newer.
