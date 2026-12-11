"""PDF version of the RCA workbench's Fishbone.tsx overview, using saved causes."""

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib.colors import HexColor


def fishbone_diagram(causes, width):
    # Match the workbench's 800 x 250 SVG and six-cause overview. Vector artwork
    # stays sharp in the report without screenshots or another generation call.
    scale = width / 800
    drawing = Drawing(width, 250 * scale)
    drawing.scale(scale, scale)
    drawing.add(Line(20, 125, 640, 125, strokeColor=HexColor("#1764b0"), strokeWidth=3))
    for i, cause in enumerate(causes[:6]):
        x = 85 + (i // 2) * 180
        top = i % 2 == 0
        drawing.add(
            Line(x, 205 if top else 45, x + 75, 125, strokeColor=HexColor("#85a8c7"), strokeWidth=2)
        )
        description = cause.get("description", "")
        label = f"Cause {i + 1}: {description[:19]}" + ("\u2026" if len(description) > 19 else "")
        drawing.add(
            String(
                x - 20,
                224 if top else 21,
                label,
                fontName="Helvetica",
                fontSize=14,
                fillColor=HexColor("#284c6c"),
            )
        )
        drawing.add(
            String(
                x - 20,
                206 if top else 3,
                cause.get("status", "Hypothesis"),
                fontName="Helvetica",
                fontSize=12,
                fillColor=HexColor("#63758a"),
            )
        )
    drawing.add(
        Rect(
            640,
            96,
            150,
            58,
            rx=8,
            ry=8,
            fillColor=HexColor("#eaf3fc"),
            strokeColor=HexColor("#b9d4ec"),
        )
    )
    for y, text, size, color in (
        (129, "Reported defect", 14, "#284c6c"),
        (110, "Customer observation", 12, "#63758a"),
    ):
        drawing.add(
            String(
                715,
                y,
                text,
                textAnchor="middle",
                fontName="Helvetica",
                fontSize=size,
                fillColor=HexColor(color),
            )
        )
    return drawing
