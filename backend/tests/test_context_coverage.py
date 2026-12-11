from copy import deepcopy
from types import SimpleNamespace

import pytest

from app.modules.knowledge.context import evidence_excerpts, workbook_excerpts


def test_dcs_raw_rows_are_represented_by_comparisons_and_narrative_is_retained():
    narrative = {"locator": {"sheet": "Complaint form", "row": 14}, "text": "Customer trial failed"}
    source = SimpleNamespace(
        parsed={
            "sections": [
                narrative,
                *[
                    {"locator": {"sheet": "DCS", "row": i}, "text": f"Flow {i}"}
                    for i in range(1440)
                ],
            ]
        }
    )
    report = {"rows": [{"section": "dcs", "complaint": {"sheet": "DCS"}}]}
    excerpts, coverage = workbook_excerpts(source, report)
    assert excerpts == [narrative]
    assert coverage["numerically_summarized_sections"] == 1440
    assert coverage["numerically_summarized_sheets"] == ["DCS"]
    assert len(source.parsed["sections"]) == 1441


def test_late_verification_sheet_is_included_with_explicit_coverage():
    sections = [{"locator": {"sheet": "DCS", "row": i}, "text": f"Sample {i}"} for i in range(100)]
    verification = {
        "locator": {"sheet": "Verification", "row": 2},
        "text": "Controlled crossover trial",
    }
    source = SimpleNamespace(parsed={"sections": [*sections, verification]})
    selected, coverage = evidence_excerpts(source)
    assert verification in selected
    assert coverage["included_sections"] == 101
    assert coverage["omitted_sections"] == 0
    assert coverage["excerpt_count"] == 101
    selected, coverage = evidence_excerpts(source, max_characters=30)
    assert sum(len(s["text"]) for s in selected) <= 30
    assert coverage["omitted_sections"] > 0
    assert coverage["omission_reasons"] == ["character_limit"]


def test_exact_repeats_preserve_every_location_without_mutating_original():
    sections = [
        {"locator": {"sheet": "Complaint", "row": 35}, "text": "pH at 25 C: 8.6"},
        {"locator": {"sheet": "Reference", "row": 35}, "text": "pH at 25 C: 8.6"},
        {"locator": {"sheet": "Verification", "row": 4}, "text": "pH at 25 C: 8.6"},
        {"locator": {"sheet": "Verification", "row": 5}, "text": "pH at 25 C: 8.7"},
    ]
    original = deepcopy(sections)
    selected, coverage = evidence_excerpts(SimpleNamespace(parsed={"sections": sections}))
    assert coverage["included_sections"] == 4
    assert coverage["excerpt_count"] == 2
    assert coverage["compacted_sections"] == 2
    repeated = next(s for s in selected if s["text"] == "pH at 25 C: 8.6")
    assert [repeated["locator"], *repeated["additional_locators"]] == [
        s["locator"] for s in sections[:3]
    ]
    assert sections == original
    assert any(s["text"] == "pH at 25 C: 8.7" for s in selected)


def test_160_row_workbook_fits_existing_budget_after_lossless_compaction():
    unique = [
        {"locator": {"sheet": "QC", "row": i + 1}, "text": f"Parameter {i}: " + "x" * 130}
        for i in range(113)
    ]
    repeats = [
        {**section, "locator": {"sheet": "Reference", "row": i + 1}}
        for i, section in enumerate(unique[:47])
    ]
    selected, coverage = evidence_excerpts(
        SimpleNamespace(parsed={"sections": [*unique, *repeats]})
    )
    assert coverage["total_sections"] == coverage["included_sections"] == 160
    assert coverage["omitted_sections"] == 0
    assert coverage["excerpt_count"] == len(selected) == 113
    assert coverage["compacted_sections"] == 47
    assert coverage["included_characters"] <= coverage["character_limit"] == 18000
    assert coverage["omission_reasons"] == []


def test_changed_section_metadata_is_not_collapsed():
    sections = [
        {"locator": {"page": 1}, "text": "Recorded value", "classification": "Claim"},
        {"locator": {"page": 2}, "text": "Recorded value", "classification": "Verified"},
    ]
    selected, coverage = evidence_excerpts(SimpleNamespace(parsed={"sections": sections}))
    assert len(selected) == 2
    assert coverage["compacted_sections"] == 0


@pytest.mark.parametrize(
    "limits,expected_reason",
    [({"max_characters": 15}, "character_limit"), ({"max_sections": 1}, "section_limit")],
)
def test_real_budget_omissions_remain_explicit(limits, expected_reason):
    sections = [{"locator": {"page": i + 1}, "text": f"Observation {i}"} for i in range(3)]
    _, coverage = evidence_excerpts(SimpleNamespace(parsed={"sections": sections}), **limits)
    assert coverage["omitted_sections"] == 2
    assert coverage["included_sections"] + coverage["omitted_sections"] == 3
    assert coverage["omission_reasons"] == [expected_reason]


def test_oversized_section_does_not_block_a_later_fitting_verification():
    verification = {"locator": {"sheet": "Verification", "row": 1}, "text": "Trial passed"}
    sections = [{"locator": {"sheet": "DCS", "row": 1}, "text": "x" * 100}, verification]
    selected, coverage = evidence_excerpts(
        SimpleNamespace(parsed={"sections": sections}), max_characters=20
    )
    assert selected == [verification]
    assert coverage["omitted_sections"] == 1
