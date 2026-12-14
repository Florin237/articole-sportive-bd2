"""Etapa 5: rapoarte exportabile în CSV, Excel (.xlsx) și PDF.

Fiecare raport este o interogare SQL (JOIN-uri, GROUP BY, funcții de agregare, subinterogări).
Rezultatul se poate exporta în trei formate, generate doar cu biblioteca standard Python:

- CSV:   modulul csv, UTF-8 cu BOM și separator „;” (se deschide corect în Excel cu setări românești);
- Excel: un fișier .xlsx este o arhivă ZIP cu fișiere XML (standardul Office Open XML), scrisă cu zipfile;
- PDF:   documentul PDF este scris direct (obiecte, pagini, fontul standard Helvetica), fără biblioteci externe.

Folosit de app.py la rutele /api/reports și /api/reports/<nume>.<csv|xlsx|pdf>.
"""

from __future__ import annotations

import csv
import io
import sqlite3
import unicodedata
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape as xml_escape

ADMIN, EDITOR = "administrator", "editor"
STAFF = (ADMIN, EDITOR)

# Numărul maxim de rânduri puse în PDF (un PDF cu zeci de mii de rânduri nu mai este util de citit;
# exporturile CSV și Excel conțin întotdeauna toate rândurile).
PDF_MAX_ROWS = 2000

# Subinterogări reutilizate: numărul de comentarii vizibile și de reacții pentru fiecare articol.
# Folosesc indecșii idx_comments_articol_status_data și idx_reactions_articol din etapa 4.
_COMMENTS_PER_ARTICLE = "SELECT article_id, COUNT(*) AS n FROM comments WHERE status='visible' GROUP BY article_id"
_REACTIONS_PER_ARTICLE = "SELECT article_id, COUNT(*) AS n FROM reactions GROUP BY article_id"

# Tipuri de coloane: text, int (număr întreg), dec (număr zecimal).
REPORTS: Dict[str, Dict[str, Any]] = {
    "articole": {
        "title": "Clasamentul articolelor",
        "description": "Toate articolele, cu autorul, categoria, etichetele, numărul de comentarii vizibile și de reacții. Ordonate după reacții.",
        "roles": STAFF,
        "totals": False,
        "columns": [
            ("article_id", "ID", "int"), ("titlu", "Titlu", "text"), ("categorie", "Categorie", "text"),
            ("autor", "Autor", "text"), ("stare", "Stare", "text"), ("publicat", "Publicat la", "text"),
            ("etichete", "Etichete", "text"), ("comentarii", "Comentarii", "int"), ("reactii", "Reacții", "int"),
        ],
        "sql": """
            SELECT a.article_id, a.title AS titlu, c.name AS categorie, u.display_name AS autor,
                   CASE a.status WHEN 'published' THEN 'publicat' ELSE 'ciornă' END AS stare,
                   COALESCE(substr(a.published_at, 1, 10), '') AS publicat,
                   COALESCE((SELECT GROUP_CONCAT(t.name, ', ') FROM article_tags at
                             JOIN tags t ON t.tag_id = at.tag_id WHERE at.article_id = a.article_id), '') AS etichete,
                   (SELECT COUNT(*) FROM comments cm WHERE cm.article_id = a.article_id AND cm.status = 'visible') AS comentarii,
                   (SELECT COUNT(*) FROM reactions r WHERE r.article_id = a.article_id) AS reactii
            FROM articles a
            JOIN categories c ON c.category_id = a.category_id
            JOIN users u ON u.user_id = a.author_id
            ORDER BY reactii DESC, comentarii DESC, a.article_id""",
    },
    "categorii": {
        "title": "Statistici pe categorii",
        "description": "Pentru fiecare categorie: articole publicate, ciorne, comentarii, reacții și data ultimei publicări (GROUP BY cu LEFT JOIN).",
        "roles": STAFF,
        "totals": True,
        "columns": [
            ("categorie", "Categorie", "text"), ("publicate", "Articole publicate", "int"), ("ciorne", "Ciorne", "int"),
            ("comentarii", "Comentarii", "int"), ("reactii", "Reacții", "int"), ("ultima", "Ultima publicare", "text"),
        ],
        "sql": """
            SELECT c.name AS categorie,
                   COALESCE(SUM(a.status = 'published'), 0) AS publicate,
                   COALESCE(SUM(a.status = 'draft'), 0) AS ciorne,
                   COALESCE(SUM(cc.n), 0) AS comentarii,
                   COALESCE(SUM(rr.n), 0) AS reactii,
                   COALESCE(substr(MAX(a.published_at), 1, 10), '') AS ultima
            FROM categories c
            LEFT JOIN articles a ON a.category_id = c.category_id
            LEFT JOIN ({}) cc ON cc.article_id = a.article_id
            LEFT JOIN ({}) rr ON rr.article_id = a.article_id
            GROUP BY c.category_id
            ORDER BY publicate DESC, c.name""".format(_COMMENTS_PER_ARTICLE, _REACTIONS_PER_ARTICLE),
    },
    "autori": {
        "title": "Activitatea autorilor",
        "description": "Pentru fiecare autor: articole publicate și ciorne, comentarii și reacții primite, media de reacții pe articol publicat.",
        "roles": STAFF,
        "totals": True,
        "columns": [
            ("autor", "Autor", "text"), ("rol", "Rol", "text"), ("publicate", "Publicate", "int"), ("ciorne", "Ciorne", "int"),
            ("comentarii", "Comentarii primite", "int"), ("reactii", "Reacții primite", "int"),
            ("medie", "Reacții / articol", "dec"),
        ],
        "sql": """
            SELECT u.display_name AS autor, r.name AS rol,
                   SUM(a.status = 'published') AS publicate,
                   SUM(a.status = 'draft') AS ciorne,
                   COALESCE(SUM(cc.n), 0) AS comentarii,
                   COALESCE(SUM(rr.n), 0) AS reactii,
                   ROUND(COALESCE(SUM(CASE WHEN a.status = 'published' THEN rr.n END), 0) * 1.0
                         / NULLIF(SUM(a.status = 'published'), 0), 2) AS medie
            FROM users u
            JOIN roles r ON r.role_id = u.role_id
            JOIN articles a ON a.author_id = u.user_id
            LEFT JOIN ({}) cc ON cc.article_id = a.article_id
            LEFT JOIN ({}) rr ON rr.article_id = a.article_id
            GROUP BY u.user_id
            ORDER BY reactii DESC, publicate DESC, u.display_name""".format(_COMMENTS_PER_ARTICLE, _REACTIONS_PER_ARTICLE),
    },
    "lunar": {
        "title": "Publicări pe luni",
        "description": "Câte articole s-au publicat în fiecare lună și câte comentarii și reacții au strâns (grupare după strftime).",
        "roles": STAFF,
        "totals": True,
        "columns": [
            ("luna", "Luna", "text"), ("articole", "Articole publicate", "int"),
            ("comentarii", "Comentarii", "int"), ("reactii", "Reacții", "int"),
        ],
        "sql": """
            SELECT strftime('%Y-%m', a.published_at) AS luna,
                   COUNT(*) AS articole,
                   COALESCE(SUM(cc.n), 0) AS comentarii,
                   COALESCE(SUM(rr.n), 0) AS reactii
            FROM articles a
            LEFT JOIN ({}) cc ON cc.article_id = a.article_id
            LEFT JOIN ({}) rr ON rr.article_id = a.article_id
            WHERE a.status = 'published' AND a.published_at IS NOT NULL
            GROUP BY luna
            ORDER BY luna DESC""".format(_COMMENTS_PER_ARTICLE, _REACTIONS_PER_ARTICLE),
    },
    "utilizatori": {
        "title": "Utilizatori și activitate",
        "description": "Toate conturile, cu rolul, starea, articolele scrise, comentariile, reacțiile date și sesiunile active. Doar pentru administrator.",
        "roles": (ADMIN,),
        "totals": False,
        "columns": [
            ("nume", "Nume", "text"), ("email", "Email", "text"), ("rol", "Rol", "text"), ("stare", "Stare", "text"),
            ("articole", "Articole", "int"), ("comentarii", "Comentarii", "int"), ("reactii", "Reacții date", "int"),
            ("sesiuni", "Sesiuni active", "int"),
        ],
        "sql": """
            SELECT u.display_name AS nume, u.email, r.name AS rol,
                   CASE u.is_active WHEN 1 THEN 'activ' ELSE 'dezactivat' END AS stare,
                   (SELECT COUNT(*) FROM articles a WHERE a.author_id = u.user_id) AS articole,
                   (SELECT COUNT(*) FROM comments cm WHERE cm.user_id = u.user_id) AS comentarii,
                   (SELECT COUNT(*) FROM reactions re WHERE re.user_id = u.user_id) AS reactii,
                   (SELECT COUNT(*) FROM sessions s WHERE s.user_id = u.user_id AND s.expires_at > :acum) AS sesiuni
            FROM users u
            JOIN roles r ON r.role_id = u.role_id
            ORDER BY r.role_id, u.display_name""",
    },
}

FORMATS = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


# ---------------------------------------------------------------- date

def available_reports(role: Optional[str]) -> List[Dict[str, Any]]:
    return [{"name": name, "title": spec["title"], "description": spec["description"],
             "columns": [label for _, label, _ in spec["columns"]]}
            for name, spec in REPORTS.items() if role in spec["roles"]]


def run_report(conn: sqlite3.Connection, name: str) -> Tuple[Dict[str, Any], List[List[Any]]]:
    """Rulează interogarea raportului și întoarce (definiția, rândurile ca liste de valori)."""
    spec = REPORTS[name]
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    params = {"acum": now} if ":acum" in spec["sql"] else {}
    keys = [key for key, _, _ in spec["columns"]]
    rows = [[row[key] for key in keys] for row in conn.execute(spec["sql"], params)]
    return spec, rows


def totals_row(spec: Dict[str, Any], rows: List[List[Any]]) -> Optional[List[Any]]:
    """Rândul TOTAL pentru coloanele întregi (sume). Media nu se adună, deci rămâne goală."""
    if not spec.get("totals") or not rows:
        return None
    total: List[Any] = []
    for index, (_, _, kind) in enumerate(spec["columns"]):
        if index == 0:
            total.append("TOTAL")
        elif kind == "int":
            total.append(sum(row[index] or 0 for row in rows))
        else:
            total.append("")
    return total


def format_number(value: Any, kind: str) -> str:
    if value is None or value == "":
        return ""
    if kind == "dec":
        return "{:.2f}".format(float(value)).replace(".", ",")
    return str(value)


def export(conn: sqlite3.Connection, name: str, fmt: str, generated_by: str) -> Tuple[bytes, str, str]:
    """Întoarce (conținutul fișierului, tipul MIME, numele fișierului)."""
    spec, rows = run_report(conn, name)
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")
    if fmt == "csv":
        data = to_csv(spec, rows)
    elif fmt == "xlsx":
        data = to_xlsx(spec, rows, generated, generated_by)
    else:
        data = to_pdf(spec, rows, generated, generated_by)
    filename = "tribuna-{}-{}.{}".format(name, datetime.now().strftime("%Y-%m-%d"), fmt)
    return data, FORMATS[fmt], filename


# ---------------------------------------------------------------- CSV

def to_csv(spec: Dict[str, Any], rows: List[List[Any]]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    kinds = [kind for _, _, kind in spec["columns"]]
    writer.writerow([label for _, label, _ in spec["columns"]])
    total = totals_row(spec, rows)
    for row in rows + ([total] if total else []):
        writer.writerow([format_number(v, k) if k != "text" else ("" if v is None else v) for v, k in zip(row, kinds)])
    # BOM-ul UTF-8 îi spune lui Excel că fișierul conține diacritice în UTF-8.
    return ("﻿" + out.getvalue()).encode("utf-8")


# ---------------------------------------------------------------- Excel (.xlsx)

def _col_letter(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


def _xml_text(value: Any) -> str:
    text = "" if value is None else str(value)
    # XML nu acceptă caractere de control (în afară de tab și rând nou).
    text = "".join(ch for ch in text if ch in "\t\n" or ord(ch) >= 32)
    return xml_escape(text)


def to_xlsx(spec: Dict[str, Any], rows: List[List[Any]], generated: str, generated_by: str) -> bytes:
    columns = spec["columns"]
    ncols = len(columns)
    last_col = _col_letter(ncols - 1)
    # Stiluri (indici în cellXfs din styles.xml): 0 normal, 1 titlu, 2 antet, 3 întreg, 4 zecimal, 5 total text, 6 total număr, 7 notă
    sheet_rows: List[str] = []

    def cell(ref: str, value: Any, kind: str, style: int) -> str:
        if kind in ("int", "dec") and value not in (None, ""):
            return '<c r="{}" s="{}"><v>{}</v></c>'.format(ref, style, value)
        return '<c r="{}" s="{}" t="inlineStr"><is><t xml:space="preserve">{}</t></is></c>'.format(ref, style, _xml_text(value))

    sheet_rows.append('<row r="1" ht="24" customHeight="1">{}</row>'.format(cell("A1", "Tribuna · " + spec["title"], "text", 1)))
    note = "Generat la {} de {} · {} rânduri".format(generated, generated_by, len(rows))
    sheet_rows.append('<row r="2">{}</row>'.format(cell("A2", note, "text", 7)))
    header = "".join(cell("{}3".format(_col_letter(i)), label, "text", 2) for i, (_, label, _) in enumerate(columns))
    sheet_rows.append('<row r="3" ht="20" customHeight="1">{}</row>'.format(header))
    r = 4
    for row in rows:
        cells = []
        for i, (value, (_, _, kind)) in enumerate(zip(row, columns)):
            style = {"int": 3, "dec": 4}.get(kind, 0)
            cells.append(cell("{}{}".format(_col_letter(i), r), value, kind, style))
        sheet_rows.append('<row r="{}">{}</row>'.format(r, "".join(cells)))
        r += 1
    last_data_row = r - 1
    total_xml = ""
    if spec.get("totals") and rows:
        # Rândul TOTAL folosește formule Excel (SUM), ca valorile să se recalculeze dacă se modifică tabelul.
        cells = []
        for i, (_, _, kind) in enumerate(columns):
            ref = "{}{}".format(_col_letter(i), r)
            if i == 0:
                cells.append(cell(ref, "TOTAL", "text", 5))
            elif kind == "int":
                col = _col_letter(i)
                value = sum(row[i] or 0 for row in rows)
                cells.append('<c r="{}" s="6"><f>SUM({}4:{}{})</f><v>{}</v></c>'.format(ref, col, col, last_data_row, value))
            else:
                cells.append(cell(ref, "", "text", 5))
        total_xml = '<row r="{}">{}</row>'.format(r, "".join(cells))
    widths = []
    for i, (_, label, kind) in enumerate(columns):
        longest = max([len(label)] + [len(str(row[i] or "")) for row in rows[:500]])
        widths.append(min(max(longest + 3, 9 if kind != "text" else 12), 60))
    cols_xml = "".join('<col min="{0}" max="{0}" width="{1}" customWidth="1"/>'.format(i + 1, w) for i, w in enumerate(widths))
    autofilter = '<autoFilter ref="A3:{}{}"/>'.format(last_col, max(last_data_row, 3))
    sheet = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheetViews><sheetView workbookViewId="0"><pane ySplit="3" topLeftCell="A4" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
        '<cols>{}</cols><sheetData>{}{}</sheetData>{}'
        '<pageSetup orientation="landscape" fitToWidth="1" fitToHeight="0"/>'
        '</worksheet>'
    ).format(cols_xml, "".join(sheet_rows), total_xml, autofilter)

    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<numFmts count="1"><numFmt numFmtId="164" formatCode="0.00"/></numFmts>'
        '<fonts count="5">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="15"/><color rgb="FF0D1B2A"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/></font>'
        '<font><i/><sz val="10"/><color rgb="FF70808E"/><name val="Calibri"/></font>'
        '</fonts>'
        '<fills count="4">'
        '<fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF0D1B2A"/><bgColor indexed="64"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFCE4D9"/><bgColor indexed="64"/></patternFill></fill>'
        '</fills>'
        '<borders count="2"><border/><border><top style="thin"><color rgb="FFF06A37"/></top></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="8">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        '<xf numFmtId="0" fontId="2" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
        '<xf numFmtId="1" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
        '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
        '<xf numFmtId="0" fontId="3" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1"/>'
        '<xf numFmtId="1" fontId="3" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyNumberFormat="1"/>'
        '<xf numFmtId="0" fontId="4" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        '</cellXfs>'
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        '</styleSheet>'
    )
    sheet_name = _xml_text(spec["title"][:31])
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="{}" sheetId="1" r:id="rId1"/></sheets>'
        '<definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">\'{}\'!$A$3:${}${}</definedName></definedNames>'
        '</workbook>'
    ).format(sheet_name, sheet_name.replace("'", "''"), last_col, max(last_data_row, 3))
    files = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
            '</Types>'),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            '</Relationships>'),
        "docProps/core.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            '<dc:title>{}</dc:title><dc:creator>Tribuna</dc:creator></cp:coreProperties>').format(_xml_text(spec["title"])),
        "xl/workbook.xml": workbook,
        "xl/_rels/workbook.xml.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '</Relationships>'),
        "xl/worksheets/sheet1.xml": sheet,
        "xl/styles.xml": styles,
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in files.items():
            archive.writestr(path, content.encode("utf-8"))
    return buffer.getvalue()


# ---------------------------------------------------------------- PDF

# Lățimile caracterelor ASCII 32..126 din fonturile standard PDF Helvetica și Helvetica-Bold
# (unități la 1000, din fișierele AFM Adobe). Sunt necesare ca textul să încapă în coloane.
_HELV = [int(x) for x in (
    "278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,278,278,584,584,584,556,"
    "1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,"
    "333,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584").split(",")]
_HELV_BOLD = [int(x) for x in (
    "278,333,474,556,556,889,722,238,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,333,333,584,584,584,611,"
    "975,722,722,722,722,667,611,778,722,278,556,722,611,833,722,778,667,778,722,667,611,722,667,944,667,667,611,333,278,333,584,556,"
    "333,556,611,556,611,556,333,611,611,278,278,556,278,889,611,611,611,611,389,556,333,611,556,778,556,556,500,389,280,389,584").split(",")]

# Literele românești ă, ș, ț nu există în codificarea standard WinAnsi. Le punem pe coduri libere
# din WinAnsi printr-un dicționar /Differences (glyph-urile există în fontul Helvetica).
_EXTRA_GLYPHS = [("Ă", 0x81, "Abreve"), ("ă", 0x8D, "abreve"), ("Ș", 0x8F, "Scommaaccent"),
                 ("ș", 0x90, "scommaaccent"), ("Ț", 0x9D, "Tcommaaccent"), ("ț", 0x7F, "tcommaaccent")]
_EXTRA_CODES = {ch: code for ch, code, _ in _EXTRA_GLYPHS}
_EXTRA_CODES.update({"Ş": 0x8F, "ş": 0x90, "Ţ": 0x9D, "ţ": 0x7F})  # variantele cu sedilă


def _pdf_bytes(text: str) -> bytes:
    out = bytearray()
    for ch in text:
        if ch in _EXTRA_CODES:
            out.append(_EXTRA_CODES[ch])
            continue
        try:
            encoded = ch.encode("cp1252")
        except UnicodeEncodeError:
            base = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore")
            encoded = base[:1] or b"?"
        out.extend(encoded)
    return bytes(out)


def _text_width(text: str, size: float, bold: bool = False) -> float:
    table = _HELV_BOLD if bold else _HELV
    total = 0
    for ch in text:
        code = ord(ch)
        if not 32 <= code <= 126:
            base = unicodedata.normalize("NFKD", ch)[:1]
            code = ord(base) if base and 32 <= ord(base) <= 126 else 0
        total += table[code - 32] if code else 556
    return total * size / 1000.0


def _fit(text: str, width: float, size: float, bold: bool = False) -> str:
    if _text_width(text, size, bold) <= width:
        return text
    while text and _text_width(text + "...", size, bold) > width:
        text = text[:-1]
    return text.rstrip() + "..."


def _pdf_string(text: str) -> bytes:
    raw = _pdf_bytes(text)
    return b"(" + raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def _rgb(hex_color: str) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return "{:.3f} {:.3f} {:.3f}".format(r, g, b)


class _Page:
    def __init__(self) -> None:
        self.ops: List[bytes] = []

    def rect(self, x: float, y: float, w: float, h: float, color: str) -> None:
        self.ops.append("{} rg {:.2f} {:.2f} {:.2f} {:.2f} re f".format(_rgb(color), x, y, w, h).encode())

    def line(self, x1: float, y1: float, x2: float, y2: float, color: str, width: float = 0.5) -> None:
        self.ops.append("{} RG {:.2f} w {:.2f} {:.2f} m {:.2f} {:.2f} l S".format(_rgb(color), width, x1, y1, x2, y2).encode())

    def text(self, x: float, y: float, value: str, size: float, color: str = "182B3C", bold: bool = False) -> None:
        font = "F2" if bold else "F1"
        self.ops.append("BT /{} {:.2f} Tf {} rg {:.2f} {:.2f} Td ".format(font, size, _rgb(color), x, y).encode()
                        + _pdf_string(value) + b" Tj ET")


def to_pdf(spec: Dict[str, Any], rows: List[List[Any]], generated: str, generated_by: str) -> bytes:
    page_w, page_h, margin = 842.0, 595.0, 36.0  # A4 orientat peisaj, în puncte (1/72 inch)
    size, row_h, head_h = 8.5, 15.0, 19.0
    columns = spec["columns"]
    kinds = [kind for _, _, kind in columns]
    truncated = len(rows) > PDF_MAX_ROWS
    shown = rows[:PDF_MAX_ROWS]
    total = totals_row(spec, rows)

    def cell_text(value: Any, kind: str) -> str:
        return format_number(value, kind) if kind != "text" else ("" if value is None else str(value))

    # Lățimile coloanelor: lățimea naturală a conținutului, apoi scalate să încapă exact pe pagină.
    usable = page_w - 2 * margin
    natural = []
    for i, (_, label, kind) in enumerate(columns):
        widest = _text_width(label, size, True)
        for row in shown[:300] + ([total] if total else []):
            widest = max(widest, _text_width(cell_text(row[i], kind), size))
        natural.append(min(widest, 260.0) + 12)
    scale = usable / sum(natural)
    widths = [w * scale for w in natural]

    pages: List[_Page] = []
    page: Optional[_Page] = None
    y = 0.0

    def new_page() -> None:
        nonlocal page, y
        page = _Page()
        pages.append(page)
        top = page_h - margin
        page.rect(margin, top - 4, 26, 4, "F06A37")
        page.text(margin, top - 24, "Tribuna · " + spec["title"], 17, "0D1B2A", bold=True)
        subtitle = "Generat la {} de {} · {} rânduri".format(generated, generated_by, len(rows))
        if truncated:
            subtitle += " · PDF-ul conține primele {} (CSV și Excel conțin toate rândurile)".format(PDF_MAX_ROWS)
        page.text(margin, top - 39, subtitle, 8.5, "70808E")
        y = top - 56
        page.rect(margin, y - head_h, usable, head_h, "0D1B2A")
        x = margin
        for (_, label, kind), w in zip(columns, widths):
            label = _fit(label, w - 10, size, True)
            tx = x + w - 5 - _text_width(label, size, True) if kind != "text" else x + 5
            page.text(tx, y - head_h + 6, label, size, "FFFFFF", bold=True)
            x += w
        y -= head_h

    def draw_row(values: Sequence[Any], index: int, is_total: bool = False) -> None:
        nonlocal y
        if page is None or y - row_h < margin + 24:
            new_page()
        assert page is not None
        if is_total:
            page.rect(margin, y - row_h, usable, row_h, "FCE4D9")
            page.line(margin, y, margin + usable, y, "F06A37", 1)
        elif index % 2:
            page.rect(margin, y - row_h, usable, row_h, "F3F5F2")
        x = margin
        for value, kind, w in zip(values, kinds, widths):
            text = _fit(cell_text(value, kind), w - 10, size, is_total)
            tx = x + w - 5 - _text_width(text, size, is_total) if kind != "text" else x + 5
            page.text(tx, y - row_h + 4.5, text, size, "182B3C", bold=is_total)
            x += w
        y -= row_h

    new_page()
    if not shown:
        assert page is not None
        page.text(margin + 5, y - 16, "Nu există date pentru acest raport.", 9, "70808E")
    for i, row in enumerate(shown):
        draw_row(row, i)
    if total:
        draw_row(total, 0, is_total=True)

    for number, pg in enumerate(pages, 1):
        pg.line(margin, margin + 10, page_w - margin, margin + 10, "E2E7E6")
        pg.text(margin, margin - 2, "Tribuna · proiect Baze de date 2 · raport generat din baza SQLite", 7.5, "70808E")
        label = "Pagina {} din {}".format(number, len(pages))
        pg.text(page_w - margin - _text_width(label, 7.5), margin - 2, label, 7.5, "70808E")

    # Asamblarea documentului: obiectele 1-4 sunt fixe, apoi câte două obiecte (pagină + conținut) pe pagină.
    differences = " ".join("{} /{}".format(code, glyph) for _, code, glyph in _EXTRA_GLYPHS)
    objects: List[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",  # /Pages, completat mai jos
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding << /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [{}] >> >>".format(differences).encode(),
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding << /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [{}] >> >>".format(differences).encode(),
    ]
    kids = []
    for pg in pages:
        stream = b"\n".join(pg.ops)
        page_id, content_id = len(objects) + 1, len(objects) + 2
        kids.append("{} 0 R".format(page_id))
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {:.0f} {:.0f}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {} 0 R >>"
                       .format(page_w, page_h, content_id).encode())
        objects.append("<< /Length {} >>\nstream\n".format(len(stream)).encode() + stream + b"\nendstream")
    objects[1] = "<< /Type /Pages /Kids [{}] /Count {} >>".format(" ".join(kids), len(pages)).encode()
    info_id = len(objects) + 1
    objects.append(b"<< /Title " + _pdf_string("Tribuna - " + spec["title"]) + b" /Producer (Tribuna, Python) >>")

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out.extend("{} 0 obj\n".format(number).encode() + body + b"\nendobj\n")
    xref = len(out)
    out.extend("xref\n0 {}\n0000000000 65535 f \n".format(len(objects) + 1).encode())
    for offset in offsets:
        out.extend("{:010d} 00000 n \n".format(offset).encode())
    out.extend("trailer\n<< /Size {} /Root 1 0 R /Info {} 0 R >>\nstartxref\n{}\n%%EOF\n".format(len(objects) + 1, info_id, xref).encode())
    return bytes(out)
