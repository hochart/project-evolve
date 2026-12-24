"""Turn a document into [(place, text)], for example [("page 3", "...")]. Everything happens on this computer."""
import csv
import html
import io
import json
import re
import sys
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Tuple
from xml.etree import ElementTree as ET

PDF_LIB = Path(__file__).resolve().parent / "vendor" / "pypdf-7.4.2-py3-none-any.whl"
TEXT = {".txt", ".md", ".markdown", ".rst", ".log"}
KINDS = {".pdf", ".docx", ".xlsx", ".pptx", ".csv", ".tsv", ".html", ".htm"} | TEXT
MAX_XML = 80 * 1024 * 1024  # one unpacked part; stops a small file from unpacking into something huge
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
X = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
Part = Tuple[str, str]


def _xml(z: zipfile.ZipFile, name: str):
    if z.getinfo(name).file_size > MAX_XML:
        raise ValueError("It is too large to read")
    return ET.fromstring(z.read(name))


def _decode(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _table(rows: List[List[str]], place: str) -> List[Part]:
    """Rows in small groups, each with the header row again so a group makes sense alone."""
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        return []
    line = lambda r: " | ".join(re.sub(r"\s+", " ", c).strip() for c in r).rstrip(" |")
    head, out, group, size = line(rows[0]), [], [], 0
    for r in rows[1:] or [[]]:
        s = line(r)
        if group and size + len(s) > 900:
            out.append((place, "\n".join([head] + group)))
            group, size = [], 0
        group.append(s)
        size += len(s)
    out.append((place, "\n".join([head] + group)))
    return out


def pdf(path: Path) -> List[Part]:
    sys.path.insert(0, str(PDF_LIB))
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("It has a password")
    parts = [(f"page {i}", p.extract_text() or "") for i, p in enumerate(reader.pages, 1)]
    if parts and sum(len(t.strip()) for _, t in parts) < 20:
        raise ValueError("It is a scan, so there is no text to read")
    return parts


def docx(path: Path) -> List[Part]:
    def text(p):
        return "".join(n.text or "" if n.tag == W + "t" else "\t" if n.tag == W + "tab" else "\n" if n.tag == W + "br" else "" for n in p.iter())
    with zipfile.ZipFile(path) as z:
        body, out = _xml(z, "word/document.xml").find(W + "body"), []
        for block in body.iter():
            if block.tag == W + "tr":
                out.append(" | ".join(" ".join(text(p) for p in c.iter(W + "p")).strip() for c in block.findall(W + "tc")))
            elif block.tag == W + "tbl":
                for p in block.iter(W + "p"):
                    p.set("seen", "1")
            elif block.tag == W + "p" and not block.get("seen"):
                out.append(text(block))
    return [("", "\n".join(out))]


def _date_styles(z: zipfile.ZipFile) -> List[bool]:
    if "xl/styles.xml" not in z.namelist():
        return []
    root = _xml(z, "xl/styles.xml")
    custom = {int(f.get("numFmtId")): re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", f.get("formatCode") or "") for f in root.iter(X + "numFmt")}
    is_date = lambda i: 14 <= i <= 22 or 45 <= i <= 47 or bool(re.search(r"[ymdh]", custom.get(i, ""), re.I))
    xfs = root.find(X + "cellXfs")
    return [is_date(int(x.get("numFmtId") or 0)) for x in xfs] if xfs is not None else []


def _date(value: str, base: datetime) -> str:
    try:
        d = base + timedelta(days=float(value))
    except (ValueError, OverflowError):
        return value
    d = (d + timedelta(milliseconds=500)).replace(microsecond=0)
    if float(value) < 1:
        return d.strftime("%H:%M")
    return d.strftime("%Y-%m-%d") if (d.hour, d.minute, d.second) == (0, 0, 0) else d.strftime("%Y-%m-%d %H:%M")


def _number(value: str) -> str:
    try:
        f = float(value)  # 0.30000000000000004 is how Excel stores 0.3
        return str(int(f)) if f.is_integer() and abs(f) < 1e15 else format(f, ".12g")
    except ValueError:
        return value


def xlsx(path: Path) -> List[Part]:
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        shared = ["".join(t.text or "" for t in s.iter(X + "t")) for s in _xml(z, "xl/sharedStrings.xml")] if "xl/sharedStrings.xml" in names else []
        dates = _date_styles(z)
        book = _xml(z, "xl/workbook.xml")
        pr = book.find(X + "workbookPr")
        base = datetime(1904, 1, 1) if pr is not None and pr.get("date1904") in ("1", "true") else datetime(1899, 12, 30)
        rel = {r.get("Id"): r.get("Target") for r in _xml(z, "xl/_rels/workbook.xml.rels")}
        out = []
        for s in book.iter(X + "sheet"):
            target = (rel.get(s.get(R + "id")) or "").lstrip("/")
            target = target if target.startswith("xl/") else "xl/" + target
            if target not in names or "worksheets/" not in target:
                continue
            rows = []
            for row in _xml(z, target).iter(X + "row"):
                cells = {}
                for n, c in enumerate(row.findall(X + "c")):
                    letters = re.match(r"[A-Z]+", c.get("r") or "")
                    col = 0
                    for ch in letters.group() if letters else "":
                        col = col * 26 + ord(ch) - 64
                    v, kind = c.find(X + "v"), c.get("t")
                    if kind == "inlineStr":
                        val = "".join(t.text or "" for t in c.iter(X + "t"))
                    elif v is None or v.text is None:
                        continue
                    elif kind == "s":
                        val = shared[int(v.text)] if int(v.text) < len(shared) else ""
                    elif kind == "b":
                        val = "yes" if v.text == "1" else "no"
                    elif kind in (None, "n"):
                        style = int(c.get("s") or 0)
                        val = _date(v.text, base) if style < len(dates) and dates[style] else _number(v.text)
                    else:
                        val = v.text
                    cells[(col or n + 1) - 1] = val
                if cells:
                    rows.append([cells.get(i, "") for i in range(min(max(cells) + 1, 200))])
            out += _table(rows, f"sheet {s.get('name')}")
        return out


def pptx(path: Path) -> List[Part]:
    with zipfile.ZipFile(path) as z:
        slides = sorted((int(m.group(1)), n) for n in z.namelist() if (m := re.fullmatch(r"ppt/slides/slide(\d+)\.xml", n)))
        return [(f"slide {i}", "\n".join("".join(t.text or "" for t in p.iter(A + "t")) for p in _xml(z, n).iter(A + "p"))) for i, n in slides]


def extract(path: Path) -> List[Part]:
    kind = path.suffix.lower()
    if kind == ".pdf":
        return pdf(path)
    if kind in (".docx", ".xlsx", ".pptx"):
        try:
            return {".docx": docx, ".xlsx": xlsx, ".pptx": pptx}[kind](path)
        except (zipfile.BadZipFile, KeyError, ET.ParseError):
            raise ValueError("It is damaged or has a password") from None
    text = _decode(path.read_bytes())
    if kind in (".csv", ".tsv"):
        try:
            dialect = csv.Sniffer().sniff(text[:5000], ",;\t|")
        except csv.Error:
            dialect = csv.excel_tab if kind == ".tsv" else csv.excel
        return _table(list(csv.reader(io.StringIO(text), dialect)), "")
    if kind in (".html", ".htm"):
        text = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", text)
        text = html.unescape(re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?i)</(p|div|li|tr|h\d)>|<br\s*/?>", "\n", text)))
    return [("", text)]


if __name__ == "__main__":  # PDFs are read in a separate process, so a broken one can't freeze Evolve
    try:
        result = {"parts": extract(Path(sys.argv[1]))}
    except ValueError as e:
        result = {"error": str(e)}
    except ImportError:
        result = {"error": "Reading PDFs needs Python 3.11 or newer"}
    except Exception:
        result = {"error": "It couldn't be read"}
    sys.stdout.buffer.write(json.dumps(result).encode("utf-8"))
