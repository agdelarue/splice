from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from conftest import ROOT, VERSION, run_git
from delivery import specs as specs

PRODUCT = "docs/product-specs/export/reports.md"
TECHNICAL = "docs/technical-specs/export/reports.md"
INDEX = "docs/README.md"


def spec(
    *,
    kind: str = "product-spec",
    status: str = "approved",
    rid: str = "RPT-EXAMPLE-1",
    implements: tuple[str, ...] = (),
    dependencies: tuple[str, ...] = (),
    requirement: str | None = None,
    domain: str = "export",
) -> str:
    if requirement is None:
        requirement = f"""### {rid}: Outcome

WHEN an event occurs, the system SHALL report its outcome.

#### Scenario: accepted event

Given a valid event,
When it is accepted,
Then its outcome is reported.
"""
    return f"""---
type: {kind}
domain: {domain}
summary: "The documented behavior."
implements: {json.dumps(implements)}
depends_on: {json.dumps(dependencies)}
---

# Reports

## Reporting
Status: {status}

{requirement}"""


def index(domain: str = "project", body: str = "") -> str:
    return spec(kind="index", requirement="", domain=domain).replace("## Reporting\nStatus: approved", "") + body


def python_test(*ids: str) -> str:
    return f"""import pytest

@pytest.mark.spec({", ".join(repr(rid) for rid in ids)})
def test_outcome():
    assert report(event) == expected
"""


@pytest.mark.spec("EXI-ISO-1")
def test_spikes_never_supply_product_markers():
    spike = "explorations/spikes/export/format/"
    trial = {
        spike + "src/test_export.py": python_test("RPT-EXAMPLE-1"),
        spike + "src/export.test.ts": 'it("[spec:RPT-EXAMPLE-2]", () => {}); // [spec:bad]',
        spike + "data/test_invalid.py": "not valid syntax",
    }
    product = {"tests/test_export.py": python_test("RPT-EXAMPLE-3")}
    assert specs.test_markers(trial) == {}
    assert specs.unread_test_markers(trial) == []
    assert specs._marked_tests(trial) == specs._marked_ids(trial) == {}
    assert specs.test_markers(product | trial) == specs.test_markers(product) == {"RPT-EXAMPLE-3": set(product)}


@pytest.mark.spec("EXI-ISO-2")
def test_mixed_delivery_cannot_hide_an_experiment():
    path = "explorations/spikes/export/format/prototype.py"
    for kind in ("afk-deliver", "afk-fix", "afk-spec"):
        assert path in kind_errors(kind, {"service.py": "pass", path: "pass"}, {})[0]
        assert path in kind_errors(kind, {}, {path: "pass"})[0]


def changes(
    relation: str,
    subjects: tuple[str, ...],
    files: dict[str, str],
    before: dict[str, str],
    delta: str | None = None,
    no_spec_reason: str | None = None,
) -> list[str]:
    return specs.classification_change_errors(
        relation, subjects, delta, specs.catalog(files), specs.catalog(before), files, before, no_spec_reason
    )


def test_catalog_recognizes_product_and_technical_implementations() -> None:
    result = specs.catalog(
        {
            PRODUCT: spec(),
            TECHNICAL: spec(
                kind="technical-spec", rid="RPT-TECH-1", implements=("RPT-EXAMPLE-1",), dependencies=(PRODUCT,)
            ),
        }
    )
    assert result.errors == []
    assert set(result.requirements) == {"RPT-EXAMPLE-1", "RPT-TECH-1"}
    assert result.counts() == {"approved": 2, "implemented": 0}


@pytest.mark.spec("SPEC-DOC-2", "CHECK-DOC-2", "SPEC-CONFIG-1")
def test_cross_domain_and_domain_directory_documents_declare_their_domain() -> None:
    layout = specs.Layout("docs", "acme-app")

    def errors(path: str, text: str) -> list[str]:
        return specs.catalog({path: text}, layout, changed=[path]).errors

    assert errors(INDEX, index("acme-app")) == []
    assert any("root domain acme-app" in e for e in errors(INDEX, index("export")))
    assert any("root domain" in e for e in errors("docs/roadmap.md", index("export")))
    assert any("export/ domain directory" in e for e in errors(PRODUCT, spec(domain="other")))


@pytest.mark.spec("SPEC-CONFIG-1")
@pytest.mark.spec("CONFIG-SPECS-1", "CONFIG-SPECS-2")
def test_layout_follows_the_configured_root_and_repository_name() -> None:
    assert specs.layout_from({}, "My_Repo") == specs.Layout("docs", "my-repo")
    layout = specs.layout_from({"specs": {"root": "spec/", "domain": "core"}}, "ignored")
    assert layout == specs.Layout("spec", "core")
    assert layout.managed("spec/product-specs/x.md", "# X\n") and not layout.managed(PRODUCT, spec())
    assert specs.layout_from({"specs": {"domain": None}}, "123") == specs.Layout("docs", "project")
    for root in ("", "../docs", "/docs", "a//b"):
        with pytest.raises(specs.SpecError):
            specs.Layout(root)


@pytest.mark.spec("SPEC-DOC-1")
def test_only_schema_documents_spec_trees_and_root_documents_take_part() -> None:
    site = "---\nlayout: page\ntitle: Guide\n---\n\n# Guide\n"
    files = {
        "docs/guide.md": "# Guide\n",
        "docs/site.md": site,
        "docs/notes/plan.md": "plain\n",
        "README.md": "# App\n",
    }
    assert specs.catalog(files, changed=list(files)).documents == {}
    assert specs.catalog({"docs/roadmap.md": "---\ntype: index\n---\n"}, changed=["docs/roadmap.md"]).errors


@pytest.mark.spec("SPEC-ADOPT-1", "SPEC-ADOPT-2", "CHECK-LEGACY-1")
def test_unchanged_legacy_documents_are_reported_and_touched_ones_must_convert() -> None:
    legacy = "# Reports\n\nPlain prose without the schema.\n"
    before = {PRODUCT: legacy, INDEX: "# Docs\n"}
    current = specs.catalog(before, changed=[])
    assert current.errors == [] and current.legacy() == [INDEX, PRODUCT] and current.counts()["implemented"] == 0
    assert specs.link_errors(current, before) == [] and current.unproven({}) == []
    touched = {**before, PRODUCT: legacy + "More prose.\n"}
    errors = specs.catalog(touched, changed=specs.changed_paths(touched, before)).errors
    assert errors == [f"{PRODUCT}: missing YAML frontmatter (a changed document follows the spec schema)"]


def changes_on_conversion(old: str, new: str) -> list[str]:
    before, after = {PRODUCT: old}, {PRODUCT: new}
    current = specs.catalog(after, changed=specs.changed_paths(after, before))
    return [*current.errors, *specs.conformance_errors(current, specs.catalog(before), after, before)]


LEGACY = "| ID | Requirement |\n|---|---|\n| `RPT-EXAMPLE-1` | The documented legacy wording. |\n"


@pytest.mark.spec("SPEC-ADOPT-2", "SPEC-ADOPT-3", "CHECK-LEGACY-2")
def test_converting_a_legacy_document_preserves_its_requirements_without_new_proof() -> None:
    old = "# Reports\n\n## Reporting\n\n" + LEGACY
    assert specs.catalog({PRODUCT: old}).requirements["RPT-EXAMPLE-1"][0].legacy
    assert changes_on_conversion(old, spec(status="implemented", requirement=LEGACY)) == []
    altered = spec(status="implemented", requirement=LEGACY.replace("documented legacy", "altered legacy"))
    assert any("must be converted" in e for e in changes_on_conversion(old, altered))
    hidden = spec(status="implemented", requirement="The system SHALL add a new outcome.\n\n" + LEGACY)
    assert any("changed legacy feature must be converted" in e for e in changes_on_conversion(old, hidden))


@pytest.mark.spec("CHECK-CONF-3")
def test_conversion_preserves_split_legacy_prose_without_fabricated_ids() -> None:
    old = "# Contract\n\n## Reporting\n\nA historical invariant.\n\nAn independent invariant.\n"
    assert changes_on_conversion(old, spec(status="implemented", requirement="A historical invariant.\n")) == []
    new = spec(status="implemented", requirement="A new invariant.\n")
    assert changes_on_conversion(old, new) == [
        f"{PRODUCT}#reporting: new or changed feature must define requirement IDs"
    ]


def test_conversion_allows_relabelled_links() -> None:
    old = "# Contract\n\n## Reporting\n\nEvery [security proof](other.md#proof) stays navigable.\n"
    relocated = "Every [Reports](reports.md#proof) stays navigable."
    assert changes_on_conversion(old, spec(status="implemented", requirement=relocated)) == []
    narrowed = relocated.replace("Every", "Only selected")
    assert changes_on_conversion(old, spec(status="implemented", requirement=narrowed))


def test_specifies_must_be_docs_only_and_approved() -> None:
    subject = PRODUCT + "#reporting"
    files = {PRODUCT: spec()}
    assert changes("specifies", (subject,), files, {}) == []
    files["src/changed.py"] = "value = 1"
    files[PRODUCT] = spec(status="implemented")
    errors = changes("specifies", (), files, {})
    assert "specifies may change only docs/**: src/changed.py" in errors
    assert any("author approved" in error for error in errors)
    assert any("absent from Spec references" in error for error in errors)


def test_delivered_features_must_finish_implemented_and_authoring_targets_must_exist() -> None:
    files = {PRODUCT: spec()}
    assert changes("delivers", ("RPT-EXAMPLE-1",), files, files)
    assert changes("delivers", ("RPT-EXAMPLE-1",), {PRODUCT: spec(status="implemented")}, {}) == []
    assert changes("specifies", (PRODUCT + "#unknown",), files, files)


@pytest.mark.parametrize("path", ["Makefile", "web/package.json", ".github/workflows/check.yml", "image.png"])
def test_specifies_docs_only_rule_names_non_source_file_changes(path: str) -> None:
    old = {PRODUCT: spec(), path: specs._file_content(b"\xffold")}
    files = {PRODUCT: spec(), path: specs._file_content(b"\xffnew")}
    assert changes("specifies", (), files, old) == [f"specifies may change only docs/**: {path}"]


DELTA = spec(rid="RPT-NEW-1").split("# Reports\n\n", 1)[1]


def test_changes_must_apply_exactly_the_approved_delta() -> None:
    before = {TECHNICAL: spec(kind="technical-spec", rid="RPT-TECH-1").replace("## Reporting", "## Telemetry")}
    landed = {PRODUCT: spec(rid="RPT-NEW-1", status="implemented"), **before}
    assert changes("changes", ("RPT-NEW-1",), landed, before, DELTA) == []
    drift = {PRODUCT: spec(rid="RPT-NEW-1", status="implemented").replace("report its outcome", "log it"), **before}
    assert changes("changes", ("RPT-NEW-1",), drift, before, DELTA) == [
        f"{PRODUCT}#reporting: spec text differs from the approved delta"
    ]
    extra = {**landed, TECHNICAL: before[TECHNICAL].replace("outcome.", "result.")}
    assert changes("changes", ("RPT-NEW-1",), extra, before, DELTA) == [
        f"{TECHNICAL}#telemetry: spec change is outside the approved delta"
    ]
    appended = {TECHNICAL: before[TECHNICAL] + "\n" + DELTA.replace("Status: approved", "Status: implemented")}
    assert changes("changes", ("RPT-NEW-1",), appended, before, DELTA) == []
    assert changes("changes", ("RPT-NEW-1",), before, before, DELTA) == [
        "RPT-NEW-1: delivered feature must finish implemented",
        "Reporting: approved delta feature is missing",
    ]


def test_no_spec_must_not_change_specs_or_spec_marked_tests() -> None:
    test_path = "tests/unit/test_reports.py"
    before = {PRODUCT: spec(), test_path: python_test("RPT-EXAMPLE-1"), "src/app.py": "x = 1"}
    refactor = {**before, "src/app.py": "x = 2", test_path: before[test_path] + "\n\ndef test_other():\n    pass\n"}
    assert changes("no-spec", (), refactor, before) == []
    edited_spec = {**before, PRODUCT: spec().replace("outcome.", "result.")}
    assert changes("no-spec", (), edited_spec, before) == [f"no-spec must not change spec files: {PRODUCT}"]
    edited_test = {**before, test_path: before[test_path].replace("expected", "other")}
    assert changes("no-spec", (), edited_test, before) == [
        f"no-spec must not change spec-marked tests: {test_path}::test_outcome"
    ]


def structured(text: str) -> str:
    """Add a feature heading and Status line after every H2, as a structure-only migration would."""
    return text.replace("\n## ", "\n## Feature\nStatus: approved\n\n### Detail\n\n## ")


OLD_SPEC = """---
type: technical-spec
domain: export
summary: "Export contracts."
implements: []
depends_on: []
---

# Export

## Purpose

Exports keep the on-screen column order.

## Requirements

The exporter writes a header row and escapes delimiters in every value it writes.

```text
# a fenced example, not a heading
```
"""


def test_structure_only_may_add_headings_and_status_lines_to_an_old_spec() -> None:
    before = {TECHNICAL: OLD_SPEC}
    added = {TECHNICAL: structured(OLD_SPEC) + "\n\n## Appendix\nStatus: approved\n"}
    assert added[TECHNICAL] != OLD_SPEC
    assert changes("no-spec", (), added, before, no_spec_reason="structure-only") == []


@pytest.mark.spec("CHECK-CONF-3")
def test_structure_only_conformance_accepts_id_less_features_preserved_from_the_base_document() -> None:
    before = {TECHNICAL: OLD_SPEC}
    added = {TECHNICAL: OLD_SPEC.replace("\n## Requirements\n", "\n## Requirements\nStatus: implemented\n", 1)}
    current, previous = specs.catalog(added), specs.catalog(before)
    assert [f.requirements for f in current.documents[TECHNICAL].features] == [[]]

    def conformance(files: dict[str, str], *, structure_only: bool) -> list[str]:
        return specs.conformance_errors(specs.catalog(files), previous, files, before, structure_only=structure_only)

    refused = [f"{TECHNICAL}#requirements: new or changed feature must define requirement IDs"]
    assert conformance(added, structure_only=True) == []
    assert changes("no-spec", (), added, before, no_spec_reason="structure-only") == []
    assert conformance(added, structure_only=False) == refused
    reworded = {TECHNICAL: added[TECHNICAL].replace("every value it writes.", "every value. Reworded.")}
    assert conformance(reworded, structure_only=True) == refused


def test_structure_only_rejects_reworded_text_and_names_the_file() -> None:
    before = {PRODUCT: spec(), TECHNICAL: spec(kind="technical-spec", rid="RPT-TECH-1")}
    reworded = {**before, PRODUCT: structured(spec()).replace("report its outcome", "log it")}
    assert changes("no-spec", (), reworded, before, no_spec_reason="structure-only") == [
        f"structure-only may change only headings, Status lines and added frontmatter: {PRODUCT}"
    ]
    fenced = {PRODUCT: spec() + "\n```text\n# comment\n```\n"}
    edited_fence = {PRODUCT: fenced[PRODUCT].replace("# comment", "# other")}
    assert changes("no-spec", (), edited_fence, fenced, no_spec_reason="structure-only")
    added_spec = {**before, "docs/technical-specs/export/new.md": "# New\n"}
    assert changes("no-spec", (), added_spec, before, no_spec_reason="structure-only") == [
        "structure-only may change only headings, Status lines and added frontmatter: "
        "docs/technical-specs/export/new.md"
    ]


def test_structure_only_still_refuses_spec_marked_test_changes_and_other_reasons_any_spec_change() -> None:
    test_path = "tests/unit/test_reports.py"
    before = {PRODUCT: spec(), test_path: python_test("RPT-EXAMPLE-1")}
    edited_test = {**before, test_path: before[test_path].replace("expected", "other")}
    assert changes("no-spec", (), edited_test, before, no_spec_reason="structure-only") == [
        f"no-spec must not change spec-marked tests: {test_path}::test_outcome"
    ]
    restructured = {**before, PRODUCT: structured(spec())}
    for reason in ("refactor", "tests-only", "dependency", "message-wording", "non-spec-docs", "ci-repair"):
        assert changes("no-spec", (), restructured, before, no_spec_reason=reason) == [
            f"no-spec must not change spec files: {PRODUCT}"
        ]


@pytest.mark.parametrize(
    ("before", "after", "message"),
    [
        ("type: product-spec", "type: unknown", "type or domain"),
        ("domain: export", "domain: Export", "type or domain"),
        ('summary: "The documented behavior."', "summary: null", "scalar"),
        ("implements: []", "implements: RPT-1", "JSON"),
        ("implements: []", 'implements: ["RPT-1"]', "technical specs only"),
        ("depends_on: []", 'depends_on: ["x", "x"]', "duplicates"),
        ("domain: export", "domain: export\ndomain: other", "duplicate"),
        ("domain: export", "domain: export\nstatus: approved", "unknown"),
        ("domain: export\n", "", "exactly"),
        ("Status: approved", "Status: built", "status"),
        ("Status: approved", "\nStatus: approved", "immediately"),
        ("# Reports", "# Spec: Reports", "H1"),
        ("# Reports", "# Reports\n\n> **Status:** Approved", "lifecycle"),
        ("# Reports", "# Reports\n\n> Status: Draft", "lifecycle"),
    ],
)
@pytest.mark.spec("SPEC-DOC-2", "SPEC-DOC-8", "CHECK-DOC-1", "CHECK-DOC-3", "CHECK-REQ-1", "CHECK-REQ-5")
def test_catalog_rejects_malformed_metadata_and_feature_syntax(before: str, after: str, message: str) -> None:
    text = spec().replace(before, after)
    assert any(message in error for error in specs.catalog({PRODUCT: text}, changed=[PRODUCT]).errors)


def test_block_list_schema_and_empty_index_are_valid() -> None:
    text = spec(kind="technical-spec", rid="RPT-TECH-1").replace("implements: []", 'implements:\n  - "RPT-EXAMPLE-1"')
    assert specs.catalog({PRODUCT: spec(), TECHNICAL: text}).errors == []
    assert specs.catalog({INDEX: index()}).errors == []


@pytest.mark.parametrize(
    ("before", "after", "message"),
    [
        ("SHALL", "should", "SHALL"),
        ("WHEN an event occurs", "After an event", "EARS"),
        ("WHEN an event occurs", "IF an event occurs", "THEN"),
        ("When it is accepted,", "Upon acceptance,", "Given/When/Then"),
        ("Given a valid event,", "Given ", "Given/When/Then"),
    ],
)
@pytest.mark.spec("SPEC-DOC-2", "CHECK-REQ-3", "CHECK-REQ-4")
def test_converted_requirements_need_ears_and_complete_scenarios(before: str, after: str, message: str) -> None:
    assert any(message in error for error in specs.catalog({PRODUCT: spec().replace(before, after)}).errors)


@pytest.mark.spec("SPEC-DOC-2", "CHECK-REQ-4")
def test_missing_or_duplicate_scenarios_are_rejected() -> None:
    text = spec()
    assert any("scenarios" in error for error in specs.catalog({PRODUCT: text.split("#### Scenario:")[0]}).errors)
    text += "\n#### Scenario: accepted event\n\nGiven x\nWhen y\nThen z\n"
    assert any("uniquely" in error for error in specs.catalog({PRODUCT: text}).errors)


@pytest.mark.spec("SPEC-DOC-3", "CHECK-REQ-2")
def test_legacy_definition_collides_with_converted_definition_but_references_do_not() -> None:
    files = {PRODUCT: spec(), TECHNICAL: spec(kind="technical-spec", requirement=LEGACY)}
    assert any("duplicate requirement RPT-EXAMPLE-1" in error for error in specs.catalog(files).errors)
    files[TECHNICAL] = (
        spec(kind="technical-spec", rid="RPT-TECH-1")
        + """

## Related requirements

| Requirement | Governing spec |
|---|---|
| `RPT-EXAMPLE-1` | Product reference |
"""
    )
    assert specs.catalog(files).errors == []
    files[TECHNICAL] += "\n````markdown\n" + spec() + "\n````\n"
    assert specs.catalog(files).errors == []


@pytest.mark.parametrize("target", ["UNKNOWN-1", "RPT-TECH-1"])
@pytest.mark.spec("SPEC-DOC-4", "CHECK-REQ-5")
def test_implements_rejects_missing_and_technical_targets(target: str) -> None:
    files = {PRODUCT: spec(), TECHNICAL: spec(kind="technical-spec", rid="RPT-TECH-1", implements=(target,))}
    assert any("does not define a product" in error for error in specs.catalog(files).errors)


@pytest.mark.parametrize("target", [PRODUCT, "docs/missing.md", "../outside.md"])
@pytest.mark.spec("SPEC-DOC-4", "CHECK-REQ-5")
def test_depends_on_rejects_self_missing_and_outside_targets(target: str) -> None:
    assert any("depends_on" in error for error in specs.catalog({PRODUCT: spec(dependencies=(target,))}).errors)


@pytest.mark.spec("SPEC-MARK-1", "CHECK-MARK-1", "CHECK-MARK-2")
def test_markers_only_name_tests_and_not_comments_examples_or_assignments() -> None:
    files = {
        "tests/unit/test_outcome.py": python_test("RPT-EXAMPLE-1", "RPT-TECH-1"),
        "pkg/outcome_test.py": python_test("RPT-EXAMPLE-4"),
        "web/src/outcome.test.ts": """
// it("[spec:FAKE-1]", () => {});
/* test("[spec:FAKE-2]", () => {}); */
const example = "[spec:FAKE-3]";
const exampleCall = "it('[spec:FAKE-5]', () => {})";
describe("[spec:RPT-EXAMPLE-2] outcomes", () => {
  it("[spec:RPT-EXAMPLE-3] reports", () => expect(report(event)).toEqual(expected));
});
""",
        "scripts/helpers.py": python_test("FAKE-4"),
    }
    markers = specs.test_markers(files)
    assert set(markers) == {"RPT-EXAMPLE-1", "RPT-TECH-1", "RPT-EXAMPLE-2", "RPT-EXAMPLE-3", "RPT-EXAMPLE-4"}
    assert markers["RPT-TECH-1"] == {"tests/unit/test_outcome.py"}


@pytest.mark.spec("SPEC-MARK-1", "CHECK-MARK-1")
def test_invalid_python_marker_is_not_silently_ignored() -> None:
    with pytest.raises(specs.SpecError, match="literal strings"):
        specs.test_markers({"tests/test_outcome.py": python_test("RPT-1").replace("'RPT-1'", "variable")})


@pytest.mark.parametrize(
    "expression",
    [
        '/"a"/',
        "/don't/",
        r"/a\/b/",
        r"/[/'\"]+/gi",
        '/it("[spec:FAKE-1]")/',
        "value / divisor / count",
        'value / divisor; const pattern = /"a"/',
        '(() => { if (ready) /"a"/.test(value); })()',
    ],
)
@pytest.mark.spec("CHECK-MARK-2")
def test_js_markers_after_regular_expressions(expression: str) -> None:
    path = "web/src/outcome.test.ts"
    text = f"""expect({expression});
it("[spec:DE-X-1] renders", () => expect(render()).toBe(true));
"""
    assert specs.test_markers({path: text}) == {"DE-X-1": {path}}


@pytest.mark.spec("SPEC-MARK-2", "CHECK-MARK-2", "CHECK-MARK-3")
def test_unread_marker_text_reports_file_and_line_but_not_dynamic_unmarked_titles() -> None:
    path = "web/tests/outcome.spec.ts"
    text = """test(dynamicTitle, () => {});
test(`[spec:DE-X-1] ${name}`, () => {});
const example = "[spec:DE-X-2]";
// it("[spec:DE-X-3]", () => {});
test("[spec:DE-X-4] " + name, () => {});
test("[spec:bad]", () => {});
test("[spec:DE-X-5] renders", () => {});
"""
    assert specs.test_markers({path: text}) == {"DE-X-5": {path}}
    assert specs.unread_test_markers({path: text}) == [
        f"{path}:{line}: unread [spec: text (not a literal test-title marker)" for line in range(2, 7)
    ]
    assert specs.unread_test_markers({path: "test(dynamicTitle, () => {});"}) == []


@pytest.mark.spec("SPEC-MARK-3")
def test_untracked_non_ignored_test_files_count(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True, timeout=10)
    (tmp_path / ".gitignore").write_text("web/src/ignored.test.ts\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", ".gitignore"], check=True, capture_output=True, timeout=10)
    web = tmp_path / "web/src"
    web.mkdir(parents=True)
    (web / "new.test.ts").write_text('it("[spec:DE-X-1] renders", () => {});\n')
    (web / "ignored.test.ts").write_text('it("[spec:DE-X-2] ignored", () => {});\n')
    files = specs.git_files(tmp_path)
    assert "web/src/new.test.ts" in files
    assert "web/src/ignored.test.ts" not in files
    assert specs.test_markers(files) == {"DE-X-1": {"web/src/new.test.ts"}}


def test_js_marked_test_signatures_ignore_formatting_but_detect_changed_behavior() -> None:
    path = "web/src/outcome.test.ts"
    text = 'it("[spec:RPT-1] renders", () => expect(render()).toBe(true));'
    before = {path: text}
    formatted = {path: "\n// A comment\n" + text.replace("=>", "=>\n")}
    assert changes("no-spec", (), before, before) == []
    assert changes("no-spec", (), formatted, before) == []
    edited = {path: text.replace("true", "false")}
    assert changes("no-spec", (), edited, before) == [f"no-spec must not change spec-marked tests: {path}"]


@pytest.mark.spec("SPEC-CONF-1", "CHECK-CONF-1")
def test_new_implemented_feature_requires_markers_but_approved_and_historical_do_not() -> None:
    files = {PRODUCT: spec(status="implemented")}
    current = specs.catalog(files)
    assert any("no test marker" in error for error in specs.conformance_errors(current, specs.Catalog(), files, {}))
    assert specs.conformance_errors(current, current, files, files) == []
    assert specs.conformance_errors(specs.catalog({PRODUCT: spec()}), specs.Catalog(), {}, {}) == []
    assert current.unproven({}) == [
        {"document": PRODUCT, "feature": "Reporting", "requirements": ["RPT-EXAMPLE-1"]},
    ]
    assert current.unproven({"RPT-EXAMPLE-1": {"tests/test_x.py"}}) == []
    assert specs.catalog({PRODUCT: spec(status="implemented", requirement="Legacy contract prose.")}).unproven({}) == [
        {"document": PRODUCT, "feature": "Reporting", "requirements": []},
    ]


@pytest.mark.spec("SPEC-CONF-2", "CHECK-CONF-2", "SPEC-CONF-1", "CHECK-CONF-1")
def test_a_changed_implemented_feature_is_listed_for_review_without_requiring_changed_tests() -> None:
    test = "tests/unit/test_outcome.py"
    before = {PRODUCT: spec(status="implemented"), test: python_test("RPT-EXAMPLE-1")}
    after = {**before, PRODUCT: before[PRODUCT].replace("report its outcome", "publish its outcome")}
    listed = {"feature": f"{PRODUCT}#reporting", "status": "implemented", "requirements": ["RPT-EXAMPLE-1"]}
    report = specs.report(after, before, specs.LAYOUT)
    assert report["changed implemented features"] == [listed]
    assert specs.conformance_errors(specs.catalog(after), specs.catalog(before), after, before) == []
    after[PRODUCT] = after[PRODUCT].replace("Status: implemented", "Status: approved")
    assert specs.conformance_errors(specs.catalog(after), specs.catalog(before), after, before) == []
    assert specs.changed_implemented_features(specs.catalog(after), specs.catalog(before)) == [
        {**listed, "status": "approved"}
    ]
    assert specs.changed_implemented_features(specs.catalog(before), specs.catalog(before)) == []
    grandfathered = {PRODUCT: spec(status="implemented", requirement="Legacy contract prose.\n")}
    assert specs.changed_implemented_features(specs.catalog(before), specs.catalog(grandfathered)) == [listed]
    fenced = spec(status="implemented") + "\n```text\na b\n```\n\nSee [the guide](guide.md).\n"
    for old, new in (("a b", "a  b"), ("guide.md", "other.md")):
        changed = {PRODUCT: fenced.replace(old, new)}
        assert specs.changed_implemented_features(specs.catalog(changed), specs.catalog({PRODUCT: fenced})) == [listed]
        unmarked = specs.conformance_errors(specs.catalog(changed), specs.catalog({PRODUCT: fenced}), changed, {})
        assert unmarked == [f"{PRODUCT}: RPT-EXAMPLE-1 newly/changed implemented requirement has no test marker"]
    added = "\n### RPT-EXAMPLE-2: Export\n\nThe system SHALL export it.\n\n#### Scenario: export\n\nGiven a report,\n"
    after[PRODUCT] = before[PRODUCT] + added + "When exported,\nThen a file exists.\n"
    errors = specs.conformance_errors(specs.catalog(after), specs.catalog(before), after, before)
    assert errors == [f"{PRODUCT}: RPT-EXAMPLE-2 newly/changed implemented requirement has no test marker"]


def test_unchanged_legacy_rows_move_and_semantic_edit_requires_conversion() -> None:
    before = {PRODUCT: spec(status="implemented", requirement=LEGACY)}
    moved = "docs/product-specs/export/moved.md"
    after = {moved: before[PRODUCT]}
    assert specs.conformance_errors(specs.catalog(after), specs.catalog(before), after, before) == []
    after[moved] = after[moved].replace("documented legacy", "changed legacy")
    errors = specs.conformance_errors(specs.catalog(after), specs.catalog(before), after, before)
    assert any("must be converted" in e for e in errors)


@pytest.mark.spec("SPEC-MARK-1", "CHECK-MARK-1", "CHECK-MARK-2")
def test_js_parameterized_titles_and_class_markers_are_collected() -> None:
    files = {
        "web/src/outcome.test.ts": """
it.each([["a", "b"]])("[spec:RPT-1] checks %s", (a, b) => expect(a).toBe(b));
""",
        "tests/test_outcome.py": """
import pytest
@pytest.mark.spec("RPT-2")
class TestOutcome:
    def test_outcome(self):
        assert report(event) == expected
""",
    }
    assert set(specs.test_markers(files)) == {"RPT-1", "RPT-2"}


@pytest.mark.spec("SPEC-CONF-3", "CHECK-CONF-3")
@pytest.mark.parametrize("status", ["implemented", "approved"])
def test_new_features_cannot_evade_proof_by_omitting_ids(status: str) -> None:
    files = {PRODUCT: spec(status=status, requirement="An unstructured new behavior.")}
    current = specs.catalog(files)
    errors = specs.conformance_errors(current, specs.Catalog(), files, {})
    assert any("must define requirement IDs" in e for e in errors)
    assert specs.conformance_errors(current, current, files, files) == []


@pytest.mark.spec("SPEC-CONF-3", "CHECK-CONF-3", "SPEC-CONF-5", "CHECK-CONF-4")
@pytest.mark.parametrize("status", ["implemented", "approved"])
@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("The report report stays available.\n", "The report stays available.\n"),
        ("See [Reports](missing.md).\n", "See [Reports](reports.md).\n"),
        ("Reports stay available.\n\nObsolete commentary.\n", "Reports stay available.\n"),
    ],
)
def test_existing_unnumbered_features_allow_cleanup_pending_review(status: str, old: str, new: str) -> None:
    before = {PRODUCT: spec(status=status, requirement=old)}
    after = {PRODUCT: spec(status=status, requirement=new)}
    report = specs.report(after, before, specs.LAYOUT)
    assert specs.conformance_errors(specs.catalog(after), specs.catalog(before), after, before) == []
    assert report["changed unnumbered features"] == [{"feature": PRODUCT + "#reporting", "status": status}]
    assert report["changed implemented features"] == []
    assert changes("no-spec", (), after, before, no_spec_reason="structure-only") == []
    assert specs.catalog(after).requirements == {}
    assert specs.test_markers(after) == {}
    assert specs.changed_unnumbered_features(specs.catalog(before), specs.catalog(before)) == []


@pytest.mark.spec("SPEC-CONF-3", "CHECK-CONF-3", "SPEC-CONF-5", "CHECK-CONF-4")
def test_unnumbered_cleanup_cannot_change_status_or_remove_requirement_ids() -> None:
    before = {PRODUCT: spec(status="implemented", requirement="Historical prose.\n")}
    after = {PRODUCT: spec(status="approved", requirement="Historical prose corrected.\n")}
    errors = specs.conformance_errors(specs.catalog(after), specs.catalog(before), after, before)
    assert any("cleanup must keep its status" in error for error in errors)
    assert specs.changed_unnumbered_features(specs.catalog(after), specs.catalog(before)) == [
        {"feature": PRODUCT + "#reporting", "status": "approved"}
    ]
    numbered = {PRODUCT: spec(status="implemented")}
    errors = specs.conformance_errors(specs.catalog(after), specs.catalog(numbered), after, numbered)
    assert any("must define requirement IDs" in error for error in errors)


@pytest.mark.spec("SPEC-RUN-6")
def test_converted_unnumbered_feature_is_implemented_only_with_markers_for_all_requirements() -> None:
    before = {PRODUCT: spec(status="implemented", requirement="Reports stay available.\n")}
    converted = spec(status="implemented") + "\n### " + spec(rid="RPT-EXAMPLE-2").split("### ", 1)[1]
    after = {PRODUCT: converted, "tests/test_outcome.py": python_test("RPT-EXAMPLE-1")}
    candidate, previous = specs.catalog(after), specs.catalog(before)
    assert candidate.errors == []
    assert specs.conformance_errors(candidate, previous, after, before) == [
        f"{PRODUCT}: RPT-EXAMPLE-2 newly/changed implemented requirement has no test marker"
    ]
    after[PRODUCT] = converted.replace("Status: implemented", "Status: approved")
    assert specs.conformance_errors(specs.catalog(after), previous, after, before) == []
    after[PRODUCT] = converted
    after["tests/test_outcome.py"] = python_test("RPT-EXAMPLE-1", "RPT-EXAMPLE-2")
    assert specs.conformance_errors(specs.catalog(after), previous, after, before) == []
    assert specs.changed_unnumbered_features(specs.catalog(after), previous) == []


@pytest.mark.spec("SPEC-DOC-6", "CHECK-LINK-2")
def test_disconnected_index_cannot_manufacture_coverage() -> None:
    files = {
        PRODUCT: spec(),
        INDEX: index(),
        "docs/disconnected.md": index(
            body="\n- [Reports](product-specs/export/reports.md): The documented behavior.\n"
        ),
    }
    errors = specs.link_errors(specs.catalog(files), files)
    assert f"{PRODUCT}: missing index coverage" in errors


@pytest.mark.spec("SPEC-CONF-1", "CHECK-CONF-1")
def test_status_transition_requires_markers_for_every_requirement() -> None:
    second = "### RPT-EXAMPLE-2:" + spec(rid="RPT-EXAMPLE-2").split("### RPT-EXAMPLE-2:", 1)[1]
    before = {PRODUCT: spec() + "\n" + second}
    after = {
        PRODUCT: before[PRODUCT].replace("Status: approved", "Status: implemented"),
        "tests/test_outcome.py": python_test("RPT-EXAMPLE-1"),
    }
    errors = specs.conformance_errors(specs.catalog(after), specs.catalog(before), after, before)
    assert any("RPT-EXAMPLE-2" in e for e in errors)


@pytest.mark.spec("SPEC-DOC-5", "SPEC-DOC-6", "SPEC-DOC-7", "CHECK-LINK-1", "CHECK-LINK-2")
def test_link_resolution_anchors_labels_summaries_and_index_coverage() -> None:
    files = {
        PRODUCT: spec(),
        INDEX: index(
            body="\nSelf navigation: [Reports](#reports).\n"
            + "\nFraming references [Reports](product-specs/export/reports.md#reporting).\n"
            + "\n- [Reports](product-specs/export/reports.md): The documented behavior.\n"
        ),
    }
    errors = specs.link_errors(specs.catalog(files), files)
    assert not any("coverage" in e or "unresolved" in e or "summary" in e for e in errors)
    assert errors == [
        "docs/product-specs/: missing tree index",
        "docs/product-specs/export: missing domain index",
    ]
    missing_summary = {**files, INDEX: files[INDEX].replace(": The documented behavior.", "")}
    assert any("copy summary" in e for e in specs.link_errors(specs.catalog(missing_summary), missing_summary))
    files[PRODUCT] += "\n[Unknown](#absent)\n[Wrong](reports.md)\n[Implementation](../../../src/action.py)\n"
    files["src/action.py"] = "code"
    errors = specs.link_errors(specs.catalog(files), files)
    assert any("unresolved anchor" in e for e in errors)
    assert any("link label" in e for e in errors)
    assert any("code/test link" in e for e in errors)
    del files[INDEX]
    assert any("missing index coverage" in e for e in specs.link_errors(specs.catalog(files), files))


def test_seeded_indexes_pass_the_check() -> None:
    from conftest import TEMPLATE

    files = {
        str(path.relative_to(TEMPLATE)): path.read_text().replace("{{SPEC_DOMAIN}}", "acme")
        for path in (TEMPLATE / "docs").rglob("*.md")
    }
    assert len(files) == 4 and "docs/design-specs/README.md" in files
    report = specs.report(files, files, specs.Layout("docs", "acme"))
    assert report["errors"] == [] and report["legacy documents"] == []


def index_doc(title: str, domain: str, *entries: tuple[str, str, str]) -> str:
    """An index whose summary is the summary its own parent copies: Tree. for tree indexes, Domain. for domains."""
    summary = {"Documentation": "Root.", "Product specs": "Tree.", "Export": "Domain."}[title]
    lines = "".join(f"- [{label}]({target}): {text}\n" for label, target, text in entries)
    return (
        f'---\ntype: index\ndomain: {domain}\nsummary: "{summary}"\nimplements: []\ndepends_on: []\n---\n\n'
        f"# {title}\n\n{lines}"
    )


def commit(repo: Path, files: dict[str, str], message: str) -> None:
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-q", "-m", message)


@pytest.mark.spec("SPEC-CONF-1", "SPEC-RUN-1", "CHECK-CONF-1", "CHECK-OUT-1")
def test_cli_checks_the_branch_against_its_base_and_a_contract(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    indexes = {
        "docs/README.md": index_doc("Documentation", "project", ("Product specs", "product-specs/README.md", "Tree.")),
        "docs/product-specs/README.md": index_doc(
            "Product specs", "project", ("Export", "export/README.md", "Domain.")
        ),
        "docs/product-specs/export/README.md": index_doc(
            "Export", "export", ("Reports", "reports.md", "The documented behavior.")
        ),
    }
    commit(
        repo,
        {
            ".splice/config.json": json.dumps(
                {"schemaVersion": 1, "spliceVersion": VERSION, "specs": {"domain": "project"}}
            )
        },
        "kit",
    )
    commit(repo, {**indexes, PRODUCT: spec()}, "specs")
    run_git(repo, "push", "-q", "origin", "main")
    run_git(repo, "checkout", "-q", "-b", "work")
    monkeypatch.chdir(repo)
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)

    def check(*args: str) -> tuple[int, dict[str, object]]:
        code = specs.main(list(args))
        return code, json.loads(capsys.readouterr().out)

    code, output = check()
    assert code == 0 and output["errors"] == [] and output["counts"] == {"approved": 1, "implemented": 0}
    commit(repo, {PRODUCT: spec(status="implemented")}, "deliver")
    code, output = check()
    assert code == 1 and output["errors"] == [
        f"{PRODUCT}: RPT-EXAMPLE-1 newly/changed implemented requirement has no test marker"
    ]
    commit(repo, {"tests/test_reports.py": python_test("RPT-EXAMPLE-1")}, "prove")
    body = tmp_path / "issue.md"
    gates = "AC-1 | required | hard: spec-conformance | RPT-EXAMPLE-1 | every scenario passes | test output"
    sections = {
        "Work": "Deliver reports.",
        "Outcome": "pull-request",
        "Spec relation": "delivers",
        "Requirement IDs": "RPT-EXAMPLE-1",
        "Boundaries": "Reports only.",
        "Verifiable outcome": "AC-1: reports conform.",
        "Gates": gates,
        "References and dependencies": "None.",
        "PR target": "main",
    }
    body.write_text("".join(f"### {label}\n{value}\n\n" for label, value in sections.items()))
    code, output = check("--contract", str(body))
    assert code == 0 and output["classification"] == {"outcome": "pull-request", "relation": "delivers"}
    assert output["implemented, unproven"] == [] and output["errors"] == []
    body.write_text(
        body.read_text()
        .replace("delivers", "no-spec")
        .replace("Requirement IDs\nRPT-EXAMPLE-1", "No-spec reason\nrefactor")
    )
    code, output = check("--contract", str(body))
    assert code == 1 and f"no-spec must not change spec files: {PRODUCT}" in output["errors"]
    code, output = check("--base", "")
    assert code == 0 and output["errors"] == []


@pytest.mark.spec("SPEC-ADOPT-4")
def test_a_legacy_root_index_skips_coverage_for_the_seeded_tree_indexes() -> None:
    from conftest import TEMPLATE

    files = {
        str(path.relative_to(TEMPLATE)): path.read_text().replace("{{SPEC_DOMAIN}}", "acme")
        for path in (TEMPLATE / "docs").rglob("*.md")
    }
    files[INDEX] = "# Our docs\n\nA plain page that predates the specs.\n"
    report = specs.report(files, files, specs.Layout("docs", "acme"))
    assert report["errors"] == [] and report["legacy documents"] == [INDEX]
    converted = {**files, INDEX: index("acme")}
    errors = specs.report(converted, files, specs.Layout("docs", "acme"))["errors"]
    assert "docs/product-specs/README.md: missing index coverage" in errors


def test_changes_may_convert_the_legacy_document_it_lands_in() -> None:
    before = {PRODUCT: "# Reports\n\nAn introduction.\n\n## Background\n\nWhy reports exist.\n"}
    converted = spec(rid="RPT-NEW-1", status="implemented").replace(
        "# Reports\n", "# Reports\n\nAn introduction.\n\n## Background\n\nWhy reports exist.\n", 1
    )
    assert changes("changes", ("RPT-NEW-1",), {PRODUCT: converted}, before, DELTA) == []
    reworded = converted.replace(
        "## Background\n\nWhy reports exist.", "## Background\nStatus: approved\n\nWhy reports matter."
    )
    assert changes("changes", ("RPT-NEW-1",), {PRODUCT: reworded}, before, DELTA) == [
        f"{PRODUCT}#background: spec change is outside the approved delta"
    ]


@pytest.mark.spec("SPEC-ADOPT-3", "CHECK-LEGACY-2")
def test_structure_only_may_add_frontmatter_when_converting_a_legacy_document() -> None:
    before = {PRODUCT: "# Reports\n\n## Reporting\n\n" + LEGACY}
    after = {PRODUCT: spec(status="implemented", requirement=LEGACY)}
    assert changes("no-spec", (), after, before, no_spec_reason="structure-only") == []
    assert changes_on_conversion(before[PRODUCT], after[PRODUCT]) == []
    reworded = {PRODUCT: after[PRODUCT].replace("documented legacy", "altered legacy")}
    assert changes("no-spec", (), reworded, before, no_spec_reason="structure-only") == [
        f"structure-only may change only headings, Status lines and added frontmatter: {PRODUCT}"
    ]
    schema = {PRODUCT: spec()}
    retyped = {PRODUCT: spec().replace('summary: "The documented behavior."', 'summary: "Another summary."')}
    assert changes("no-spec", (), retyped, schema, no_spec_reason="structure-only")


def test_cli_counts_only_changes_git_reports(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    (repo / "AGENTS.md").write_text("# Agents\n")
    (repo / "CLAUDE.md").symlink_to("AGENTS.md")
    config = json.dumps({"schemaVersion": 1, "spliceVersion": VERSION, "specs": {"domain": "project"}})
    commit(repo, {".splice/config.json": config, INDEX: index()}, "base")
    run_git(repo, "push", "-q", "origin", "main")
    run_git(repo, "checkout", "-q", "-b", "work")
    monkeypatch.chdir(repo)
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    (repo / "docs/guide.md").write_text("# Guide\n")
    body = tmp_path / "issue.md"
    sections = {
        "Work": "Write the guide.",
        "Outcome": "pull-request",
        "Spec relation": "specifies",
        "Spec references": INDEX.replace("README.md", "product-specs/export/reports.md#reporting"),
        "Boundaries": "Docs only.",
        "Verifiable outcome": "AC-1: approved.",
        "Gates": "AC-1 | required | human: @alice | docs/product-specs/export/reports.md#reporting | ok | link",
        "References and dependencies": "None.",
        "PR target": "main",
    }
    body.write_text("".join(f"### {label}\n{value}\n\n" for label, value in sections.items()))
    assert specs.main(["--contract", str(body)]) == 1
    errors = json.loads(capsys.readouterr().out)["errors"]
    assert not any("CLAUDE.md" in error for error in errors)
    assert errors == [f"{PRODUCT}#reporting: Spec references target must be an existing approved feature"]


# Research and the contract-form kinds ---------------------------------------------------------------------------

FOLDER = "research/2026-11-20-export-benchmarks/"


@pytest.mark.spec("SPEC-RES-1", "SPEC-RES-2", "SPEC-RES-3", "CHECK-RES-1")
@pytest.mark.spec("CONFIG-SPECS-3")
def test_research_rules_reject_edits_and_partial_deletions_and_hold_only_folders() -> None:
    before = {
        "research/README.md": "rules\n",
        FOLDER + "report.md": "r\n",
        FOLDER + "data.csv": "1\n",
        "research/old-notes.md": "legacy\n",
    }
    assert specs.research_errors({**before, FOLDER + "data.csv": "1\n"}, before) == []
    assert specs.research_errors({**before, "research/README.md": "new rules\n"}, before) == []
    edited = specs.research_errors({**before, FOLDER + "report.md": "changed\n"}, before)
    assert edited == [f"{FOLDER}report.md: existing research is never edited"]
    deleted = {k: v for k, v in before.items() if k != FOLDER + "report.md"}
    assert specs.research_errors(deleted, before) == [
        f"{FOLDER}report.md: partial research folder deletion is not allowed"
    ]
    moved = {**deleted, "research/2026-11-21-moved/report.md": "r\n"}
    assert specs.research_errors(moved, before) == []
    loose = specs.research_errors({**before, "research/notes.md": "n\n"}, before)
    assert loose == ["research/notes.md: research/ holds only README.md and research/<date>-<slug>/ folders"]
    off = specs.Layout("docs", "acme", None)
    assert specs.research_errors({**before, FOLDER + "report.md": "changed\n"}, before, off) == []


@pytest.mark.spec("SPEC-RES-2", "CHECK-RES-1")
def test_research_errors_allow_discarding_a_whole_folder() -> None:
    before = {
        "research/README.md": "rules\n",
        FOLDER + "report.md": "r\n",
        FOLDER + "data.csv": "1\n",
    }

    after = {"research/README.md": "rules\n"}

    assert specs.research_errors(after, before) == []


def kind_errors(kind: str, files: dict[str, str], before: dict[str, str], ids: tuple[str, ...] = ()) -> list[str]:
    return specs.kind_change_errors(kind, ids, specs.catalog(files), specs.catalog(before), files, before)


@pytest.mark.spec("CHECK-KIND-1")
@pytest.mark.spec("CONTRACT-CHANGE-3", "CONTRACT-CHANGE-4", "CONTRACT-CHANGE-6")
def test_each_kind_changes_only_what_it_produces() -> None:
    before = {"README.md": "x\n", "src/app.py": "a = 1\n"}
    code = {**before, "src/app.py": "a = 2\n"}
    assert kind_errors("hitl-decide", code, before) == ["hitl-decide produces no PR: src/app.py"]
    assert kind_errors("afk-spec", code, before) == [
        "afk-spec may change only docs/** and the root README design entry: src/app.py"
    ]
    assert kind_errors("afk-research", {**before, FOLDER + "report.md": "r\n"}, before) == []
    research_and_code = {**code, FOLDER + "report.md": "r\n"}
    assert kind_errors("afk-research", research_and_code, before) == [
        "afk-research may add only one new research/<date>-<slug>/ folder: src/app.py"
    ]
    two = {**before, FOLDER + "a.md": "a\n", "research/2026-11-21-other/b.md": "b\n"}
    assert "exactly one folder" in kind_errors("afk-research", two, before)[0]
    existing = {**before, FOLDER + "a.md": "a\n"}
    assert kind_errors("afk-research", {**existing, FOLDER + "b.md": "b\n"}, existing) == [
        f"{FOLDER}: afk-research adds a new folder"
    ]
    assert kind_errors("afk-deliver", code, before) == []
    marked = {**code, "tests/test_report.py": python_test("RPT-EXAMPLE-1")}
    assert "spec-marked tests" in kind_errors("afk-deliver", marked, before)[0]


@pytest.mark.spec("SPEC-RUN-2", "CHECK-KIND-1", "CHECK-RES-1")
def test_a_contract_check_applies_the_kind_and_the_research_rules() -> None:
    layout = specs.Layout("docs", "acme")
    before = {"docs/README.md": index("acme"), "research/2026-01-01-old/r.md": "r\n"}
    files = {**before, "research/2026-01-01-old/r.md": "edited\n", "src/a.py": "a\n"}
    contract = (
        "### Goal\nDecide.\n\n### Kind\nhitl-decide\n\n### Boundaries\n**Decided:**\n- None\n\n**In scope:**\n- x\n\n"
        "**Out of scope:**\n- y\n\n### Acceptance criteria\n"
        "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
        "| AC-1 | @alice accepts the decision record | human: @alice | comment |\n\n### References\nNone.\n"
    )
    errors = specs.report(files, before, layout, contract)["errors"]
    assert "research/2026-01-01-old/r.md: existing research is never edited" in errors
    assert any(error.startswith("hitl-decide produces no PR") for error in errors)


def test_splices_specs_require_splice_not_a_plugin() -> None:
    """SPLICE lives in each repository: its requirements bind SPLICE, the plugin being only the installer."""
    stale = [
        str(path.relative_to(ROOT))
        for path in sorted((ROOT / "docs").rglob("*.md"))
        if "The plugin SHALL" in path.read_text(encoding="utf-8")
    ]
    assert stale == []


OVERVIEW_INDEX = "docs/design-specs/README.md"
DECK = "docs/design-specs/deck.md"


def overview_page(*covers: str, body: str = "# Reports\n\nHow reports work.\n") -> str:
    return f'---\ntype: design-spec\nsummary: "How reports work."\ncovers: {json.dumps(list(covers))}\n---\n\n{body}'


def entry_line(*covers: str) -> str:
    listed = ", ".join(f"`{path}`" for path in covers)
    return f"- [App](../../README.md): The repository's entry page. Covers: {listed}.\n"


def overview_repository(*, deck: str | None = None, readme_covers: tuple[str, ...] = (PRODUCT,)) -> dict[str, str]:
    """A schema-following repository: product and technical trees, an overview deck and the root README entry."""
    slides = "# Reports\n\nHow reports work.\n\n---\n\n## Exports\n\n| Step | Result |\n|---|---|\n| run | file |\n"
    line = "- [Reports]({}): The documented behavior.\n"
    return {
        INDEX: index(
            body="\n"
            + "".join(line.format(f"{tree}/README.md") for tree in ("design-specs", "product-specs"))
            + line.format("technical-specs/README.md")
        ),
        "docs/product-specs/README.md": index(body="\n" + line.format("export/README.md")),
        "docs/product-specs/export/README.md": index("export", "\n" + line.format("reports.md")),
        PRODUCT: spec(),
        "docs/technical-specs/README.md": index(body="\n" + line.format("export/README.md")),
        "docs/technical-specs/export/README.md": index("export", "\n" + line.format("reports.md")),
        TECHNICAL: spec(kind="technical-spec", rid="RPT-TECH-1", implements=("RPT-EXAMPLE-1",)),
        OVERVIEW_INDEX: index(body="\n" + entry_line(*readme_covers) + "- [Reports](deck.md): How reports work.\n"),
        DECK: deck if deck is not None else overview_page(PRODUCT, TECHNICAL, body=slides),
        "README.md": "# App\n\nA summary. See [the deck](docs/design-specs/deck.md) and the [LICENSE](LICENSE).\n",
        "LICENSE": "MIT\n",
    }


@pytest.mark.spec("SPEC-OVERVIEW-1", "CHECK-OVERVIEW-1", "CHECK-DOC-1", "CHECK-DOC-3", "SPEC-DOC-1")
def test_overview_pages_are_freeform_with_three_required_frontmatter_keys() -> None:
    files = overview_repository()
    report = specs.report(files, files, specs.Layout())
    assert report["errors"] == [] and report["legacy documents"] == []
    catalog = specs.catalog(files)
    assert {DECK, "README.md"} <= set(catalog.documents)
    assert catalog.documents[DECK].metadata.covers == (PRODUCT, TECHNICAL)
    assert catalog.documents[DECK].features == [] and report["counts"] == {
        "approved": 2,
        "implemented": 0,
    }
    no_covers = '---\ntype: design-spec\nsummary: "How reports work."\n---\n\n# Reports\n'
    errors = specs.catalog({DECK: no_covers}, changed=[DECK]).errors
    assert errors == [
        f"{DECK}: design frontmatter misses covers (needs type, summary, covers) (a changed document "
        "follows the design page schema)"
    ]
    product_keys = overview_page(PRODUCT).replace("covers:", "domain: export\ncovers:")
    assert (
        "unknown, duplicate or malformed frontmatter key"
        in specs.catalog({DECK: product_keys}, changed=[DECK]).errors[0]
    )
    wrong_type = overview_page(PRODUCT).replace("type: design-spec", "type: product-spec")
    assert "declare type: design-spec" in specs.catalog({DECK: wrong_type}, changed=[DECK]).errors[0]
    lifecycle = overview_page(PRODUCT, body="# Reports\n\n> Status: draft\n")
    assert "lifecycle headers" in specs.catalog({DECK: lifecycle}, changed=[DECK]).errors[0]
    elsewhere = {"docs/notes/tour.md": overview_page(PRODUCT), PRODUCT: spec()}
    assert any("under design-specs/" in issue for issue in specs.catalog(elsewhere).errors)


@pytest.mark.spec("EXI-DOC-1", "EXI-DOC-2", "EXP-ADOPT-1")
def test_a_stable_journey_covers_mixed_readiness_but_never_declares_it() -> None:
    files = overview_repository()
    files[PRODUCT] = spec(status="implemented")
    files["tests/test_export.py"] = python_test("RPT-EXAMPLE-1")
    report = specs.report(files, {}, specs.Layout())
    assert report["counts"] == {"approved": 1, "implemented": 1}
    assert not report["errors"]
    for invalid in ("# Another title", "Status: approved", "### RPT-9: Rule", "#### Scenario: example", "It SHALL."):
        malformed = {**files, DECK: files[DECK] + "\n" + invalid}
        assert specs.report(malformed, files, specs.Layout())["errors"]
    files[PRODUCT] += "\n[Reports](../../design-specs/deck.md)\n"
    assert any("link back" in e for e in specs.report(files, {}, specs.Layout())["errors"])


@pytest.mark.spec("EXI-DOC-3", "EXI-DOC-4", "EXI-DOC-1", "EXP-ADOPT-1")
def test_checked_design_conversion_preserves_markers_coverage_and_anchors(repo: Path) -> None:
    from delivery import adoption, install

    project = overview_repository()
    project[PRODUCT] = spec(status="implemented")
    project["tests/test_export.py"] = python_test("RPT-EXAMPLE-1")
    project["README.md"] = project["README.md"].replace("deck.md)", "deck.md#exports)")
    for path, value in project.items():
        previous = repo / path.replace("design-spec", "overview-spec")
        previous.parent.mkdir(parents=True, exist_ok=True)
        previous.write_text(value.replace("design-spec", "overview-spec"))
    before = specs.git_files(repo)
    with pytest.raises(ValueError, match="Incompatible overview-spec checker"):
        adoption.design_actions(repo, {"spliceVersion": "0.39.0"}, "project")
    assert specs.git_files(repo) == before
    actions = adoption.design_actions(repo, {}, "project")
    assert {item["path"] for item in actions} >= {DECK, OVERVIEW_INDEX, INDEX, "README.md"}
    install.apply_files(repo, actions)
    after = specs.git_files(repo)
    assert after == project
    checked = specs.report(after, before, specs.Layout())
    assert not checked["errors"] and not checked["implemented, unproven"]
    assert checked["counts"] == {"approved": 1, "implemented": 1}
    assert "exports" in specs.heading_anchors(after[DECK])


@pytest.mark.spec("EXI-DOC-3", "EXI-DOC-4", "EXP-ADOPT-2")
def test_conversion_never_decides_drafts_or_overwrites_other_designs(repo: Path) -> None:
    from delivery import adoption

    old = repo / "handbook/overview-specs"
    old.mkdir(parents=True)
    (old / "deck.md").write_text(overview_page(PRODUCT).replace("design-spec", "overview-spec"))
    config = {"specs": {"root": "handbook"}}
    draft = repo / "handbook/product-specs/export/reports.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(spec(status="proposed"))
    with pytest.raises(ValueError, match="drafts.*reports.md"):
        adoption.design_actions(repo, config, "project")
    assert draft.read_text() == spec(status="proposed")
    undecided = draft.with_name("undecided.md")
    undecided.write_text(spec(status="proposed"))
    draft.write_text(spec())
    with pytest.raises(ValueError, match="drafts.*undecided.md"):
        adoption.design_actions(repo, config, "project")
    assert undecided.read_text() == spec(status="proposed") and draft.read_text() == spec()
    undecided.unlink()
    (repo / "tool.py").write_text(f'print("{specs.OVERVIEW.removesuffix("-spec")} alignment")\n')
    with pytest.raises(ValueError, match="coverage consumer"):
        adoption.design_actions(repo, config, "project")
    new = repo / "handbook/design-specs"
    new.mkdir()
    (new / "deck.md").write_text("Existing\n")
    with pytest.raises(ValueError, match="collision"):
        adoption.design_actions(repo, config, "project")
    assert (new / "deck.md").read_text() == "Existing\n"


@pytest.mark.spec("EXI-DOC-2", "EXP-ADOPT-2")
@pytest.mark.parametrize("kind", ["hitl-spec", "afk-spec"])
def test_drafts_are_not_authorized_by_either_spec_kind(kind: str) -> None:
    files = overview_repository()
    proposal = {**files, PRODUCT: spec(status="proposed")}
    contract = (
        f"## Goal\nShape specs.\n## Kind\n{kind}\n## Boundaries\nDecided\nIn scope\nOut of scope\n"
        "## Acceptance criteria\n| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
        "| AC-1 | Specs match the source | agentic: independent | verdict |\n"
        "| AC-2 | Accept the final spec diff | human: @alice | comment |\n## References\nAccepted source.\n"
    )
    for baseline in (files, proposal):
        errors = specs.report(proposal, baseline, specs.Layout(), contract)["errors"]
        assert any("invalid feature status: proposed" in error for error in errors)


@pytest.mark.spec("SPEC-OVERVIEW-1", "CHECK-OVERVIEW-1")
def test_overview_pages_accept_optional_marp_true() -> None:
    files = overview_repository()
    files[DECK] = files[DECK].replace("type: design-spec", "type: design-spec\nmarp: true")
    report = specs.report(files, overview_repository(), specs.Layout())
    assert report["errors"] == [] and report["legacy documents"] == []


@pytest.mark.spec("SPEC-OVERVIEW-1", "CHECK-OVERVIEW-1")
@pytest.mark.parametrize(
    "extra",
    [
        "theme: default",
        "marp: false",
        'marp: "true"',
        "marp: True",
        "marp: 1",
        "marp: null",
        "marp:",
        "marp: []",
        "marp:\n  - true",
        "marp: true\nmarp: true",
        "marp: true\ntheme: default",
    ],
)
def test_overview_pages_reject_other_extra_frontmatter(extra: str) -> None:
    files = overview_repository()
    files[DECK] = files[DECK].replace("type: design-spec", f"type: design-spec\n{extra}")
    errors = specs.report(files, overview_repository(), specs.Layout())["errors"]
    assert any(error.startswith(f"{DECK}:") for error in errors)


@pytest.mark.spec("SPEC-OVERVIEW-1", "CHECK-OVERVIEW-1", "CHECK-DOC-1")
@pytest.mark.parametrize("path", [PRODUCT, TECHNICAL, OVERVIEW_INDEX])
def test_marp_is_not_allowed_on_other_spec_types(path: str) -> None:
    files = overview_repository()
    files[path] = files[path].replace("summary:", "marp: true\nsummary:")
    errors = specs.report(files, overview_repository(), specs.Layout())["errors"]
    assert any(error.startswith(f"{path}: unknown, duplicate or malformed frontmatter key") for error in errors)


@pytest.mark.spec("SPEC-OVERVIEW-2", "CHECK-OVERVIEW-2")
def test_covers_point_to_existing_detailed_specs_without_back_links() -> None:
    files = overview_repository()
    assert "overview" not in files[PRODUCT] and "overview" not in files[TECHNICAL]
    assert specs.catalog(files).coverage() == {PRODUCT: {DECK, "README.md"}, TECHNICAL: {DECK}}
    deleted = {path: text for path, text in files.items() if path != TECHNICAL}
    errors = specs.report(deleted, files, specs.Layout())["errors"]
    assert (
        f"{DECK}: design page covers {TECHNICAL}, which is not an existing product or technical spec document" in errors
    )
    pointing = overview_repository(readme_covers=(DECK,))
    assert specs.report(pointing, pointing, specs.Layout())["errors"] == [
        f"README.md: root README design entry covers {DECK}, which is not an existing product or technical spec "
        "document"
    ]


@pytest.mark.spec("SPEC-OVERVIEW-4", "CHECK-OVERVIEW-4", "SPEC-DOC-7", "CHECK-LINK-2")
def test_the_root_readme_is_the_entry_page_registered_by_the_overview_index() -> None:
    files = overview_repository()
    assert not files["README.md"].startswith("---")
    entry = specs.catalog(files).documents["README.md"]
    assert entry.entry and entry.metadata.covers == (PRODUCT,)
    assert specs.link_errors(specs.catalog(files), files) == []
    unregistered = {**files, OVERVIEW_INDEX: files[OVERVIEW_INDEX].replace(entry_line(PRODUCT), "")}
    assert "README.md" not in specs.catalog(unregistered).documents
    unlisted = {**files, OVERVIEW_INDEX: files[OVERVIEW_INDEX].replace("- [Reports](deck.md): How reports work.\n", "")}
    assert specs.link_errors(specs.catalog(unlisted), unlisted) == [f"{DECK}: missing index coverage"]
    no_overview_index = {path: text for path, text in files.items() if path != OVERVIEW_INDEX}
    no_overview_index[INDEX] = no_overview_index[INDEX].replace(
        "- [Reports](design-specs/README.md): The documented behavior.\n", ""
    )
    errors = specs.link_errors(specs.catalog(no_overview_index), no_overview_index)
    assert "docs/design-specs/: missing tree index" in errors


@pytest.mark.spec("CHECK-OVERVIEW-3")
def test_the_report_lists_every_page_covering_a_changed_spec() -> None:
    before = overview_repository()
    tour = "docs/design-specs/tour.md"
    before[tour] = overview_page(TECHNICAL)
    before[OVERVIEW_INDEX] += "- [Reports](tour.md): How reports work.\n"
    changed = {
        **before,
        PRODUCT: before[PRODUCT].replace("report its outcome", "report its outcome at once"),
        TECHNICAL: before[TECHNICAL].replace("report its outcome", "report its outcome at once"),
    }
    alignment = specs.report(changed, before, specs.Layout())["design alignment"]
    assert alignment == [
        {"spec": PRODUCT, "covering pages": ["README.md", DECK]},
        {"spec": TECHNICAL, "covering pages": [DECK, tour]},
    ]
    uncovered = {
        **changed,
        DECK: overview_page(TECHNICAL),
        OVERVIEW_INDEX: before[OVERVIEW_INDEX].replace(entry_line(PRODUCT), entry_line(TECHNICAL)),
    }
    alignment = specs.report(uncovered, before, specs.Layout())["design alignment"]
    assert alignment[0] == {"spec": PRODUCT, "covering pages": ["README.md", DECK]}
    bare = {path: text for path, text in before.items() if not path.startswith("docs/design-specs/")}
    bare[INDEX] = bare[INDEX].replace("- [Reports](design-specs/README.md): The documented behavior.\n", "")
    edited = {**bare, PRODUCT: changed[PRODUCT]}
    report = specs.report(edited, bare, specs.Layout())
    assert report["design alignment"] == [{"spec": PRODUCT, "covering pages": []}]
    assert report["errors"] == []


@pytest.mark.spec("CONTRACT-CHANGE-3", "CHECK-KIND-1", "SPEC-RUN-2")
def test_afk_spec_may_update_the_declared_root_readme_entry_only() -> None:
    before = overview_repository()
    readme = {**before, "README.md": before["README.md"] + "\nMore.\n"}
    assert kind_errors("afk-spec", readme, before) == []
    unrelated = {**readme, "Makefile": "all:\n"}
    assert kind_errors("afk-spec", unrelated, before) == [
        "afk-spec may change only docs/** and the root README design entry: Makefile"
    ]
    undeclared = {path: text for path, text in before.items() if path != OVERVIEW_INDEX}
    assert kind_errors("afk-spec", {**undeclared, "README.md": "# App\n\nOther.\n"}, undeclared) == [
        "afk-spec may change only docs/** and the root README design entry: README.md"
    ]


HITL_SPEC_CONTRACT = (
    "### Goal\nShape the export specs.\n\n### Kind\nhitl-spec\n\n### Boundaries\n**Decided:**\n- None\n\n"
    "**In scope:**\n- The export specs\n\n**Out of scope:**\n- Code\n\n### Acceptance criteria\n"
    "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
    "| AC-1 | @alice accepts the final spec diff on the proven head | human: @alice | comment |\n\n"
    "### References\nNone.\n"
)


@pytest.mark.spec("CONTRACT-CHANGE-9", "CHECK-KIND-1")
def test_hitl_spec_changes_only_the_specs_root_and_the_declared_root_readme_entry() -> None:
    before = {**overview_repository(), "src/app.py": "a = 1\n"}
    code = {**before, "src/app.py": "a = 2\n", PRODUCT: before[PRODUCT] + "\nShaped.\n"}
    errors = specs.report(code, before, specs.Layout(), HITL_SPEC_CONTRACT)["errors"]
    assert errors == ["hitl-spec may change only docs/** and the root README design entry: src/app.py"]
    constitution = "docs/constitution.md"
    shaped = {
        **before,
        constitution: before.get(constitution, "") + "# Constitution\n\nShaped.\n",
        DECK: before[DECK] + "\nShaped.\n",
        PRODUCT: before[PRODUCT] + "\nShaped.\n",
        TECHNICAL: before[TECHNICAL] + "\nShaped.\n",
        INDEX: before[INDEX] + "\nShaped.\n",
        "docs/product-specs/README.md": before["docs/product-specs/README.md"] + "\nShaped.\n",
        "docs/technical-specs/README.md": before["docs/technical-specs/README.md"] + "\nShaped.\n",
    }
    assert kind_errors("hitl-spec", shaped, before) == []
    readme = {**before, "README.md": before["README.md"] + "\nShaped with the human.\n"}
    assert kind_errors("hitl-spec", readme, before) == []
    assert kind_errors("hitl-spec", {**readme, "Makefile": "all:\n"}, before) == [
        "hitl-spec may change only docs/** and the root README design entry: Makefile"
    ]


@pytest.mark.spec("SPEC-CONFIG-1", "CHECK-DOC-2")
def test_a_moved_specs_root_holds_the_overview_tree_with_the_root_domain() -> None:
    layout = specs.Layout("handbook", "my-app")
    assert layout.spec_trees == ("handbook/design-specs/", "handbook/product-specs/", "handbook/technical-specs/")
    overview_index = index("other")
    errors = specs.catalog(
        {"handbook/design-specs/README.md": overview_index}, layout, changed=["handbook/design-specs/README.md"]
    ).errors
    assert errors and "root domain my-app" in errors[0]
    page = overview_page("handbook/product-specs/a/b.md")
    assert specs.catalog({"handbook/design-specs/tour.md": page}, layout).documents["handbook/design-specs/tour.md"]
