"""Typed, read-only document parsing with source locators; never edits originals."""

import csv
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime, time, timedelta, timezone
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path

import openpyxl
import xlrd
from pypdf import PdfReader


class PlainHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.ignore = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.ignore += 1
        if tag in ("br", "p", "div"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.ignore = max(0, self.ignore - 1)

    def handle_data(self, data):
        if not self.ignore:
            self.parts.append(data)


def scalar(value):
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, timedelta):
        return str(value)
    return value


def workbook_tables(data: bytes, suffix: str):
    tables = []
    if suffix == ".xls" and data.startswith(b"PK"):
        suffix = ".xlsx"
    if suffix == ".xls" and not data.startswith(bytes.fromhex("D0CF11E0")):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252")
        return [
            {
                "sheet": "TSV (source extension XLS)",
                "rows": list(csv.reader(io.StringIO(text), delimiter="\t")),
            }
        ]
    if suffix == ".xls":
        book = xlrd.open_workbook(file_contents=data)
        for sheet in book.sheets():
            rows = []
            for row in sheet.get_rows():
                rows.append(
                    [
                        xlrd.xldate.xldate_as_datetime(c.value, book.datemode).isoformat()
                        if c.ctype == xlrd.XL_CELL_DATE
                        else c.value
                        for c in row
                    ]
                )
            tables.append({"sheet": sheet.name, "rows": rows})
    else:
        book = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
        for sheet in book:
            tables.append(
                {"sheet": sheet.title, "rows": [[scalar(v) for v in row] for row in sheet.values]}
            )
        book.close()
    return tables


def parse_document(name: str, data: bytes):
    suffix = Path(name).suffix.lower()
    sections = []
    tables = []
    warnings = []
    if suffix in (".xlsx", ".docx"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if (
                len(archive.infolist()) > 5000
                or sum(i.file_size for i in archive.infolist()) > 100 * 1024 * 1024
            ):
                raise ValueError("ARCHIVE_EXPANSION_LIMIT")
    if suffix in (".xls", ".xlsx"):
        tables = workbook_tables(data, suffix)
    elif suffix == ".csv":
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252")
            warnings.append("CSV_DECODED_CP1252")
        tables = [{"sheet": "CSV", "rows": list(csv.reader(io.StringIO(text)))}]
    elif suffix == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        if len(reader.pages) > 200:
            raise ValueError("PDF_PAGE_LIMIT")
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            sections.append({"locator": {"page": i + 1}, "text": text})
            if not text.strip():
                warnings.append(f"PAGE_{i + 1}_NEEDS_OCR")
    elif suffix == ".docx":
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            xml = archive.read("word/document.xml")
        if b"<!DOCTYPE" in xml.upper():
            raise ValueError("XML_DOCTYPE_NOT_SUPPORTED")
        root = ET.fromstring(xml)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        for i, paragraph in enumerate(root.findall(".//w:body/w:p", ns)):
            text = "".join(t.text or "" for t in paragraph.findall(".//w:t", ns))
            sections.append({"locator": {"paragraph": i + 1}, "text": text})
        for i, table in enumerate(root.findall(".//w:tbl", ns)):
            rows = [
                [
                    "".join(t.text or "" for t in cell.findall(".//w:t", ns))
                    for cell in row.findall("w:tc", ns)
                ]
                for row in table.findall("w:tr", ns)
            ]
            tables.append({"sheet": f"Table {i + 1}", "rows": rows})
    elif suffix in (".txt", ".md"):
        sections = [
            {"locator": {"line": i + 1}, "text": line}
            for i, line in enumerate(data.decode("utf-8-sig").splitlines())
        ]
    elif suffix == ".eml":
        message, _ = parse_eml(data)
        sections = [{"locator": {"message_id": message["messageId"]}, "text": message["body"]}]
    elif suffix in (".png", ".jpg", ".jpeg"):
        warnings.append("IMAGE_REQUIRES_REVIEW_OR_OCR")
    else:
        warnings.append("UNSUPPORTED_FILE_FORMAT_MANUAL_REVIEW_REQUIRED")
    for table in tables:
        if len(table["rows"]) > 100000:
            raise ValueError("TABLE_ROW_LIMIT")
        for i, row in enumerate(table["rows"]):
            if any(v is not None and str(v).strip() for v in row):
                sections.append(
                    {
                        "locator": {"sheet": table["sheet"], "row": i + 1},
                        "text": " | ".join(
                            f"{j + 1}: {v}"
                            for j, v in enumerate(row)
                            if v is not None and str(v).strip()
                        ),
                    }
                )
    return {"sections": sections, "tables": tables, "warnings": warnings}


def parse_eml(data: bytes):
    message = BytesParser(policy=policy.default).parsebytes(data)
    body = message.get_body(preferencelist=("plain", "html"))
    text = body.get_content() if body else ""
    if body and body.get_content_type() == "text/html":
        parser = PlainHTML()
        parser.feed(text)
        text = "".join(parser.parts)
    raw_date = message.get("date")
    stamp = ""
    if raw_date:
        try:
            stamp = (
                raw_date.datetime.astimezone(timezone.utc).isoformat()
                if raw_date.datetime.tzinfo
                else ""
            )
        except (ValueError, AttributeError):
            pass
    attachments = []
    for part in message.iter_attachments():
        payload = part.get_payload(decode=True)
        if payload is None:
            payload = part.as_bytes()
        attachments.append((part.get_filename() or "unnamed-attachment", payload))
    return {
        "messageId": str(message.get("message-id", "")),
        "inReplyTo": str(message.get("in-reply-to", "")),
        "references": str(message.get("references", "")),
        "subject": str(message.get("subject", "(No subject)")),
        "from": str(message.get("from", "")),
        "to": str(message.get("to", "")),
        "cc": str(message.get("cc", "")),
        "date": stamp,
        "body": text,
        "customer": "",
        "order": "",
        "product": "",
        "batch": "",
        "reviewed": False,
    }, attachments


def unquoted(body: str):
    # Original text remains intact. Only retrieval context omits repeated quoted replies.
    return re.split(
        r"(?m)^\s*(?:On .+wrote:|>+|[-_]{5,}|[- ]*Original Message[- ]*)", body, maxsplit=1
    )[0].strip()


def message_time(stamp):
    try:
        parsed = datetime.fromisoformat(stamp)
        return parsed.timestamp() if parsed.tzinfo else float("inf")
    except (ValueError, TypeError):
        return float("inf")
