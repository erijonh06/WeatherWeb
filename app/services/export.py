"""
Section 2.3 - export database records into JSON, XML, CSV, Markdown, or PDF.

Every function takes the same input: a list of plain dicts (already
serialized weather records) and returns raw bytes ready to stream back
as a file download.
"""
import csv
import io
import json
import xml.etree.ElementTree as ET
from xml.dom import minidom

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer


def to_json(records: list[dict]) -> bytes:
    return json.dumps(records, indent=2, default=str).encode("utf-8")


def to_csv(records: list[dict]) -> bytes:
    buf = io.StringIO()
    if not records:
        return b""
    # Flatten: one row per (record, daily-weather-day) for a delimited, spreadsheet-friendly export
    fieldnames = [
        "id", "location_query", "resolved_name", "country", "latitude", "longitude",
        "start_date", "end_date", "notes", "date", "temp_max_c", "temp_min_c", "temp_mean_c",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for r in records:
        base = {k: r.get(k) for k in fieldnames if k not in ("date", "temp_max_c", "temp_min_c", "temp_mean_c")}
        days = r.get("daily_weather") or [{}]
        for day in days:
            row = {**base, **{
                "date": day.get("date"),
                "temp_max_c": day.get("temp_max_c"),
                "temp_min_c": day.get("temp_min_c"),
                "temp_mean_c": day.get("temp_mean_c"),
            }}
            writer.writerow(row)
    return buf.getvalue().encode("utf-8")


def to_xml(records: list[dict]) -> bytes:
    root = ET.Element("weatherRecords")
    for r in records:
        rec_el = ET.SubElement(root, "record", id=str(r.get("id")))
        for key in ("location_query", "resolved_name", "country", "latitude", "longitude",
                    "start_date", "end_date", "notes"):
            el = ET.SubElement(rec_el, key)
            el.text = "" if r.get(key) is None else str(r.get(key))
        daily_el = ET.SubElement(rec_el, "dailyWeather")
        for day in r.get("daily_weather", []):
            day_el = ET.SubElement(daily_el, "day", date=str(day.get("date")))
            for k in ("temp_max_c", "temp_min_c", "temp_mean_c"):
                v = day.get(k)
                day_el.set(k, "" if v is None else str(v))
    rough = ET.tostring(root, encoding="utf-8")
    return minidom.parseString(rough).toprettyxml(indent="  ").encode("utf-8")


def to_markdown(records: list[dict]) -> bytes:
    lines = ["# Weather Records Export", ""]
    for r in records:
        lines.append(f"## Record #{r.get('id')} - {r.get('resolved_name')}")
        lines.append("")
        lines.append(f"- **Queried as:** {r.get('location_query')}")
        lines.append(f"- **Coordinates:** {r.get('latitude')}, {r.get('longitude')}")
        lines.append(f"- **Date range:** {r.get('start_date')} to {r.get('end_date')}")
        if r.get("notes"):
            lines.append(f"- **Notes:** {r.get('notes')}")
        lines.append("")
        lines.append("| Date | Max (°C) | Min (°C) | Mean (°C) |")
        lines.append("|------|----------|----------|-----------|")
        for day in r.get("daily_weather", []):
            lines.append(
                f"| {day.get('date')} | {day.get('temp_max_c')} | {day.get('temp_min_c')} | {day.get('temp_mean_c')} |"
            )
        lines.append("")
    return "\n".join(lines).encode("utf-8")


def to_pdf(records: list[dict]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter)
    styles = getSampleStyleSheet()
    story = [Paragraph("Weather Records Export", styles["Title"]), Spacer(1, 16)]

    for r in records:
        story.append(Paragraph(f"Record #{r.get('id')} — {r.get('resolved_name')}", styles["Heading2"]))
        meta = (
            f"Queried as: {r.get('location_query')}<br/>"
            f"Coordinates: {r.get('latitude')}, {r.get('longitude')}<br/>"
            f"Date range: {r.get('start_date')} to {r.get('end_date')}<br/>"
            f"Notes: {r.get('notes') or '-'}"
        )
        story.append(Paragraph(meta, styles["Normal"]))
        story.append(Spacer(1, 8))

        table_data = [["Date", "Max (°C)", "Min (°C)", "Mean (°C)"]]
        for day in r.get("daily_weather", []):
            table_data.append([
                str(day.get("date")), str(day.get("temp_max_c")),
                str(day.get("temp_min_c")), str(day.get("temp_mean_c")),
            ])
        table = Table(table_data, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
        ]))
        story.append(table)
        story.append(Spacer(1, 20))

    doc.build(story)
    return buf.getvalue()


EXPORTERS = {
    "json": (to_json, "application/json", "json"),
    "csv": (to_csv, "text/csv", "csv"),
    "xml": (to_xml, "application/xml", "xml"),
    "markdown": (to_markdown, "text/markdown", "md"),
    "pdf": (to_pdf, "application/pdf", "pdf"),
}
