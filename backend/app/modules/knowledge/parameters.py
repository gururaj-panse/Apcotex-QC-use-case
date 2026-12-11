"""Conservative parameter aliases and explicit unit conversions for QC comparisons."""

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation


def normalized(value):
    return re.sub(r"[^a-z0-9]+", "", str(value if value is not None else "").lower())


# Restrict aliases to explicit names; unknown parameters still match their exact normalized name.
ALIASES = {
    "viscosity": ("Viscosity", {"viscosity", "visc"}),
    "ph": ("pH", {"ph"}),
    "solids": ("Solids content", {"solids", "solidcontent", "solidscontent", "totalsolids"}),
    "temperature": ("Temperature", {"temperature", "temp", "testtemperature"}),
    "density": ("Density", {"density"}),
    "pressure": ("Pressure", {"pressure"}),
    "appearance": ("Appearance", {"appearance"}),
    "colour": ("Colour", {"colour", "color"}),
}

# unit -> (display/base unit, multiplicative conversion, additive conversion).
UNITS = {
    "mpas": ("mPa.s", "1", "0"),
    "cp": ("mPa.s", "1", "0"),
    "pas": ("mPa.s", "1000", "0"),
    "%": ("%", "1", "0"),
    "percent": ("%", "1", "0"),
    "wt%": ("%", "1", "0"),
    "c": ("°C", "1", "0"),
    "degc": ("°C", "1", "0"),
    "celsius": ("°C", "1", "0"),
    "kpa": ("kPa", "1", "0"),
    "bar": ("kPa", "100", "0"),
    "pa": ("kPa", "0.001", "0"),
    "g/cm3": ("kg/m³", "1000", "0"),
    "g/ml": ("kg/m³", "1000", "0"),
    "kg/m3": ("kg/m³", "1", "0"),
    "ppm": ("ppm", "1", "0"),
    "mg/l": ("mg/L", "1", "0"),
    "mm": ("mm", "1", "0"),
    "nm": ("nm", "1", "0"),
    "mn/m": ("mN/m", "1", "0"),
    "dyn/cm": ("mN/m", "1", "0"),
    "dy/cm": ("mN/m", "1", "0"),
    "s": ("s", "1", "0"),
}


def unit_key(value):
    return re.sub(r"[\s_.°]+", "", str(value or "").lower()).replace("³", "3")


def split_parameter(label, explicit_unit=""):
    label = str(label).strip()
    label = re.sub(
        r"(?:\bat\s*|@\s*)[+-]?\d+(?:\.\d+)?\s*(?:deg\s*|°\s*)?C\b", "", label, flags=re.IGNORECASE
    ).strip()
    unit = str(explicit_unit or "").strip()
    # Embedded suffixes: viscosity_mPa_s, Solids (%), temperature_deg_C.
    if not unit:
        bracket = re.search(r"\s*[([]([^()\[\]]+)[)\]]\s*$", label)
        if bracket and unit_key(bracket[1]) in UNITS:
            unit = bracket[1]
            label = label[: bracket.start()].strip()
        else:
            for cut in range(1, len(label)):
                if label[cut - 1] in " _/" and unit_key(label[cut:]) in UNITS:
                    unit, label = label[cut:], label[:cut].rstrip(" _/")
                    break
    key = normalized(label)
    for alias, (display, names) in ALIASES.items():
        if key in names:
            return alias, display, "pH" if alias == "ph" else unit
    return key, label, unit


def label_conditions(label):
    """A temperature in 'pH at 25 C' is a test condition, not the pH unit."""
    match = re.search(
        r"(?:\bat\s*|@\s*)([+-]?\d+(?:\.\d+)?)\s*(?:deg\s*|°\s*)?C\b",
        str(label),
        flags=re.IGNORECASE,
    )
    return {"temperature": [format(Decimal(match[1]).normalize(), "f")]} if match else {}


def decimal_value(value):
    if value is None or isinstance(value, bool) or str(value).strip() in ("", "-", "N/A", "NA"):
        return None
    try:
        result = Decimal(str(value).strip())
        return result if result.is_finite() else None
    except InvalidOperation:
        return None


def decimal_text(value):
    return format(value, "f") if value is not None else None


@dataclass
class Parameter:
    key: str
    label: str
    unit: str
    sheet: str
    batch: str = ""
    observations: list = field(default_factory=list)
    conditions: dict = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)

    def summary(self, source):
        conversion = UNITS.get(unit_key(self.unit))
        base_unit = conversion[0] if conversion else self.unit
        numeric, excluded, categorical, locators = [], [], [], []
        ranges = {}
        for value, row, column in self.observations:
            if len(locators) < 24:
                locators.append({"row": row, "column": column})
            spans = ranges.setdefault(column, [])
            if spans and spans[-1][1] == row - 1:
                spans[-1][1] = row
            else:
                spans.append([row, row])
            number = decimal_value(value)
            if number is not None:
                if conversion:
                    number = number * Decimal(conversion[1]) + Decimal(conversion[2])
                numeric.append(number)
            elif value is None or str(value).strip().casefold() in {
                "",
                "n/a",
                "na",
                "-",
                "not tested",
            }:
                excluded.append(row)
            else:
                categorical.append(str(value).strip())
        mean = sum(numeric) / len(numeric) if numeric else None
        return {
            "source_id": source.id,
            "name": source.name,
            "sha256": source.sha256,
            "sheet": self.sheet,
            "batch": self.batch,
            "locators": locators,
            "cell_count": len(self.observations),
            "row_ranges_by_column": {str(k): v for k, v in ranges.items()},
            "locator_preview_truncated": len(self.observations) > 24,
            "original_unit": self.unit,
            "unit": base_unit,
            "mean": decimal_text(mean),
            "min": decimal_text(min(numeric)) if numeric else None,
            "max": decimal_text(max(numeric)) if numeric else None,
            "count": len(numeric),
            "excluded_rows": excluded,
            "non_numeric_values": sorted(set(categorical)),
            "value": decimal_text(mean) if numeric else "; ".join(sorted(set(categorical))) or None,
            "conditions": self.conditions,
            "issues": self.issues,
        }
