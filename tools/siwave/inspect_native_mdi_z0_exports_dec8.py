"""Read-only IronPython2.7 native Z0 HTML/CSV inspection, with new JSON only.

Call inspect_exports(config), then print_summary(result). No COM, solver,
shell, CAD/archive/project writes or network access. All files must be inside
the actual fresh z8 project directory. HTML plots are images, not numeric data.
"""

import hashlib
import json
import math
import os

try:
    from html.parser import HTMLParser
    from urllib.parse import unquote
except ImportError:
    from urllib import unquote

    from HTMLParser import HTMLParser


PROJECT_TAIL = "/runs/z8565661de7642/p.siw"
SIMULATION = "DEC8_MDI_100MHz"
NETS = tuple(
    p + "_" + d + "_" + leg for p in ("ETH", "KETH") for d in ("TX", "RX") for leg in ("P", "N")
)
HEADER = [
    "Type",
    "Net",
    "Layer",
    "Start Point X (mm)",
    "Start Point Y (mm)",
    "End Point X (mm)",
    "End Point Y (mm)",
    "Impedance (ohms)",
    "Impedance Deviation (%)",
]
MAX_FILE_BYTES = 20000000


def require(value, message):
    if not value:
        raise ValueError(message)


def canonical(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def contained(path, root):
    value, parent = canonical(path), canonical(root)
    require(value == parent or value.startswith(parent + os.sep), "Path escapes export scope")
    return path


def digest(path):
    value = hashlib.sha256()
    with open(path, "rb") as stream:
        while True:
            block = stream.read(1048576)
            if not block:
                break
            value.update(block)
    return value.hexdigest()


def read_asset(path):
    size = os.path.getsize(path)
    require(0 < size <= MAX_FILE_BYTES, "Empty or oversized export")
    with open(path, "rb") as stream:
        data = stream.read()
    require(len(data) == size, "Export size changed during read")
    try:
        text, encoding = data.decode("utf-8-sig"), "utf-8-sig"
    except UnicodeDecodeError:
        text, encoding = data.decode("cp1252"), "cp1252"
    return {
        "text": text,
        "encoding": encoding,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def read_text(path):
    asset = read_asset(path)
    return asset["text"], asset["encoding"]


def csv_rows(text):
    """Small Unicode-safe RFC-style CSV reader, avoiding Py2 csv Unicode traps."""
    rows, row, field = [], [], []
    quoted, closed, i = False, False, 0
    while i < len(text):
        c = text[i]
        if quoted:
            if c == '"':
                if i + 1 < len(text) and text[i + 1] == '"':
                    field.append('"')
                    i += 1
                else:
                    quoted, closed = False, True
            else:
                field.append(c)
        elif c == '"':
            require(not field and not closed, "Quote inside unquoted CSV field")
            quoted = True
        elif c in (",", "\r", "\n"):
            row.append("".join(field))
            field, closed = [], False
            if c != ",":
                if any(row):
                    rows.append(row)
                row = []
                if c == "\r" and i + 1 < len(text) and text[i + 1] == "\n":
                    i += 1
        else:
            require(not closed, "Unexpected characters after quoted CSV field")
            field.append(c)
        i += 1
    require(not quoted, "Unterminated quoted CSV field")
    if field or row or closed:
        row.append("".join(field))
        rows.append(row)
    return rows


def inspect_csv(text):
    rows = csv_rows(text)
    require(rows and rows[0] == HEADER, "Unexpected native flagged-table header")
    require(len(rows) <= 50001, "Unexpectedly large flagged table")
    records = []
    for index, row in enumerate(rows[1:], 2):
        require(
            len(row) == 9 and row[0] in ("Warning", "Violation") and row[1] in NETS,
            "Unexpected native flagged-table row",
        )
        require(bool(row[2]), "Missing layer")
        values = [float(x) for x in row[3:]]
        require(
            all(not math.isnan(v) and not math.isinf(v) for v in values), "Nonfinite native number"
        )
        x1, y1, x2, y2, z, deviation = values
        require(
            z > 0 and deviation >= 0 and abs(abs(z - 100) - deviation) <= 0.02,
            "Unexpected impedance/deviation for actual100ohm classifier",
        )
        records.append(
            {
                "csv_row": index,
                "type": row[0],
                "net": row[1],
                "layer": row[2],
                "start_mm": [x1, y1],
                "end_mm": [x2, y2],
                "impedance_ohm": z,
                "deviation_percent": deviation,
                "segment_length_mm": math.hypot(x2 - x1, y2 - y1),
            }
        )
    summary = []
    for net in NETS:
        for layer in sorted(set(r["layer"] for r in records if r["net"] == net)):
            selected = [r for r in records if r["net"] == net and r["layer"] == layer]
            summary.append(
                {
                    "net": net,
                    "layer": layer,
                    "flagged_leg_records": len(selected),
                    "minimum_flagged_record": min(selected, key=lambda r: r["impedance_ohm"]),
                    "maximum_flagged_record": max(selected, key=lambda r: r["impedance_ohm"]),
                    "longest_flagged_record": max(selected, key=lambda r: r["segment_length_mm"]),
                }
            )
    return {
        "flagged_leg_records": len(records),
        "records": records,
        "per_leg_layer": summary,
        "complete_segment_profile": False,
    }


class Tables(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self)
        self.tables, self.links, self.stack = [], [], []

    @staticmethod
    def finish_cell(frame):
        if frame["cell"] is not None:
            if frame["row"] is not None:
                frame["row"].append(" ".join("".join(frame["cell"]).split()))
            frame["cell"] = None

    @staticmethod
    def finish_row(frame):
        Tables.finish_cell(frame)
        if frame["row"] is not None and any(frame["row"]):
            frame["rows"].append(frame["row"])
        frame["row"] = None

    def handle_starttag(self, tag, attrs):
        tag, attrs = tag.lower(), dict(attrs)
        if tag in ("img", "a"):
            key = "src" if tag == "img" else "href"
            if key in attrs:
                self.links.append((tag, attrs[key]))
        if tag == "table":
            self.stack.append({"rows": [], "row": None, "cell": None})
        elif self.stack:
            frame = self.stack[-1]
            if tag == "tr":
                self.finish_row(frame)
                frame["row"] = []
            elif tag in ("td", "th"):
                self.finish_cell(frame)
                frame["cell"] = []
            elif tag == "br" and frame["cell"] is not None:
                frame["cell"].append(" ")

    def handle_endtag(self, tag):
        if not self.stack:
            return
        tag, frame = tag.lower(), self.stack[-1]
        if tag in ("td", "th"):
            self.finish_cell(frame)
        elif tag == "tr":
            self.finish_row(frame)
        elif tag == "table":
            self.finish_row(frame)
            self.tables.append(frame["rows"])
            self.stack.pop()

    def handle_data(self, text):
        if self.stack and self.stack[-1]["cell"] is not None:
            self.stack[-1]["cell"].append(text)

    def handle_entityref(self, name):
        self.handle_data(
            {"nbsp": " ", "amp": "&", "lt": "<", "gt": ">", "quot": '"'}.get(
                name, "&" + name + ";"
            )
        )

    def handle_charref(self, name):
        self.handle_data("&#" + name + ";")


def inspect_html(text, path, root):
    parser = Tables()
    parser.feed(text)
    parser.close()
    require(not parser.stack, "HTML report contains an incomplete table")
    require(
        len(parser.tables) <= 200 and all(len(t) <= 50000 for t in parser.tables),
        "HTML table limits exceeded",
    )
    links = []
    for kind, link in sorted(set(parser.links)):
        item = {"kind": kind, "link": link}
        if ":" in link or link.startswith(("/", "\\", "#")):
            item["read"] = False
        else:
            local = os.path.normpath(os.path.join(os.path.dirname(path), unquote(link)))
            try:
                contained(local, root)
                item["exists"] = os.path.isfile(local)
                if item["exists"]:
                    item.update(bytes=os.path.getsize(local), sha256=digest(local))
            except ValueError:
                item["scope_rejected"] = True
        links.append(item)
    return {
        "tables": parser.tables,
        "linked_assets": links,
        "plot_images_do_not_supply_machine_readable_complete_profiles": True,
    }


def inspect_exports(config):
    project = config["project_file"]
    require(
        canonical(project).replace("\\", "/").endswith(PROJECT_TAIL),
        "Only actual fresh z8 project allowed",
    )
    require(os.path.isfile(project), "Native project absent")
    root = config["export_root"]
    contained(root, os.path.dirname(project))
    require(os.path.isdir(root), "Export directory absent")
    require(
        config.get("html_file") or config.get("csv_file") or config.get("native_text_files"),
        "No export selected",
    )
    before = digest(project)
    result = {
        "simulation_name": SIMULATION,
        "native_project": PROJECT_TAIL.lstrip("/"),
        "native_project_sha256": before,
        "board_pass": False,
        "hardware_order_approval": False,
        "full_channel_qualified": False,
        "run_identity_requires_operator_provenance": True,
        "complete_numeric_profile_available": False,
    }
    for kind in ("html", "csv"):
        path = config.get(kind + "_file")
        if path:
            contained(path, root)
            asset = read_asset(path)
            text = asset["text"]
            value = inspect_csv(text) if kind == "csv" else inspect_html(text, path, root)
            value.update(
                file=os.path.relpath(path, root),
                encoding=asset["encoding"],
                bytes=asset["bytes"],
                sha256=asset["sha256"],
            )
            require(digest(path) == asset["sha256"], "Export changed during inspection")
            result[kind] = value
    candidates = config.get("native_text_files", [])
    require(
        isinstance(candidates, (list, tuple)) and len(candidates) <= 12,
        "Supply at most12 explicit native text files",
    )
    require(
        len(set(canonical(p) for p in candidates)) == len(candidates),
        "Duplicate native text candidate",
    )
    result["native_text_candidates"] = []
    for path in candidates:
        contained(path, root)
        require(
            os.path.splitext(path)[1].lower() in (".txt", ".htm", ".html", ""),
            "Only explicit native text candidates allowed",
        )
        asset = read_asset(path)
        lines = asset.pop("text").splitlines()
        require(len(lines) <= 100000, "Native text candidate exceeds line limit")
        asset.update(
            file=os.path.relpath(path, root),
            line_count=len(lines),
            first20lines=lines[:20],
            last3lines=lines[-3:],
            numeric_column_meanings_verified=False,
        )
        require(digest(path) == asset["sha256"], "Native text changed during inspection")
        result["native_text_candidates"].append(asset)
    require(digest(project) == before, "Native project changed during read-only inspection")
    result["native_project_preserved_by_this_inspection"] = True
    output = config.get("output_json")
    if output:
        contained(output, root)
        require(not os.path.exists(output), "Do not overwrite an existing inspection")
        fd = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
        with os.fdopen(fd, "wb") as stream:
            stream.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return result


def print_summary(result):
    print(
        "Z0_NATIVE_READONLY "
        + json.dumps(
            {
                k: v
                for k, v in result.items()
                if k not in ("html", "csv", "native_text_candidates")
            },
            sort_keys=True,
        )
    )
    if "csv" in result:
        print("Z0_FLAGGED_LOCATIONS " + json.dumps(result["csv"]["per_leg_layer"], sort_keys=True))
    if "html" in result:
        tables = [
            {"table_index": i, "rows": len(t), "first12rows": t[:12]}
            for i, t in enumerate(result["html"]["tables"])
        ]
        print("Z0_HTML_TABLES " + json.dumps(tables, sort_keys=True))
        print("Z0_HTML_ASSETS " + json.dumps(result["html"]["linked_assets"], sort_keys=True))
    if result.get("native_text_candidates"):
        print(
            "Z0_NATIVE_TEXT_SCHEMAS "
            + json.dumps(result["native_text_candidates"], sort_keys=True)
        )
