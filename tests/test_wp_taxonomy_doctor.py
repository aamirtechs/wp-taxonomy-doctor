"""Tests for wp_taxonomy_doctor."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wp_taxonomy_doctor as doctor

HEADER = ("term_id,name,slug,taxonomy,count,parent_id,parent_slug,"
          "description,created_date\n")
POSTS_HEADER = "post_id,post_title,categories,tags\n"
EXAMPLES = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "examples")


def term_row(term_id, name, slug, taxonomy, count, parent_id="",
             parent_slug="", description="Some description",
             created="2024-01-01"):
    """Build one terms CSV row."""
    return "%s,%s,%s,%s,%s,%s,%s,%s,%s\n" % (
        term_id, name, slug, taxonomy, count, parent_id, parent_slug,
        description, created)


def post_row(post_id, title, categories, tags):
    """Build one posts CSV row."""
    return "%s,%s,%s,%s\n" % (post_id, title, categories, tags)


def audit_terms(csv_text, posts_text=None, **kwargs):
    """Parse and audit terms CSV text, returning findings and summary."""
    terms, findings, rows_read = doctor.parse_terms(
        io.StringIO(csv_text))
    posts = None
    if posts_text is not None:
        posts, post_findings = doctor.parse_posts(
            io.StringIO(posts_text))
        findings.extend(post_findings)
    terms_by_id = {}
    for term in terms:
        if term["term_id"] not in terms_by_id:
            terms_by_id[term["term_id"]] = term
    groups = doctor.merge_groups(terms)
    cycles = doctor.find_cycles(terms_by_id)
    audit_findings, post_problems = doctor.audit(
        terms, posts, groups, cycles, terms_by_id, **kwargs)
    findings.extend(audit_findings)
    summary = doctor.summarize(
        terms, findings, rows_read, groups, cycles, posts,
        post_problems)
    return terms, findings, summary


def findings_by_rule(findings, rule):
    """Return the findings with one rule code."""
    return [item for item in findings if item.rule == rule]


def run_cli(argv, files):
    """Run the CLI in a temp dir with the given files, capturing stdout."""
    with tempfile.TemporaryDirectory() as tmp:
        paths = {}
        for name, content in files.items():
            path = os.path.join(tmp, name)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(content)
            paths[name] = path
        resolved = [paths.get(arg, arg) for arg in argv]
        output = io.StringIO()
        with redirect_stdout(output):
            code = doctor.main(resolved)
        return code, output.getvalue()


class TestNormalizeName(unittest.TestCase):
    """Name normalization for near-duplicate detection."""

    def test_four_variants_collide(self):
        """SEO Tips, seo-tips, seo tips, and SEO Tip share one key."""
        keys = {doctor.normalize_name(name) for name in (
            "SEO Tips", "seo-tips", "seo tips", "SEO Tip")}
        self.assertEqual(keys, {"seo tip"})

    def test_guides_and_guide_posts_differ(self):
        """guides and guide-posts are not a collision."""
        self.assertNotEqual(doctor.normalize_name("guides"),
                            doctor.normalize_name("guide-posts"))

    def test_underscore_is_a_separator(self):
        """seo_tips normalizes the same as seo tips."""
        self.assertEqual(doctor.normalize_name("seo_tips"), "seo tip")

    def test_ss_kept(self):
        """A word ending in ss keeps its s."""
        self.assertEqual(doctor.normalize_name("class"), "class")

    def test_whitespace_collapsed(self):
        """Internal whitespace collapses to one space."""
        self.assertEqual(doctor.normalize_name("SEO   Tips"), "seo tip")

    def test_surrounding_whitespace_trimmed(self):
        """Surrounding whitespace is trimmed before comparing."""
        self.assertEqual(doctor.normalize_name(" SEO Tips "), "seo tip")


class TestDuplicateSlug(unittest.TestCase):
    """Duplicate slug detection within one taxonomy."""

    def test_same_slug_same_taxonomy_is_error(self):
        """Two terms with one slug in one taxonomy are an error."""
        text = HEADER + term_row(1, "Guides", "guides", "category", 5)
        text += term_row(2, "More Guides", "guides", "category", 3)
        _, findings, _ = audit_terms(text)
        errors = findings_by_rule(findings, "taxonomy.duplicate-slug")
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].severity, "error")

    def test_same_slug_different_taxonomy_is_not_duplicate(self):
        """The same slug in two taxonomies is not a duplicate slug."""
        text = HEADER + term_row(1, "Guides", "guides", "category", 5)
        text += term_row(2, "guides", "guides", "post_tag", 3)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.duplicate-slug")),
            0)

    def test_uppercase_slug_matches_after_lowercase(self):
        """seo-tips and SEO-Tips count as one duplicate-slug error."""
        text = HEADER + term_row(1, "SEO Tips", "seo-tips", "category", 5)
        text += term_row(2, "Upper", "SEO-Tips", "category", 3)
        _, findings, _ = audit_terms(text)
        errors = findings_by_rule(findings, "taxonomy.duplicate-slug")
        self.assertEqual(len(errors), 1)

    def test_three_same_slugs_give_two_errors(self):
        """Three terms with one slug give two duplicate-slug errors."""
        text = HEADER
        for term_id in (1, 2, 3):
            text += term_row(term_id, "Guides %d" % term_id, "guides",
                             "category", 5)
        _, findings, _ = audit_terms(text)
        errors = findings_by_rule(findings, "taxonomy.duplicate-slug")
        self.assertEqual(len(errors), 2)

    def test_empty_slugs_not_grouped(self):
        """Two blank slugs are not a duplicate slug, only invalid slugs."""
        text = HEADER + term_row(1, "One", "", "category", 5)
        text += term_row(2, "Two", "", "category", 3)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.duplicate-slug")),
            0)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.invalid-slug")),
            2)


class TestSlugCollision(unittest.TestCase):
    """Slug collision across taxonomies."""

    def test_same_slug_two_taxonomies_warns(self):
        """One slug in two taxonomies is one slug-collision warning."""
        text = HEADER + term_row(1, "Guides", "guides", "category", 5)
        text += term_row(2, "guides", "guides", "post_tag", 3)
        _, findings, _ = audit_terms(text)
        warnings = findings_by_rule(findings, "taxonomy.slug-collision")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0].severity, "warning")

    def test_same_slug_one_taxonomy_does_not_collide(self):
        """One slug in one taxonomy only is not a collision."""
        text = HEADER + term_row(1, "Guides", "guides", "category", 5)
        text += term_row(2, "Guides 2", "guides-2", "category", 3)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.slug-collision")),
            0)


class TestNearDuplicate(unittest.TestCase):
    """Near-duplicate merge groups."""

    def test_four_names_form_one_group(self):
        """The four SEO variants form one merge group."""
        text = HEADER
        text += term_row(1, "SEO Tips", "seo-tips", "category", 42)
        text += term_row(2, "seo-tips", "seo-tips-2", "category", 12)
        text += term_row(3, "seo tips", "seo-tips-3", "category", 8)
        text += term_row(4, "SEO Tip", "seo-tip", "category", 3)
        _, findings, summary = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.near-duplicate")),
            1)
        group = summary["merge_groups"][0]
        self.assertEqual(group["canonical_term_id"], 1)
        self.assertEqual(group["combined_count"], 65)
        self.assertEqual(len(group["duplicates"]), 3)

    def test_canonical_is_highest_count(self):
        """The canonical term is the one with the highest count."""
        text = HEADER
        text += term_row(1, "SEO Tips", "seo-tips", "category", 5)
        text += term_row(2, "seo tips", "seo-tips-2", "category", 20)
        _, _, summary = audit_terms(text)
        self.assertEqual(summary["merge_groups"][0]["canonical_term_id"],
                         2)

    def test_canonical_tie_breaks_by_lowest_term_id(self):
        """Equal counts break the tie by lowest term id."""
        text = HEADER
        text += term_row(5, "SEO Tips", "seo-tips", "category", 10)
        text += term_row(3, "seo tips", "seo-tips-2", "category", 10)
        _, _, summary = audit_terms(text)
        self.assertEqual(summary["merge_groups"][0]["canonical_term_id"],
                         3)

    def test_same_name_different_taxonomy_is_no_group(self):
        """The same name in two taxonomies is not a merge group."""
        text = HEADER + term_row(1, "Guides", "guides", "category", 5)
        text += term_row(2, "Guides", "guides", "post_tag", 3)
        _, findings, summary = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.near-duplicate")),
            0)
        self.assertEqual(summary["merge_groups"], [])

    def test_whitespace_name_joins_group(self):
        """A name with surrounding spaces still joins its group."""
        text = HEADER + term_row(1, "SEO Tips", "seo-tips", "category", 5)
        text += term_row(2, " SEO Tips ", "seo-tips-2", "category", 3)
        _, findings, summary = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.near-duplicate")),
            1)
        self.assertEqual(summary["merge_groups"][0]["combined_count"], 8)

    def test_same_term_id_is_not_a_group(self):
        """Two rows with one term id do not form a merge group."""
        text = HEADER + term_row(1, "Guides", "guides", "category", 5)
        text += term_row(1, "Guides", "guides-2", "category", 3)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.near-duplicate")),
            0)


class TestFuzzySuggestions(unittest.TestCase):
    """Opt-in suggestions for distinct normalized names."""

    def test_typo_is_a_warning_only_with_fuzzy(self):
        text = HEADER
        text += term_row(1, "WordPress Tips", "tips", "post_tag", 4)
        text += term_row(2, "Wordpress Tipz", "tipz", "post_tag", 2)
        files = {"terms.csv": text}
        args = ["terms.csv", "--check", "--strict", "--json"]
        code, output = run_cli(args, files)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["findings"], 0)
        self.assertNotIn("fuzzy_suggestions", json.loads(output))

        code, output = run_cli(args + ["--fuzzy"], files)
        self.assertEqual(code, 1)
        report = json.loads(output)
        self.assertEqual(report["warnings"], 1)
        self.assertEqual(report["per_rule"], {"taxonomy.fuzzy-near-duplicate": 1})
        self.assertEqual(report["merge_groups"], [])
        self.assertEqual(report["fuzzy_suggestions"], [{
            "taxonomy": "post_tag", "term_ids": [1, 2],
            "names": ["WordPress Tips", "Wordpress Tipz"], "distance": 1}])

    def test_sample_preserves_exact_findings_and_adds_four_pairs(self):
        path = os.path.join(EXAMPLES, "sample.csv")
        _, output = run_cli([path, "--json"], {})
        original = json.loads(output)
        _, output = run_cli([path, "--json", "--fuzzy"], {})
        report = json.loads(output)
        self.assertEqual(report["findings_detail"][:26],
                         original["findings_detail"])
        self.assertEqual(report["merge_groups"], original["merge_groups"])
        self.assertEqual(report["findings"], 30)
        self.assertEqual(report["per_rule"]["taxonomy.fuzzy-near-duplicate"], 4)
        self.assertEqual([p["term_ids"] for p in report["fuzzy_suggestions"]],
                         [[17, 18], [19, 20], [19, 21], [20, 21]])
        _, output = run_cli([path, "--fuzzy", "--no-merge-suggest"], {})
        self.assertNotIn("Merge groups:", output)
        self.assertIn("Fuzzy suggestions:", output)
        self.assertIn("Cycle A", output)
        self.assertIn("Cycle B", output)

    def test_compare_each_key_once_within_its_taxonomy(self):
        text = HEADER
        text += term_row(1, "Guide", "guide", "category", 4)
        text += term_row(2, "Guides", "guides", "category", 8)
        text += term_row(3, "Glide", "glide", "category", 9)
        text += term_row(4, "Glider", "glider", "post_tag", 3)
        args = ["terms.csv", "--json", "--fuzzy"]
        _, output = run_cli(args, {"terms.csv": text})
        report = json.loads(output)
        self.assertEqual(report["merge_groups"][0]["canonical_term_id"], 2)
        self.assertEqual([p["term_ids"] for p in report["fuzzy_suggestions"]],
                         [[2, 3]])
        _, output = run_cli(args + ["--taxonomy", "post_tag"],
                            {"terms.csv": text})
        self.assertEqual(json.loads(output)["fuzzy_suggestions"], [])

    def test_two_edits_but_not_three(self):
        for name in ("abcde", "axd", "a"):
            with self.subTest(name=name):
                self.assertEqual(doctor.fuzzy_distance("abc", name), 2)
        self.assertGreater(doctor.fuzzy_distance("abc", "xyz"), 2)
        self.assertGreater(doctor.fuzzy_distance("abc", "abcdef"), 2)


class TestCategoryTagCollision(unittest.TestCase):
    """Category-tag collisions."""

    def test_guides_both_checks(self):
        """guides as category and tag is both checks 2 and 4."""
        text = HEADER + term_row(1, "Guides", "guides", "category", 5)
        text += term_row(2, "guides", "guides", "post_tag", 3)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.slug-collision")),
            1)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.category-tag-collision")), 1)

    def test_guides_vs_guide_posts_is_not_a_collision(self):
        """guides and guide-posts are not a category-tag collision."""
        text = HEADER + term_row(1, "Guides", "guides", "category", 5)
        text += term_row(2, "guide-posts", "guide-posts", "post_tag", 3)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.category-tag-collision")), 0)

    def test_different_slugs_same_name_still_collides(self):
        """The collision is by name, so different slugs still collide."""
        text = HEADER + term_row(1, "Guides", "guides-cat", "category", 5)
        text += term_row(2, "Guides", "guides-tag", "post_tag", 3)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.category-tag-collision")), 1)


class TestEmptyAndSinglePost(unittest.TestCase):
    """Empty terms and single-post terms."""

    def test_count_zero_flags_empty(self):
        """A count of exactly 0 flags an empty term."""
        text = HEADER + term_row(1, "Empty", "empty", "category", 0)
        _, findings, _ = audit_terms(text)
        warnings = findings_by_rule(findings, "taxonomy.empty-term")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0].severity, "warning")

    def test_count_one_flags_single_post_info(self):
        """A count of exactly 1 flags a single-post term as info."""
        text = HEADER + term_row(1, "One", "one", "category", 1)
        _, findings, _ = audit_terms(text)
        items = findings_by_rule(findings, "taxonomy.single-post-term")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].severity, "info")
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.empty-term")), 0)

    def test_empty_error_escalates(self):
        """--empty-error escalates empty terms to errors."""
        text = HEADER + term_row(1, "Empty", "empty", "category", 0)
        _, findings, _ = audit_terms(text, empty_error=True)
        errors = findings_by_rule(findings, "taxonomy.empty-term")
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].severity, "error")

    def test_strict_escalates_single_post(self):
        """--strict escalates single-post terms to warnings."""
        text = HEADER + term_row(1, "One", "one", "category", 1)
        _, findings, _ = audit_terms(text, strict=True)
        items = findings_by_rule(findings, "taxonomy.single-post-term")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].severity, "warning")


class TestUncategorized(unittest.TestCase):
    """Uncategorized in use and the reserved slug."""

    def test_uncategorized_with_posts_warns(self):
        """Uncategorized with 5 posts is flagged."""
        text = HEADER + term_row(1, "Uncategorized", "uncategorized",
                                 "category", 5)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.uncategorized-used")), 1)

    def test_uncategorized_with_zero_posts_passes(self):
        """Uncategorized with 0 posts is not flagged by check 7."""
        text = HEADER + term_row(1, "Uncategorized", "uncategorized",
                                 "category", 0)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.uncategorized-used")), 0)

    def test_tag_with_reserved_slug_warns(self):
        """A tag using the uncategorized slug is a reserved-slug warning."""
        text = HEADER + term_row(1, "Uncategorized", "uncategorized",
                                 "category", 0)
        text += term_row(2, "Uncategorized Tag", "uncategorized",
                         "post_tag", 3)
        _, findings, _ = audit_terms(text)
        warnings = findings_by_rule(findings, "taxonomy.reserved-slug")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0].subject, "term 2 (Uncategorized Tag)")

    def test_default_category_not_reserved(self):
        """The default category itself is not a reserved slug."""
        text = HEADER + term_row(1, "Uncategorized", "uncategorized",
                                 "category", 5)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.reserved-slug")),
            0)

    def test_second_category_with_reserved_slug_warns(self):
        """A second category with the uncategorized slug warns."""
        text = HEADER + term_row(1, "Uncategorized", "uncategorized",
                                 "category", 5)
        text += term_row(2, "Uncategorized 2", "uncategorized",
                         "category", 3)
        _, findings, _ = audit_terms(text)
        warnings = findings_by_rule(findings, "taxonomy.reserved-slug")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0].subject,
                         "term 2 (Uncategorized 2)")


class TestParents(unittest.TestCase):
    """Orphans, self-parents, and cycles."""

    def test_orphan_parent_999_is_error(self):
        """A parent id of 999 with no such term is an orphan error."""
        text = HEADER + term_row(1, "Child", "child", "category", 5,
                                 parent_id=999)
        _, findings, _ = audit_terms(text)
        errors = findings_by_rule(findings, "taxonomy.orphan-child")
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].severity, "error")

    def test_empty_parent_id_is_top_level(self):
        """An empty parent id means top-level, never an orphan."""
        text = HEADER + term_row(1, "Top", "top", "category", 5,
                                 parent_id="")
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.orphan-child")),
            0)

    def test_existing_parent_is_not_orphan(self):
        """A parent id that matches a term is not an orphan."""
        text = HEADER + term_row(1, "Parent", "parent", "category", 5)
        text += term_row(2, "Child", "child", "category", 3, parent_id=1)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.orphan-child")),
            0)

    def test_self_parent_is_error_not_cycle(self):
        """A self-parent is an error, not a cycle."""
        text = HEADER + term_row(1, "Loop", "loop", "category", 5,
                                 parent_id=1)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.self-parent")), 1)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.parent-cycle")),
            0)

    def test_two_term_cycle_reported_once(self):
        """A two-term cycle is one finding with the full path."""
        text = HEADER + term_row(1, "A", "a", "category", 5, parent_id=2)
        text += term_row(2, "B", "b", "category", 5, parent_id=1)
        _, findings, summary = audit_terms(text)
        errors = findings_by_rule(findings, "taxonomy.parent-cycle")
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].subject, "cycle 1 -> 2 -> 1")
        self.assertEqual(len(summary["orphans_cycles"]), 1)

    def test_three_term_cycle_reported_once(self):
        """A three-term cycle is one finding with the full path."""
        text = HEADER + term_row(1, "A", "a", "category", 5, parent_id=2)
        text += term_row(2, "B", "b", "category", 5, parent_id=3)
        text += term_row(3, "C", "c", "category", 5, parent_id=1)
        _, findings, _ = audit_terms(text)
        errors = findings_by_rule(findings, "taxonomy.parent-cycle")
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].subject, "cycle 1 -> 2 -> 3 -> 1")

    def test_chain_into_cycle_reports_cycle_once(self):
        """A chain leading into a cycle reports the cycle once."""
        text = HEADER + term_row(1, "A", "a", "category", 5, parent_id=2)
        text += term_row(2, "B", "b", "category", 5, parent_id=1)
        text += term_row(3, "Lead", "lead", "category", 5, parent_id=1)
        _, findings, _ = audit_terms(text)
        errors = findings_by_rule(findings, "taxonomy.parent-cycle")
        self.assertEqual(len(errors), 1)

    def test_invalid_parent_id_is_error(self):
        """A non-integer parent id is an error and treated as top-level."""
        text = HEADER + term_row(1, "Child", "child", "category", 5,
                                 parent_id="abc")
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.invalid-parent-id")), 1)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.orphan-child")),
            0)


class TestSlugs(unittest.TestCase):
    """Invalid slugs and whitespace names."""

    def test_uppercase_slug_is_error(self):
        """A slug with uppercase letters is an invalid-slug error."""
        text = HEADER + term_row(1, "Upper", "SEO-Tips", "category", 5)
        _, findings, _ = audit_terms(text)
        errors = findings_by_rule(findings, "taxonomy.invalid-slug")
        self.assertEqual(len(errors), 1)

    def test_space_slug_is_error(self):
        """A slug with a space is an invalid-slug error."""
        text = HEADER + term_row(1, "Space", "seo tips", "category", 5)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.invalid-slug")),
            1)

    def test_underscore_slug_is_error(self):
        """A slug with an underscore is an invalid-slug error."""
        text = HEADER + term_row(1, "Under", "seo_tips", "category", 5)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.invalid-slug")),
            1)

    def test_slug_with_number_suffix_passes(self):
        """seo-tips-2 is a valid slug."""
        text = HEADER + term_row(1, "Numbered", "seo-tips-2",
                                 "category", 5)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.invalid-slug")),
            0)

    def test_empty_slug_is_error(self):
        """A blank slug is an invalid-slug error."""
        text = HEADER + term_row(1, "No Slug", "", "category", 5)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.invalid-slug")),
            1)

    def test_whitespace_name_is_error(self):
        """A name with surrounding spaces is a whitespace-name error."""
        text = HEADER + term_row(1, " SEO Tips ", "seo-tips",
                                 "category", 5)
        _, findings, _ = audit_terms(text)
        errors = findings_by_rule(findings, "taxonomy.whitespace-name")
        self.assertEqual(len(errors), 1)


class TestDepth(unittest.TestCase):
    """Hierarchy depth."""

    def _chain(self, depth):
        """Build a category chain of the given depth, in edges."""
        text = HEADER
        text += term_row(1, "Top", "top", "category", 5)
        for level in range(1, depth + 1):
            text += term_row(1 + level, "Level %d" % level,
                             "level-%d" % level, "category", 5,
                             parent_id=level)
        return text

    def test_depth_three_passes(self):
        """A term at depth exactly 3 passes the default max-depth."""
        _, findings, _ = audit_terms(self._chain(3))
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.deep-hierarchy")),
            0)

    def test_depth_four_fails(self):
        """A term at depth 4 fails the default max-depth."""
        _, findings, _ = audit_terms(self._chain(4))
        warnings = findings_by_rule(
            findings, "taxonomy.deep-hierarchy")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0].subject, "term 5 (Level 4)")

    def test_max_depth_two_flags_depth_three(self):
        """--max-depth 2 flags a term at depth 3."""
        _, findings, _ = audit_terms(self._chain(3), max_depth=2)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.deep-hierarchy")),
            1)

    def test_cycle_terms_skip_depth(self):
        """Terms in a cycle have no defined depth and skip the check."""
        text = HEADER + term_row(1, "A", "a", "category", 5, parent_id=2)
        text += term_row(2, "B", "b", "category", 5, parent_id=1)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.deep-hierarchy")),
            0)

    def test_orphan_counts_as_depth_one(self):
        """An orphaned child counts as depth 1, not deep."""
        text = HEADER + term_row(1, "Child", "child", "category", 5,
                                 parent_id=999)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.deep-hierarchy")),
            0)


class TestDescriptions(unittest.TestCase):
    """Missing descriptions."""

    def test_category_without_description_is_info(self):
        """A category with no description is info by default."""
        text = HEADER + term_row(1, "No Desc", "no-desc", "category", 5,
                                 description="")
        _, findings, _ = audit_terms(text)
        items = findings_by_rule(
            findings, "taxonomy.missing-description")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].severity, "info")

    def test_require_descriptions_escalates(self):
        """--require-descriptions escalates missing descriptions."""
        text = HEADER + term_row(1, "No Desc", "no-desc", "category", 5,
                                 description="")
        _, findings, _ = audit_terms(text, require_descriptions=True)
        items = findings_by_rule(
            findings, "taxonomy.missing-description")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].severity, "warning")

    def test_tag_without_description_never_flagged(self):
        """A tag with no description is never flagged."""
        text = HEADER + term_row(1, "Tag", "tag", "post_tag", 5,
                                 description="")
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.missing-description")), 0)

    def test_custom_taxonomy_without_description_never_flagged(self):
        """A custom taxonomy term with no description is never flagged."""
        text = HEADER + term_row(1, "Type", "type", "product_type", 5,
                                 description="")
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.missing-description")), 0)


class TestPosts(unittest.TestCase):
    """Post checks with a posts CSV."""

    def _posts(self, tags, categories):
        """Build a one-post posts CSV."""
        return POSTS_HEADER + post_row(
            1, "Post", ";".join(categories), ";".join(tags))

    def test_ten_tags_pass(self):
        """A post with exactly 10 tags passes."""
        tags = ["tag-%d" % number for number in range(10)]
        _, findings, _ = audit_terms(
            HEADER + term_row(1, "Top", "top", "category", 5),
            self._posts(tags, ["top"]))
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.over-tagged-post")), 0)

    def test_eleven_tags_fail(self):
        """A post with 11 tags fails."""
        tags = ["tag-%d" % number for number in range(11)]
        _, findings, _ = audit_terms(
            HEADER + term_row(1, "Top", "top", "category", 5),
            self._posts(tags, ["top"]))
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.over-tagged-post")), 1)

    def test_three_categories_pass(self):
        """A post with exactly 3 categories passes."""
        _, findings, _ = audit_terms(
            HEADER + term_row(1, "Top", "top", "category", 5),
            self._posts(["one"], ["a", "b", "c"]))
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.over-categorized-post")), 0)

    def test_four_categories_fail(self):
        """A post with 4 categories fails."""
        _, findings, _ = audit_terms(
            HEADER + term_row(1, "Top", "top", "category", 5),
            self._posts(["one"], ["a", "b", "c", "d"]))
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.over-categorized-post")), 1)

    def test_uncategorized_only_post_warns(self):
        """A post whose only category is uncategorized warns."""
        _, findings, _ = audit_terms(
            HEADER + term_row(1, "Top", "top", "category", 5),
            self._posts(["one"], ["uncategorized"]))
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.uncategorized-only-post")), 1)

    def test_empty_categories_not_uncategorized_only(self):
        """A post with no categories is not uncategorized-only."""
        _, findings, _ = audit_terms(
            HEADER + term_row(1, "Top", "top", "category", 5),
            self._posts(["one"], []))
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.uncategorized-only-post")), 0)

    def test_max_tags_flag_changes_threshold(self):
        """--max-tags 5 flags a post with 6 tags."""
        tags = ["tag-%d" % number for number in range(6)]
        _, findings, _ = audit_terms(
            HEADER + term_row(1, "Top", "top", "category", 5),
            self._posts(tags, ["top"]), max_tags=5)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.over-tagged-post")), 1)

    def test_taxonomy_filter_limits_post_checks(self):
        """With --taxonomy post_tag only the tag check runs."""
        tags = ["tag-%d" % number for number in range(11)]
        _, findings, _ = audit_terms(
            HEADER + term_row(1, "Top", "top", "category", 5),
            self._posts(tags, ["a", "b", "c", "d"]),
            taxonomy_filter="post_tag")
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.over-tagged-post")), 1)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.over-categorized-post")), 0)


class TestCountsAndTaxonomy(unittest.TestCase):
    """Missing counts and taxonomy values."""

    def test_blank_count_is_zero_with_warning(self):
        """A blank count is treated as 0 with a missing-count warning."""
        text = HEADER + term_row(1, "No Count", "no-count", "category",
                                 "")
        terms, findings, _ = audit_terms(text)
        self.assertEqual(terms[0]["count"], 0)
        warnings = findings_by_rule(findings, "taxonomy.missing-count")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.empty-term")), 1)

    def test_missing_taxonomy_is_error(self):
        """An empty taxonomy is a missing-taxonomy error."""
        text = HEADER + term_row(1, "No Tax", "no-tax", "", 5)
        _, findings, _ = audit_terms(text)
        errors = findings_by_rule(
            findings, "taxonomy.missing-taxonomy")
        self.assertEqual(len(errors), 1)

    def test_uppercase_taxonomy_is_error(self):
        """A taxonomy with uppercase letters is an invalid-taxonomy error."""
        text = HEADER + term_row(1, "Bad Tax", "bad-tax", "Post_Tag", 5)
        _, findings, _ = audit_terms(text)
        errors = findings_by_rule(
            findings, "taxonomy.invalid-taxonomy")
        self.assertEqual(len(errors), 1)

    def test_taxonomy_with_space_is_error(self):
        """A taxonomy with a space is an invalid-taxonomy error."""
        text = HEADER + term_row(1, "Bad Tax", "bad-tax", "post tag", 5)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.invalid-taxonomy")), 1)

    def test_custom_taxonomy_valid(self):
        """A custom taxonomy slug with underscores is valid."""
        text = HEADER + term_row(1, "Type", "type", "product_type", 5)
        _, findings, _ = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.invalid-taxonomy")), 0)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.missing-taxonomy")), 0)


class TestBadData(unittest.TestCase):
    """Bad rows and bad values."""

    def test_duplicate_term_id_is_error(self):
        """A repeated term id is a duplicate-term-id error."""
        text = HEADER + term_row(1, "One", "one", "category", 5)
        text += term_row(1, "Two", "two", "category", 3)
        _, findings, summary = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.duplicate-term-id")), 1)
        self.assertEqual(summary["terms"], 2)

    def test_malformed_row_skipped(self):
        """A row with the wrong field count is skipped with an error."""
        text = HEADER + "1,Short,short\n"
        text += term_row(2, "Good", "good", "category", 5)
        _, findings, summary = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.malformed-row")),
            1)
        self.assertEqual(summary["terms"], 1)

    def test_invalid_term_id_skipped(self):
        """A row with a non-integer term id is skipped with an error."""
        text = HEADER + term_row("abc", "Bad", "bad", "category", 5)
        text += term_row(2, "Good", "good", "category", 5)
        _, findings, summary = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "taxonomy.invalid-term-id")), 1)
        self.assertEqual(summary["terms"], 1)

    def test_missing_name_skipped(self):
        """A row with a blank name is skipped with an error."""
        text = HEADER + term_row(1, "", "noname", "category", 5)
        text += term_row(2, "Good", "good", "category", 5)
        _, findings, summary = audit_terms(text)
        self.assertEqual(
            len(findings_by_rule(findings, "taxonomy.missing-name")),
            1)
        self.assertEqual(summary["terms"], 1)

    def test_non_integer_count_raises(self):
        """A count that is not a whole number is a usage error."""
        text = HEADER + term_row(1, "Bad", "bad", "category", "many")
        with self.assertRaises(ValueError):
            doctor.parse_terms(io.StringIO(text))

    def test_negative_count_raises(self):
        """A negative count is a usage error."""
        text = HEADER + term_row(1, "Bad", "bad", "category", -3)
        with self.assertRaises(ValueError):
            doctor.parse_terms(io.StringIO(text))

    def test_missing_required_column_raises(self):
        """A missing required column is a usage error."""
        text = "term_id,name,slug,taxonomy\n1,Bad,bad,category\n"
        with self.assertRaises(ValueError):
            doctor.parse_terms(io.StringIO(text))

    def test_empty_input_raises(self):
        """An empty input is a usage error."""
        with self.assertRaises(ValueError):
            doctor.parse_terms(io.StringIO(""))

    def test_malformed_post_row_skipped(self):
        """A malformed post row is skipped with an error."""
        posts = POSTS_HEADER + "1,Short\n"
        posts += post_row(2, "Good", "top", "one")
        _, post_findings = doctor.parse_posts(io.StringIO(posts))
        self.assertEqual(
            len(findings_by_rule(
                post_findings, "taxonomy.malformed-post-row")), 1)

    def test_posts_missing_column_raises(self):
        """A posts file missing a required column is a usage error."""
        posts = "post_id,post_title\n1,Post\n"
        with self.assertRaises(ValueError):
            doctor.parse_posts(io.StringIO(posts))


class TestParsing(unittest.TestCase):
    """CSV parsing edge cases."""

    def test_bom_header_parses(self):
        """A UTF-8 BOM header parses."""
        text = "\ufeff" + HEADER + term_row(1, "One", "one",
                                            "category", 5)
        terms, _, _ = audit_terms(text)
        self.assertEqual(len(terms), 1)
        self.assertEqual(terms[0]["name"], "One")

    def test_crlf_parses(self):
        """CRLF line endings parse."""
        text = HEADER.replace("\n", "\r\n") + term_row(
            1, "One", "one", "category", 5).replace("\n", "\r\n")
        terms, _, _ = audit_terms(text)
        self.assertEqual(len(terms), 1)

    def test_quoted_comma_in_description_parses(self):
        """A quoted comma inside a description parses."""
        text = HEADER + ('1,One,one,category,5,,,"Tips, tricks, and '
                         'checklists",2024-01-01\n')
        terms, _, _ = audit_terms(text)
        self.assertEqual(len(terms), 1)
        self.assertEqual(terms[0]["description"],
                         "Tips, tricks, and checklists")

    def test_extra_columns_ignored(self):
        """Extra columns are ignored."""
        text = ("term_id,name,slug,taxonomy,count,extra\n"
                "1,One,one,category,5,ignored\n")
        terms, _, _ = audit_terms(text)
        self.assertEqual(len(terms), 1)

    def test_wp_all_export_headers_match_canonical(self):
        """WP All Export headers give the same merge group as canonical."""
        variant = (
            "Term ID,Term Name,Term Slug,Taxonomy,Count,Parent ID,"
            "Parent Slug,Description,Created Date\n"
            "2,SEO Tips,seo-tips,category,42,,,Some description,"
            "2024-01-01\n"
            "3,seo-tips,seo-tips-2,category,12,,,Some description,"
            "2024-01-02\n"
            "4,seo tips,seo-tips-3,category,8,,,Some description,"
            "2024-01-03\n"
            "5,SEO Tip,seo-tip,category,3,,,Some description,"
            "2024-01-04\n")
        canonical = HEADER
        canonical += term_row(2, "SEO Tips", "seo-tips", "category", 42)
        canonical += term_row(3, "seo-tips", "seo-tips-2", "category", 12)
        canonical += term_row(4, "seo tips", "seo-tips-3", "category", 8)
        canonical += term_row(5, "SEO Tip", "seo-tip", "category", 3)
        _, _, variant_summary = audit_terms(variant)
        _, _, canonical_summary = audit_terms(canonical)
        self.assertEqual(variant_summary["merge_groups"],
                         canonical_summary["merge_groups"])
        group = variant_summary["merge_groups"][0]
        self.assertEqual(group["canonical_term_id"], 2)
        self.assertEqual(group["combined_count"], 65)

    def test_header_matching_ignores_case_and_whitespace(self):
        """Header matching is case-insensitive after trimming."""
        text = (
            " TERM ID , term NAME , TERM SLUG , TaXoNoMy , COUNT ,"
            " PARENT ID , PARENT SLUG , DESCRIPTION , CREATED DATE \n"
            "7,Guides,guides,category,5,,,,2024-01-01\n")
        terms, _, _ = audit_terms(text)
        self.assertEqual(terms[0]["term_id"], 7)
        self.assertEqual(terms[0]["name"], "Guides")
        self.assertEqual(terms[0]["slug"], "guides")
        self.assertEqual(terms[0]["taxonomy"], "category")
        self.assertEqual(terms[0]["count"], 5)
        self.assertEqual(terms[0]["created_date"], "2024-01-01")


class TestSummary(unittest.TestCase):
    """Summary counts and tables."""

    def test_counts_table(self):
        """The counts table sums posts per taxonomy."""
        text = HEADER + term_row(1, "A", "a", "category", 5)
        text += term_row(2, "B", "b", "category", 0)
        text += term_row(3, "C", "c", "post_tag", 1)
        _, _, summary = audit_terms(text)
        table = {row["taxonomy"]: row
                 for row in summary["counts_table"]}
        self.assertEqual(table["category"]["terms"], 2)
        self.assertEqual(table["category"]["empty"], 1)
        self.assertEqual(table["category"]["single_post"], 0)
        self.assertEqual(table["category"]["total_posts"], 5)
        self.assertEqual(table["post_tag"]["single_post"], 1)
        self.assertEqual(table["post_tag"]["total_posts"], 1)

    def test_grouped_findings_have_fix_and_examples(self):
        """Grouped findings carry a fix and up to 5 examples."""
        text = HEADER + term_row(1, "A", "a", "category", 0)
        text += term_row(2, "B", "b", "category", 0)
        _, _, summary = audit_terms(text)
        grouped = [entry for entry in summary["grouped_findings"]
                   if entry["code"] == "taxonomy.empty-term"]
        self.assertEqual(len(grouped), 1)
        self.assertEqual(grouped[0]["count"], 2)
        self.assertTrue(grouped[0]["fix"])
        self.assertEqual(len(grouped[0]["examples"]), 2)


class TestCli(unittest.TestCase):
    """CLI runs against the example files and exit codes."""

    def test_sample_exact_counts(self):
        """The sample file gives 26 findings, 11 errors, 12 warnings."""
        path = os.path.join(EXAMPLES, "sample.csv")
        with open(path, encoding="utf-8-sig") as handle:
            content = handle.read()
        code, output = run_cli(
            ["terms.csv", "--as-of", "2026-12-10"],
            {"terms.csv": content})
        self.assertEqual(code, 0)
        self.assertIn("rows read: 35", output)
        self.assertIn("terms: 35", output)
        self.assertIn(
            "Findings: 26, errors: 11, warnings: 12, info: 3", output)
        self.assertIn("post checks skipped (no posts file)", output)
        self.assertIn(
            "canonical: 2 SEO Tips (seo-tips, 42 posts), combined "
            "66 posts", output)
        self.assertIn("17 -> 18 -> 17", output)
        self.assertIn("19 -> 20 -> 21 -> 19", output)

    def test_sample_with_posts_exact_counts(self):
        """The sample with posts gives 30 findings, 16 warnings."""
        with open(os.path.join(EXAMPLES, "sample.csv"),
                  encoding="utf-8-sig") as handle:
            terms = handle.read()
        with open(os.path.join(EXAMPLES, "posts.csv"),
                  encoding="utf-8") as handle:
            posts = handle.read()
        code, output = run_cli(
            ["terms.csv", "--as-of", "2026-12-10", "--posts",
             "posts.csv"],
            {"terms.csv": terms, "posts.csv": posts})
        self.assertEqual(code, 0)
        self.assertIn(
            "Findings: 30, errors: 11, warnings: 16, info: 3", output)
        self.assertIn("posts checked: 5", output)
        self.assertIn("over-tagged", output)
        self.assertIn("over-categorized", output)

    def test_clean_zero_findings(self):
        """The clean file passes with 0 findings."""
        with open(os.path.join(EXAMPLES, "clean.csv"),
                  encoding="utf-8") as handle:
            content = handle.read()
        code, output = run_cli(
            ["terms.csv", "--as-of", "2026-12-10", "--check"],
            {"terms.csv": content})
        self.assertEqual(code, 0)
        self.assertIn("Findings: 0, errors: 0, warnings: 0, info: 0",
                      output)
        self.assertIn("All terms clean.", output)

    def test_warnings_only_check_and_strict(self):
        """Warnings-only passes --check and fails --check --strict."""
        with open(os.path.join(EXAMPLES, "warnings-only.csv"),
                  encoding="utf-8") as handle:
            content = handle.read()
        code, output = run_cli(
            ["terms.csv", "--as-of", "2026-12-10", "--check"],
            {"terms.csv": content})
        self.assertEqual(code, 0)
        self.assertIn(
            "Findings: 4, errors: 0, warnings: 3, info: 1", output)
        code, output = run_cli(
            ["terms.csv", "--as-of", "2026-12-10", "--check",
             "--strict"],
            {"terms.csv": content})
        self.assertEqual(code, 1)
        self.assertIn(
            "Findings: 4, errors: 0, warnings: 4, info: 0", output)

    def test_check_fails_on_sample(self):
        """--check exits 1 on the sample, which has errors."""
        with open(os.path.join(EXAMPLES, "sample.csv"),
                  encoding="utf-8-sig") as handle:
            content = handle.read()
        code, _ = run_cli(["terms.csv", "--check"],
                          {"terms.csv": content})
        self.assertEqual(code, 1)

    def test_missing_file_exits_two(self):
        """A missing terms file exits 2."""
        code, _ = run_cli(["terms.csv"], {})
        self.assertEqual(code, 2)

    def test_missing_posts_file_exits_two(self):
        """A missing posts file exits 2."""
        with open(os.path.join(EXAMPLES, "clean.csv"),
                  encoding="utf-8") as handle:
            content = handle.read()
        code, _ = run_cli(["terms.csv", "--posts", "posts.csv"],
                          {"terms.csv": content})
        self.assertEqual(code, 2)

    def test_non_integer_count_exits_two(self):
        """A count that is not a whole number exits 2."""
        text = HEADER + term_row(1, "Bad", "bad", "category", "many")
        code, _ = run_cli(["terms.csv"], {"terms.csv": text})
        self.assertEqual(code, 2)

    def test_json_mirrors_text_counts(self):
        """JSON output carries the same counts as the text output."""
        with open(os.path.join(EXAMPLES, "sample.csv"),
                  encoding="utf-8-sig") as handle:
            content = handle.read()
        code, output = run_cli(["terms.csv", "--json"],
                               {"terms.csv": content})
        self.assertEqual(code, 0)
        report = json.loads(output)
        self.assertEqual(report["findings"], 26)
        self.assertEqual(report["errors"], 11)
        self.assertEqual(report["warnings"], 12)
        self.assertEqual(report["info"], 3)
        self.assertEqual(len(report["findings_detail"]), 26)
        self.assertEqual(report["merge_groups"][0]["combined_count"],
                         66)
        self.assertEqual(report["terms_by_taxonomy"]["category"], 26)

    def test_out_writes_file(self):
        """--out writes the report to a file."""
        with open(os.path.join(EXAMPLES, "clean.csv"),
                  encoding="utf-8") as handle:
            content = handle.read()
        with tempfile.TemporaryDirectory() as tmp:
            terms_path = os.path.join(tmp, "terms.csv")
            out_path = os.path.join(tmp, "report.txt")
            with open(terms_path, "w", encoding="utf-8") as handle:
                handle.write(content)
            output = io.StringIO()
            with redirect_stdout(output):
                code = doctor.main(
                    [terms_path, "--out", out_path])
            self.assertEqual(code, 0)
            self.assertEqual(output.getvalue(), "")
            with open(out_path, encoding="utf-8") as handle:
                self.assertIn("All terms clean.", handle.read())

    def test_no_merge_suggest_hides_table(self):
        """--no-merge-suggest hides the table but keeps the finding."""
        with open(os.path.join(EXAMPLES, "sample.csv"),
                  encoding="utf-8-sig") as handle:
            content = handle.read()
        code, output = run_cli(
            ["terms.csv", "--no-merge-suggest"],
            {"terms.csv": content})
        self.assertEqual(code, 0)
        self.assertNotIn("Merge groups:", output)
        self.assertIn("taxonomy.near-duplicate", output)

    def test_taxonomy_post_tag_exact_counts(self):
        """--taxonomy post_tag audits tags only, 2 warnings."""
        with open(os.path.join(EXAMPLES, "sample.csv"),
                  encoding="utf-8-sig") as handle:
            content = handle.read()
        code, output = run_cli(
            ["terms.csv", "--as-of", "2026-12-10", "--taxonomy",
             "post_tag"],
            {"terms.csv": content})
        self.assertEqual(code, 0)
        self.assertIn("terms: 5", output)
        self.assertIn(
            "Findings: 2, errors: 0, warnings: 2, info: 0", output)

    def test_as_of_in_header(self):
        """--as-of appears in the report header."""
        with open(os.path.join(EXAMPLES, "clean.csv"),
                  encoding="utf-8") as handle:
            content = handle.read()
        _, output = run_cli(["terms.csv", "--as-of", "2026-12-10"],
                            {"terms.csv": content})
        self.assertIn("as of: 2026-12-10", output)


if __name__ == "__main__":
    unittest.main()
