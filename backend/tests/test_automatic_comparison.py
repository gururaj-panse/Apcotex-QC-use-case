"""Automatic matching must remain deterministic and must not fabricate comparable data."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.modules.cases.schemas import AutomaticComparison
from app.modules.knowledge.automatic_comparison import automatic_compare


def run(left, right, **selection):
    sources = {
        key: SimpleNamespace(
            id=key,
            name=f"{key}.xlsx",
            sha256=key * 64,
            plant="Taloja",
            parse_status="parsed",
            parsed={"tables": tables},
        )
        for key, tables in (("a", left), ("b", right))
    }
    case = SimpleNamespace(plant="Taloja", data={"evidence": [{"id": k} for k in sources]})
    request = AutomaticComparison(
        expected_version=1, complaint_source="a", reference_source="b", **selection
    )
    return automatic_compare(SimpleNamespace(get=lambda cls, key: sources.get(key)), case, request)


def table(rows, sheet="QC"):
    return {"sheet": sheet, "rows": rows}


def by_key(result):
    return {r["key"]: r for r in result["rows"]}


def test_all_parameters_aliases_percent_points_and_traceability():
    left = table(
        [
            ["sample_id", "Viscosity (cP)", "pH", "Solids content (%)", "Appearance"],
            [1, 700, 8.2, 49, "White"],
            [2, 720, 8.2, 49, "White"],
            [3, 740, 8.2, 49, "White"],
        ]
    )
    right = table(
        [
            ["Visc_mPa_s", "pH", "Total solids (%)", "Appearance", "Pressure (kPa)"],
            [480, 8, 50, "White", 100],
            [500, 8, 50, "White", 100],
            [520, 8, 50, "White", 100],
        ]
    )
    rows = by_key(run([left], [right]))
    assert set(rows) == {"viscosity", "ph", "solids", "appearance", "pressure"}
    assert (
        rows["viscosity"]["difference"] == "220"
        and rows["viscosity"]["percent_difference"] == "44.00"
    )
    assert rows["viscosity"]["complaint"]["count"] == 3
    assert rows["viscosity"]["complaint"]["locators"] == [
        {"row": r, "column": 2} for r in (2, 3, 4)
    ]
    assert rows["ph"]["difference"] == "0.2" and rows["ph"]["percent_difference"] is None
    assert (
        rows["solids"]["difference"] == "-1"
        and rows["solids"]["difference_unit"] == "percentage points"
    )
    assert rows["solids"]["percent_difference"] == "-2.00"
    assert rows["appearance"]["difference"] == "No change"
    assert rows["pressure"]["status"] == "Not comparable"


def test_long_layout_unit_conversion_and_separate_units_row():
    a = table(
        [["QC report"], ["Parameter", "Unit", "Result"], ["Viscosity", "cP", 720], ["pH", "", 8.2]]
    )
    b = table([["Viscosity", "pH"], ["Pa.s", "pH"], [0.5, 8]])
    rows = by_key(run([a], [b]))
    assert rows["viscosity"]["reference"]["mean"] == "500.0"
    assert rows["viscosity"]["difference"] == "220.0"
    assert rows["ph"]["difference"] == "0.2"


def test_p8815_units_and_inline_ph_test_temperature():
    a = table([["pH at 25 C", "Surface tension (dyn/cm)", "Particle size (nm)"], [6.20, 51.5, 154]])
    b = table([["pH @25°C", "Surface tension (mN/m)", "Particle size (nm)"], [6.25, 52, 156]])
    rows = by_key(run([a], [b]))
    assert rows["ph"]["difference"] == "-0.05"
    assert rows["ph"]["percent_difference"] is None
    assert rows["ph"]["unit"] == "pH"
    assert rows["surfacetension"]["difference"] == "-0.5"
    assert rows["particlesize"]["difference"] == "-2"
    b["rows"][0][0] = "pH at 30 C"
    assert by_key(run([a], [b]))["ph"]["status"] == "Not comparable"


def test_multiple_batches_require_selection_and_never_pool():
    a = table([["Batch No", "Viscosity (cP)"], ["A", 700], ["B", 100], ["A", 740]])
    b = table([["Viscosity (cP)"], [500]])
    first = run([a], [b])
    assert first["selection_needed"] is True and first["rows"] == []
    assert first["batch_options"]["complaint"] == ["A", "B"]
    row = by_key(run([a], [b], complaint_batch="A"))["viscosity"]
    assert row["complaint"]["mean"] == "720" and row["percent_difference"] == "44.00"
    with pytest.raises(HTTPException) as error:
        run([a], [b], complaint_batch="MISSING")
    assert error.value.status_code == 422


@pytest.mark.parametrize(
    "header_a,header_b,expected",
    [
        ("Viscosity (cP)", "Viscosity (ppm)", "Not comparable"),
        ("Viscosity", "Viscosity", "Needs review"),
    ],
)
def test_uncertain_units_are_not_silently_compared(header_a, header_b, expected):
    row = by_key(run([table([[header_a], [720]])], [table([[header_b], [500]])]))["viscosity"]
    assert row["status"] == expected and row["difference"] is None


def test_zero_reference_ambiguous_sheets_conditions_and_censored_values():
    a = table([["Viscosity (cP)"], [720]])
    b = table([["Viscosity (cP)"], [0]])
    row = by_key(run([a], [b]))["viscosity"]
    assert row["difference"] == "720" and row["percent_difference"] is None
    duplicate = by_key(run([a, table(a["rows"], "Other QC")], [b]))["viscosity"]
    assert duplicate["status"] == "Needs review" and duplicate["difference"] is None
    conditions = by_key(
        run(
            [table([["Viscosity (cP)", "Temperature (C)"], [720, 25]])],
            [table([["Viscosity (cP)", "Temperature (C)"], [500, 30]])],
        )
    )
    assert conditions["viscosity"]["status"] == "Not comparable"
    assert conditions["temperature"]["difference"] == "-5"
    censored = by_key(run([table([["Viscosity (cP)"], [720], ["<1"]])], [b]))["viscosity"]
    assert censored["status"] == "Needs review" and censored["difference"] is None


def test_unsupported_tables_and_metadata_do_not_become_fake_measurements():
    result = run([], [table([["sample_id", "batch", "timestamp"], [1, "A", 45]])])
    assert result["rows"] == [] and result["warnings"]


def test_method_aliases_and_mixed_methods_are_checked():
    a = table([["Test method", "Viscosity (cP)"], ["Method A", 720]])
    b = table([["Method", "Viscosity (cP)"], ["Method B", 500]])
    assert by_key(run([a], [b]))["viscosity"]["status"] == "Not comparable"
    a["rows"].append(["Method B", 740])
    b["rows"].append(["Method A", 500])
    assert by_key(run([a], [b]))["viscosity"]["status"] == "Needs review"


def test_parameter_rows_with_batch_columns_use_explicit_series_selection():
    a = table(
        [
            ["Parameter", "Unit", "Batch A", "Batch B", "Specification"],
            ["Viscosity", "cP", 720, 800, 550],
            ["pH", "", 8.2, 8.3, 9],
        ]
    )
    b = table([["Parameter", "Unit", "Result"], ["Viscosity", "cP", 500], ["pH", "", 8]])
    assert run([a], [b])["selection_needed"] is True
    rows = by_key(run([a], [b], complaint_batch="Batch A"))
    assert set(rows) == {"viscosity", "ph"}
    assert rows["viscosity"]["percent_difference"] == "44.00"


def test_missing_numeric_results_and_unknown_units_require_review():
    a = table(
        [["Parameter", "Unit", "Result"], ["Viscosity", "cP", "N/A"], ["Unknown test", "custom", 3]]
    )
    b = table(
        [["Parameter", "Unit", "Result"], ["Viscosity", "cP", "N/A"], ["Unknown test", "custom", 2]]
    )
    rows = by_key(run([a], [b]))
    assert rows["viscosity"]["status"] == "Needs review"
    assert rows["unknowntest"]["status"] == "Needs review"
    assert all(r["difference"] is None for r in rows.values())
