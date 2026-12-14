"""DMAcquire: a desktop GUI for recording numeric serial data to CSV.

Install and run:
1. Install Python 3, then open a terminal in this folder.
2. Install the required libraries with: python -m pip install pyserial reportlab
3. Run the app with: python app.py

The device should send one tab-separated line of numbers per reading, for
example: 23.5<TAB>120<TAB>0.42
Each baud rate is saved separately as <experiment>_<baud>baud.csv.
CSV files contain only a data header and measurements. Each run also creates
a project summary PDF beside its CSV.
"""

import csv
import html
import json
import math
import os
import queue
import re
import sys
import threading
import time
import tempfile
import webbrowser
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk

import serial
import serial.tools.list_ports

# Defaults used by the form. Change these if your device normally uses
# different serial settings or a different separator between values.
DEFAULT_PORT = "COM3"
DEFAULT_BAUD = 115200
DELIMITER = "\t"
SERIAL_TIMEOUT = 0.5
APP_DIRECTORY = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)


def get_default_export_directory():
    """Prefer the current user's Downloads folder when it is available."""
    downloads_directory = Path.home() / "Downloads"
    if downloads_directory.is_dir():
        return downloads_directory
    return APP_DIRECTORY


def parse_line(raw: bytes):
    """Convert one tab-separated serial line to numbers, or reject it."""
    try:
        text = raw.decode("ascii").strip()
    except UnicodeDecodeError:
        return None
    if not text:
        return None

    values = []
    try:
        for field in text.split(DELIMITER):
            try:
                value = int(field)
            except ValueError:
                value = float(field)
            if not math.isfinite(value):
                return None
            values.append(value)
    except ValueError:
        return None
    return values or None


def sanitize_experiment_name(value: str):
    """Make a project name safe to use as a Windows-compatible folder name."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value.strip()).rstrip(" .")
    if not name:
        raise ValueError("Enter a project or experiment name.")
    reserved_names = {"CON", "PRN", "AUX", "NUL"}
    reserved_names.update(
        f"{prefix}{number}"
        for prefix in ("COM", "LPT")
        for number in range(1, 10)
    )
    if name.split(".", 1)[0].upper() in reserved_names:
        name = f"_{name}"
    return name


def inspect_csv(path: Path):
    """Read the data table and identify older reports that need conversion."""
    if not path.exists() or path.stat().st_size == 0:
        return {
            "summary": None,
            "header": None,
            "data_rows": [],
            "decimal_places": None,
            "legacy": False,
            "header_only": False,
        }

    with path.open("r", newline="", encoding="utf-8-sig") as file:
        rows = list(csv.reader(file))
    if not rows:
        return {
            "summary": None,
            "header": None,
            "data_rows": [],
            "decimal_places": None,
            "legacy": False,
            "header_only": False,
        }

    if rows[0] == ["Experiment summary"]:
        summary = {}
        data_header_index = None
        for index, row in enumerate(rows[1:], start=1):
            if row and row[0] == "timestamp":
                data_header_index = index
                break
            if len(row) >= 2 and row[0]:
                summary[row[0]] = row[1]
        if data_header_index is None:
            raise ValueError("The existing report is missing its data-table header.")
        header = rows[data_header_index]
        if len(header) < 2:
            raise ValueError("The existing report has an invalid data-table header.")
        data_rows = [
            row for row in rows[data_header_index + 1:] if row
        ]
        for row_number, row in enumerate(data_rows, start=data_header_index + 2):
            if len(row) != len(header):
                raise ValueError(
                    f"CSV row {row_number} has {len(row)} fields; "
                    f"the data header has {len(header)}."
                )
        try:
            decimal_places = int(summary["Implied decimal places"])
        except (KeyError, ValueError) as exc:
            raise ValueError(
                "The existing report does not record its implied decimal places."
            ) from exc
        return {
            "summary": summary,
            "header": ["timestamp"] + [
                f"Data {index}" for index in range(1, len(header))
            ],
            "data_rows": data_rows,
            "decimal_places": decimal_places,
            "legacy": True,
        }

    header = rows[0]
    if len(header) < 2 or header[0] != "timestamp":
        raise ValueError("The existing CSV has an unsupported format.")
    data_rows = [row for row in rows[1:] if row]
    for row_number, row in enumerate(data_rows, start=2):
        if len(row) != len(header):
            raise ValueError(
                f"CSV row {row_number} has {len(row)} fields; "
                f"the data header has {len(header)}."
            )
    scales = []
    for index, column_name in enumerate(header[1:], start=1):
        match = re.fullmatch(
            rf"(?:Value|Data) {index} \(decimal places: (\d+)\)", column_name
        )
        scales.append(int(match.group(1)) if match else None)
    recorded_scales = [scale for scale in scales if scale is not None]
    if recorded_scales and (
        len(recorded_scales) != len(scales)
        or any(scale != recorded_scales[0] for scale in recorded_scales)
    ):
        raise ValueError("The existing CSV has inconsistent decimal-place headers.")
    decimal_places = recorded_scales[0] if recorded_scales else None
    has_legacy_headers = any(
        re.fullmatch(r"(?:Value|Data) \d+ \(decimal places: \d+\)", name)
        or re.fullmatch(r"Value \d+", name)
        for name in header[1:]
    )
    normalized_header = ["timestamp"] + [
        f"Data {index}" for index in range(1, len(header))
    ]
    return {
        "summary": None,
        "header": normalized_header,
        "data_rows": data_rows,
        "decimal_places": decimal_places,
        "legacy": has_legacy_headers,
    }


def write_data_csv(path: Path, header: list, data_rows: list):
    """Atomically write a plain CSV containing only its header and measurements."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", newline="", encoding="utf-8", dir=path.parent,
        prefix=f".{path.name}.", suffix=".tmp", delete=False,
    ) as temporary:
        temporary_path = Path(temporary.name)
        writer = csv.writer(temporary)
        if header is not None:
            writer.writerow(header)
            writer.writerows(data_rows)
        temporary.flush()
        os.fsync(temporary.fileno())
    try:
        os.replace(temporary_path, path)
    except OSError:
        temporary_path.unlink(missing_ok=True)
        raise


def load_project_metadata(path: Path, legacy_summary: dict | None):
    if path.exists():
        try:
            with path.open("r", encoding="utf-8") as file:
                metadata = json.load(file)
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Could not read project metadata '{path}': {exc}") from exc
        if not isinstance(metadata, dict):
            raise ValueError(f"Project metadata '{path}' must contain a JSON object.")
        return metadata

    legacy_summary = legacy_summary or {}
    description = legacy_summary.get("User summary", "")
    if description == "(not provided)":
        description = ""
    return {
        "description": description,
        "decimal_places": legacy_summary.get("Implied decimal places"),
        "intervals": [],
        "ports": [],
        "runs": [],
        "first_started": legacy_summary.get("First started"),
        "first_recorded": None,
    }


def save_project_metadata(path: Path, metadata: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent,
        prefix=f".{path.name}.", suffix=".tmp", delete=False,
    ) as temporary:
        temporary_path = Path(temporary.name)
        json.dump(metadata, temporary, ensure_ascii=True, indent=2)
        temporary.write("\n")
        temporary.flush()
        os.fsync(temporary.fileno())
    try:
        os.replace(temporary_path, path)
    except OSError:
        temporary_path.unlink(missing_ok=True)
        raise


def _pdf_text(value):
    """Escape text and replace characters unsupported by ReportLab's base font."""
    value = str(value).encode("cp1252", errors="replace").decode("cp1252")
    return html.escape(value).replace("\n", "<br/>")


MACHINE_DATA_GUIDES = [
    {
        "title": "Air Conditioning Trainer with Heat Pump (Computerized)",
        "columns": [
            ("Data 1", "Volt", "Electrical voltage (V)", "V"),
            ("Data 2", "Amp", "Electrical current (I)", "A"),
            ("Data 3", "P1", "Compressor suction pressure", "bar"),
            ("Data 4", "P2", "Compressor discharge pressure", "bar"),
            ("Data 5", "FL1", "Water flow rate / flow measurement (pulse-based)", "As configured"),
            ("Data 6", "T1", "Compressor inlet temperature", "°C"),
            ("Data 7", "T2", "Compressor outlet / condenser inlet temperature", "°C"),
            ("Data 8", "T3", "Condenser outlet temperature", "°C"),
            ("Data 9", "T4", "Evaporator inlet temperature", "°C"),
            ("Data 10", "T5", "Initial evaporator water temperature (T5i)", "°C"),
            ("Data 11", "T6", "Final evaporator water temperature (T5f)", "°C"),
            ("Data 12", "T7", "Initial condenser water temperature (T6i)", "°C"),
            ("Data 13", "T8", "Final condenser water temperature (T6f)", "°C"),
        ],
    },
    {
        "title": "Air Conditioning Trainer (Computerized)",
        "columns": [
            ("Data 1", "T1", "Compressor inlet temperature", "°C"),
            ("Data 2", "T2", "Compressor outlet temperature", "°C"),
            ("Data 3", "T3", "Condenser outlet temperature", "°C"),
            ("Data 4", "T4", "Evaporator inlet temperature", "°C"),
            ("Data 5", "T5", "Air duct outlet dry-bulb temperature", "°C"),
            ("Data 6", "T6", "Air duct outlet wet-bulb temperature", "°C"),
            ("Data 7", "T7", "Air duct inlet dry-bulb temperature", "°C"),
            ("Data 8", "T8", "Air duct inlet wet-bulb temperature", "°C"),
            ("Data 9", "Volt", "Electrical voltage (V)", "V"),
            ("Data 10", "Amp", "Electrical current (I)", "A"),
            ("Data 11", "P1", "Compressor suction pressure", "bar"),
            ("Data 12", "P2", "Compressor discharge pressure", "bar"),
        ],
    },
    {
        "title": "Heat Transfer Bench",
        "columns": [
            ("Data 1", "FH", "Hot water flow rate", "As configured"),
            ("Data 2", "SV", "Cold water flow rate / control valve setting", "As configured"),
            ("Data 3", "T1", "Hot water inlet temperature (condenser)", "°C"),
            ("Data 4", "T2", "Hot water outlet temperature (condenser)", "°C"),
            ("Data 5", "T3", "Cold water inlet temperature (condenser)", "°C"),
            ("Data 6", "T4", "Cold water outlet temperature (condenser)", "°C"),
            ("Data 7", "T5", "Temperature measurement 5", "°C"),
            ("Data 8", "T6", "Air inlet temperature", "°C"),
            ("Data 9", "T7", "Air outlet temperature", "°C"),
        ],
    },
]


def generate_summary_pdf(
    pdf_path: Path, csv_path: Path, settings: dict, metadata: dict,
    started_at: str, ended_at: str, elapsed_seconds: int, records_added: int,
    data_report: dict,
):
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus.doctemplate import LayoutError
        from reportlab.platypus import (
            Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
            TableStyle,
        )
    except ImportError as exc:
        raise RuntimeError(
            "PDF creation requires ReportLab. Install it with: "
            "python -m pip install reportlab"
        ) from exc

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DMAcquireTitle", parent=styles["Title"], alignment=TA_CENTER,
        textColor=colors.HexColor("#174a6e"), spaceAfter=12,
    )
    body_style = styles["BodyText"]
    guide_heading_style = ParagraphStyle(
        "GuideHeading", parent=styles["Heading2"],
        textColor=colors.HexColor("#174a6e"), spaceAfter=8,
    )
    guide_cell_style = ParagraphStyle(
        "GuideCell", parent=body_style, fontSize=7.5, leading=9,
    )
    elements = []
    logo_path = APP_DIRECTORY / "LOGO ICON.png"
    if logo_path.is_file():
        try:
            logo = Image(str(logo_path), width=0.8 * inch, height=0.8 * inch)
        except (OSError, ValueError) as exc:
            raise RuntimeError(f"Could not add the logo to the PDF: {exc}") from exc
        logo.hAlign = "CENTER"
        elements.extend([logo, Spacer(1, 8)])
    elements.append(Paragraph("DMAcquire Project Summary", title_style))
    elements.append(Paragraph(_pdf_text(settings["name"]), styles["Heading2"]))
    description = metadata.get("description", "").strip() or "(No project summary provided.)"
    elements.append(Paragraph(_pdf_text(description), body_style))
    elements.append(Spacer(1, 12))

    rows = [
        ["Project details", "Value"],
        ["Report generated", ended_at],
        ["Serial port", settings["port"]],
        ["Baud rate", str(settings["baud"])],
        ["Save interval", f'{settings["interval"]:g} seconds'],
        ["Implied decimal places", str(settings["decimal_places"])],
        ["Data columns", str(len(data_report["header"]) - 1
                             if data_report["header"] else 0)],
        ["This run started", started_at],
        ["This run ended", ended_at],
        ["This run duration", f"{elapsed_seconds} seconds"],
        ["This run records saved", str(records_added)],
        ["Total records in CSV", str(len(data_report["data_rows"]))],
        ["First recorded reading",
         data_report["data_rows"][0][0] if data_report["data_rows"] else "None"],
        ["Latest recorded reading",
         data_report["data_rows"][-1][0] if data_report["data_rows"] else "None"],
        ["CSV data file", str(csv_path)],
    ]
    table = Table(
        [[Paragraph(_pdf_text(cell), body_style) for cell in row] for row in rows],
        colWidths=[2.0 * inch, 4.7 * inch],
        repeatRows=1,
        hAlign="LEFT",
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#174a6e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b7c8d3")),
        ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#eaf1f5")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(
        f"Completed runs recorded: {len(metadata.get('runs', []))}",
        body_style,
    ))
    elements.append(PageBreak())
    elements.append(Paragraph(
        "Machine-Specific Data Interpretation Guide", title_style
    ))
    elements.append(Paragraph(
        "The recorded parameters depend on the connected machine or training "
        "equipment. Interpret each CSV data column using the matching "
        "machine-specific guide below.",
        body_style,
    ))
    elements.append(Spacer(1, 12))

    guide_table_style = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#174a6e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#b7c8d3")),
        ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#eaf1f5")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ])
    for guide_index, guide in enumerate(MACHINE_DATA_GUIDES):
        if guide_index:
            elements.append(PageBreak())
        elements.append(Paragraph(_pdf_text(guide["title"]), guide_heading_style))
        guide_rows = [["CSV column", "Header", "Parameter / Operational Meaning", "Unit"]]
        guide_rows.extend(guide["columns"])
        table_data = [
            [Paragraph(_pdf_text(cell), guide_cell_style) for cell in row]
            for row in guide_rows
        ]
        guide_table = Table(
            table_data,
            colWidths=[0.78 * inch, 0.62 * inch, 4.65 * inch, 0.95 * inch],
            repeatRows=1,
            hAlign="LEFT",
        )
        guide_table.setStyle(guide_table_style)
        elements.append(guide_table)

    elements.append(PageBreak())
    elements.append(Paragraph("Data Interpretation Reminder", guide_heading_style))
    for reminder in (
        "Always identify the connected machine before interpreting CSV data.",
        "Use the corresponding machine-specific table to identify each data column.",
        "Do not assume the same column number represents the same parameter across machines.",
        "CSV column headers and parameter mappings are machine-dependent.",
        "Units and measurement definitions should follow the equipment manual and sensor configuration.",
    ):
        elements.append(Paragraph(f"- {_pdf_text(reminder)}", body_style))
        elements.append(Spacer(1, 6))

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "wb", dir=pdf_path.parent, prefix=f".{pdf_path.name}.",
        suffix=".tmp", delete=False,
    ) as temporary:
        temporary_path = Path(temporary.name)
    try:
        doc = SimpleDocTemplate(
            str(temporary_path), pagesize=letter, rightMargin=0.7 * inch,
            leftMargin=0.7 * inch, topMargin=0.6 * inch, bottomMargin=0.6 * inch,
            title=f"{settings['name']} project summary",
            author="DMAcquire",
        )
        doc.build(elements)
        os.replace(temporary_path, pdf_path)
    except LayoutError as exc:
        temporary_path.unlink(missing_ok=True)
        raise RuntimeError(f"PDF layout error: {exc}") from exc
    except (OSError, ValueError):
        temporary_path.unlink(missing_ok=True)
        raise


class DMAcquireApp:
    """Build the window and coordinate the serial logger worker thread."""

    def __init__(self, root):
        self.root = root
        self.root.title("DMAcquire | Data Acquisition | DMAKERS")
        self.root.geometry("790x820")
        self.root.minsize(690, 720)

        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.start_event = threading.Event()
        self.worker = None
        self.test_worker = None
        self.running = False
        self.testing = False
        self.closing = False
        self.had_error = False
        self.port_lookup = {}

        self.name_var = tk.StringVar(value="")
        self.destination_var = tk.StringVar(
            value=str(get_default_export_directory())
        )
        self.port_var = tk.StringVar(value=DEFAULT_PORT)
        self.baud_var = tk.StringVar(value=str(DEFAULT_BAUD))
        self.interval_var = tk.StringVar(value="1")
        self.decimal_places_var = tk.StringVar(value="1")
        self.hours_var = tk.StringVar(value="0")
        self.minutes_var = tk.StringVar(value="0")
        self.seconds_var = tk.StringVar(value="30")
        self.status_var = tk.StringVar(value="Ready. Refresh ports, then test the connection.")
        self.count_var = tk.StringVar(value="Records saved: 0")

        self._build_window()
        if hasattr(self, "_logo_error"):
            self.status_var.set(self._logo_error)
            self._append_log(self._logo_error)
        self.refresh_ports()
        self.root.protocol("WM_DELETE_WINDOW", self._close_window)
        self.root.after(100, self._process_events)

    def _build_window(self):
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(5, weight=1)

        header = ttk.Frame(outer)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        title_label = ttk.Label(
            header, text="DMAcquire", font=("Segoe UI", 22, "bold")
        )
        title_label.place(relx=0.5, rely=0.5, anchor="center")
        ttk.Button(header, text="About", command=self.show_about).grid(
            row=0, column=0, sticky="e"
        )

        logo_path = APP_DIRECTORY / "LOGO ICON.png"
        if logo_path.is_file():
            try:
                logo = tk.PhotoImage(file=str(logo_path))
                shrink_by = max(1, math.ceil(max(logo.width(), logo.height()) / 96))
                self.logo_image = logo.subsample(shrink_by, shrink_by)
            except tk.TclError as exc:
                self._logo_error = f"Could not load logo '{logo_path}': {exc}"
        else:
            self._logo_error = f"Logo image was not found: {logo_path}"
        ttk.Label(
            outer,
            text="Acquiring data from experiments",
        ).grid(row=1, column=0, sticky="w", pady=(14, 14))

        settings = ttk.LabelFrame(outer, text="Experiment settings", padding=12)
        settings.grid(row=2, column=0, sticky="ew")
        settings.columnconfigure(1, weight=1)
        settings.columnconfigure(3, weight=1)

        ttk.Label(settings, text="Project / experiment name").grid(
            row=0, column=0, sticky="w", padx=(0, 8), pady=5
        )
        self.name_entry = ttk.Entry(settings, textvariable=self.name_var)
        self.name_entry.grid(
            row=0, column=1, columnspan=3, sticky="ew", pady=5
        )

        ttk.Label(settings, text="Serial port").grid(
            row=1, column=0, sticky="w", padx=(0, 8), pady=5
        )
        self.port_box = ttk.Combobox(
            settings, textvariable=self.port_var, state="normal", width=18
        )
        self.port_box.grid(row=1, column=1, sticky="ew", pady=5)
        self.refresh_button = ttk.Button(
            settings, text="Refresh ports", command=self.refresh_ports
        )
        self.refresh_button.grid(row=1, column=2, sticky="ew", padx=(8, 0), pady=5)

        ttk.Label(settings, text="Baud rate").grid(
            row=2, column=0, sticky="w", padx=(0, 8), pady=5
        )
        self.baud_box = ttk.Combobox(
            settings,
            textvariable=self.baud_var,
            values=("9600", "19200", "38400", "57600", "115200", "230400"),
            state="normal",
            width=18,
        )
        self.baud_box.grid(row=2, column=1, sticky="ew", pady=5)
        self.test_button = ttk.Button(
            settings, text="Test connection", command=self.test_connection
        )
        self.test_button.grid(row=2, column=2, sticky="ew", padx=(8, 0), pady=5)

        ttk.Label(settings, text="Save interval (seconds)").grid(
            row=3, column=0, sticky="w", padx=(0, 8), pady=5
        )
        self.interval_entry = ttk.Entry(
            settings, textvariable=self.interval_var, width=18
        )
        self.interval_entry.grid(
            row=3, column=1, sticky="ew", pady=5
        )

        ttk.Label(settings, text="Implied decimal places").grid(
            row=4, column=0, sticky="w", padx=(0, 8), pady=5
        )
        self.decimal_places_entry = ttk.Entry(
            settings, textvariable=self.decimal_places_var, width=18
        )
        self.decimal_places_entry.grid(
            row=4, column=1, sticky="ew", pady=5
        )
        ttk.Label(
            settings, text="1 means 56 is saved as 5.6"
        ).grid(row=4, column=2, columnspan=2, sticky="w", padx=(8, 0), pady=5)

        ttk.Label(settings, text="Report destination").grid(
            row=5, column=0, sticky="w", padx=(0, 8), pady=5
        )
        self.destination_entry = ttk.Entry(
            settings, textvariable=self.destination_var
        )
        self.destination_entry.grid(
            row=5, column=1, columnspan=2, sticky="ew", pady=5
        )
        self.browse_destination_button = ttk.Button(
            settings, text="Browse...", command=self.choose_destination
        )
        self.browse_destination_button.grid(
            row=5, column=3, sticky="ew", padx=(8, 0), pady=5
        )

        duration = ttk.Frame(settings)
        duration.grid(row=6, column=0, columnspan=4, sticky="w", pady=(8, 2))
        ttk.Label(duration, text="Run time:").pack(side="left", padx=(0, 8))
        self.duration_entries = []
        for label, variable, width in (
            ("Hours", self.hours_var, 5),
            ("Minutes", self.minutes_var, 5),
            ("Seconds", self.seconds_var, 5),
        ):
            entry = ttk.Entry(duration, textvariable=variable, width=width)
            entry.pack(
                side="left", padx=(0, 4)
            )
            self.duration_entries.append(entry)
            ttk.Label(duration, text=label).pack(side="left", padx=(0, 12))

        summary_frame = ttk.LabelFrame(
            outer, text="Experiment summary (optional)", padding=8
        )
        summary_frame.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        summary_frame.columnconfigure(0, weight=1)
        self.summary_text = tk.Text(summary_frame, height=3, wrap="word")
        self.summary_text.grid(row=0, column=0, sticky="ew")
        ttk.Label(
            summary_frame,
            text="Describe purpose, setup, or observations. Saved in the PDF summary, not the CSV.",
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))

        controls = ttk.Frame(outer)
        controls.grid(row=4, column=0, sticky="new", pady=(12, 8))
        self.start_button = ttk.Button(
            controls, text="Start experiment", command=self.start_experiment
        )
        self.start_button.pack(side="left")
        self.stop_button = ttk.Button(
            controls, text="Stop", command=self.stop_experiment, state="disabled"
        )
        self.stop_button.pack(side="left", padx=(8, 0))
        ttk.Button(
            controls, text="Open output folder", command=self.open_output_folder
        ).pack(side="left", padx=(8, 0))

        output = ttk.LabelFrame(outer, text="Live output", padding=10)
        output.grid(row=5, column=0, sticky="nsew")
        output.columnconfigure(0, weight=1)
        output.rowconfigure(2, weight=1)
        ttk.Label(output, textvariable=self.status_var).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(output, textvariable=self.count_var).grid(
            row=1, column=0, sticky="w", pady=(4, 6)
        )
        log_frame = ttk.Frame(output)
        log_frame.grid(row=2, column=0, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log_box = tk.Text(
            log_frame, height=14, wrap="word", state="disabled",
            font=("Consolas", 9),
        )
        self.log_box.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(
            log_frame, orient="vertical", command=self.log_box.yview
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.log_box.configure(yscrollcommand=scrollbar.set)

    def _selected_port(self):
        selected = self.port_var.get().strip()
        return self.port_lookup.get(selected, selected.split(" — ", 1)[0])

    def _read_settings(self):
        name = sanitize_experiment_name(self.name_var.get())
        port = self._selected_port()
        if not port:
            raise ValueError("Select or enter a serial port.")
        try:
            baud = int(self.baud_var.get().strip())
        except ValueError as exc:
            raise ValueError("Baud rate must be a positive whole number.") from exc
        if baud <= 0:
            raise ValueError("Baud rate must be a positive whole number.")

        try:
            interval = float(self.interval_var.get().strip())
        except ValueError as exc:
            raise ValueError("Save interval must be a number greater than zero.") from exc
        if not math.isfinite(interval) or interval <= 0:
            raise ValueError("Save interval must be a number greater than zero.")

        try:
            decimal_places = int(self.decimal_places_var.get().strip())
        except ValueError as exc:
            raise ValueError("Implied decimal places must be a whole number from 0 to 12.") from exc
        if not 0 <= decimal_places <= 12:
            raise ValueError("Implied decimal places must be between 0 and 12.")

        destination_text = self.destination_var.get().strip()
        if not destination_text:
            raise ValueError("Choose a destination folder for experiment reports.")
        destination = Path(destination_text).expanduser()
        if not destination.exists() or not destination.is_dir():
            raise ValueError("The report destination must be an existing folder.")
        destination = destination.resolve()

        try:
            hours = int(self.hours_var.get().strip())
            minutes = int(self.minutes_var.get().strip())
            seconds = int(self.seconds_var.get().strip())
        except ValueError as exc:
            raise ValueError("Duration fields must contain whole numbers.") from exc
        if hours < 0 or not 0 <= minutes <= 59 or not 0 <= seconds <= 59:
            raise ValueError(
                "Hours must be zero or more; minutes and seconds must be 0–59."
            )
        duration = hours * 3600 + minutes * 60 + seconds
        if duration <= 0:
            raise ValueError("Experiment duration must be greater than zero.")
        return {
            "name": name,
            "destination": destination,
            "port": port,
            "baud": baud,
            "interval": interval,
            "decimal_places": decimal_places,
            "duration": duration,
            "user_summary": self.summary_text.get("1.0", "end-1c").strip(),
        }

    def refresh_ports(self):
        if self.running or self.testing:
            return
        try:
            ports = list(serial.tools.list_ports.comports())
        except serial.SerialException as exc:
            messagebox.showerror("Port error", f"Could not list serial ports:\n{exc}")
            self._append_log(f"Could not list serial ports: {exc}")
            return

        self.port_lookup = {
            f"{port.device} — {port.description}": port.device for port in ports
        }
        values = list(self.port_lookup)
        self.port_box.configure(values=values)
        current_device = self._selected_port()
        matching_label = next(
            (label for label, device in self.port_lookup.items()
             if device == current_device),
            None,
        )
        if matching_label:
            self.port_var.set(matching_label)
        elif values:
            self.port_var.set(values[0])

        if values:
            self.status_var.set(f"Found {len(values)} serial port(s).")
            self._append_log("Available ports: " + ", ".join(
                self.port_lookup.values()
            ))
        else:
            self.status_var.set("No serial ports found. Connect the device and refresh.")
            self._append_log("No serial ports found.")

    def choose_destination(self):
        current_destination = Path(
            self.destination_var.get().strip() or APP_DIRECTORY
        ).expanduser()
        initial_directory = (
            current_destination
            if current_destination.is_dir()
            else APP_DIRECTORY
        )
        selected = filedialog.askdirectory(
            title="Choose report destination folder",
            initialdir=str(initial_directory),
            mustexist=True,
        )
        if selected:
            self.destination_var.set(str(Path(selected).resolve()))
            self.status_var.set(f"Reports will be saved under {selected}")

    def test_connection(self):
        if self.running or self.testing:
            return
        try:
            port = self._selected_port()
            baud = int(self.baud_var.get().strip())
            if not port or baud <= 0:
                raise ValueError("Enter a valid serial port and positive baud rate.")
        except ValueError as exc:
            messagebox.showerror("Check serial settings", str(exc))
            return

        self.testing = True
        self._set_idle_controls(False)
        self.status_var.set(f"Testing {port} at {baud} baud...")
        self.test_worker = threading.Thread(
            target=self._test_connection_worker,
            args=(port, baud),
            daemon=True,
        )
        self.test_worker.start()

    def _test_connection_worker(self, port, baud):
        try:
            with serial.Serial(
                port, baud, timeout=SERIAL_TIMEOUT
            ):
                self.events.put(("test_ok", f"Connection confirmed: {port} @ {baud}."))
        except (serial.SerialException, OSError, ValueError) as exc:
            self.events.put(("test_error", f"Could not connect to {port}: {exc}"))

    def start_experiment(self):
        if self.running or self.testing:
            return
        try:
            settings = self._read_settings()
        except ValueError as exc:
            messagebox.showerror("Check experiment settings", str(exc))
            return

        if settings["name"] != self.name_var.get().strip():
            if not messagebox.askyesno(
                "Project name adjusted",
                f"The folder name will be saved as:\n{settings['name']}\n\nContinue?",
            ):
                return

        self.running = True
        self.stop_event.clear()
        self.start_event.clear()
        self.had_error = False
        self._active_decimal_places = settings["decimal_places"]
        self.count_var.set("Records saved: 0")
        self._set_idle_controls(False)
        self.stop_button.configure(state="normal")
        self.status_var.set("Connecting to the data device...")
        self._append_log(
            f"Preparing '{settings['name']}' — {settings['duration']} seconds, "
            f"one saved reading every {settings['interval']:g} seconds; "
            f"received values will be divided by 10^{settings['decimal_places']} "
            f"(for example, 56 becomes "
            f"{Decimal(56).scaleb(-settings['decimal_places']):f}). "
            f"Reports destination: {settings['destination']}"
        )
        self.worker = threading.Thread(
            target=self._capture_worker, args=(settings,), daemon=True
        )
        self.worker.start()

    def stop_experiment(self):
        if self.running:
            self.stop_event.set()
            self.stop_button.configure(state="disabled")
            self.status_var.set("Stopping after the current serial read...")
            self._append_log("Stop requested.")

    def _capture_worker(self, settings):
        records = 0
        malformed = 0
        mismatched = {}
        expected_count = None
        data_header = None
        started_at = None
        started_monotonic = None
        csv_path = (
            settings["destination"]
            / settings["name"]
            / f'{settings["name"]}_{settings["baud"]}baud.csv'
        )
        pdf_path = csv_path.with_name(f"{csv_path.stem}_summary.pdf")
        metadata_path = csv_path.with_name(f".{csv_path.stem}_metadata.json")
        metadata = None
        try:
            csv_path.parent.mkdir(parents=True, exist_ok=True)
            report = inspect_csv(csv_path)
            data_header = report["header"]
            metadata = load_project_metadata(metadata_path, report["summary"])
            recorded_scale = metadata.get("decimal_places")
            if recorded_scale is None:
                recorded_scale = report["decimal_places"]
            if report["data_rows"] and recorded_scale is None:
                raise ValueError(
                    "This CSV contains data but has no reliable decimal-place "
                    "setting. Use a new experiment name to avoid mixing scales."
                )
            if recorded_scale is not None:
                recorded_scale = int(recorded_scale)
                if recorded_scale != settings["decimal_places"]:
                    raise ValueError(
                        f"This report uses {recorded_scale} implied decimal place(s). "
                        "Use a new experiment name or baud rate to keep the "
                        "measurement scales separate."
                    )
            if data_header is not None:
                expected_count = len(data_header) - 1
            if report["legacy"]:
                write_data_csv(csv_path, data_header, report["data_rows"])

            with csv_path.open("a+", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                header_written = data_header is not None
                file.seek(0, os.SEEK_END)
                end_position = file.tell()
                if end_position:
                    file.seek(end_position - 1)
                    if file.read(1) not in ("\n", "\r"):
                        file.seek(0, os.SEEK_END)
                        file.write("\n")
                file.seek(0, os.SEEK_END)
                self.events.put(("status", f"Connecting to {settings['port']}..."))

                with serial.Serial(
                    settings["port"],
                    settings["baud"],
                    bytesize=serial.EIGHTBITS,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    timeout=SERIAL_TIMEOUT,
                ) as device:
                    device.reset_input_buffer()
                    self.events.put((
                        "confirm_start",
                        f"Connection confirmed: {settings['port']} "
                        f"@ {settings['baud']} baud.",
                    ))
                    self.start_event.wait()
                    if self.stop_event.is_set():
                        return
                    device.reset_input_buffer()
                    started_at = datetime.now().isoformat(timespec="seconds")
                    started_monotonic = time.monotonic()
                    self.events.put((
                        "connected",
                        "Data collection started. The CSV updates as readings arrive.",
                    ))
                    deadline = started_monotonic + settings["duration"]
                    next_sample = started_monotonic

                    while not self.stop_event.is_set():
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            break
                        raw = device.readline()
                        if not raw:
                            continue
                        now = time.monotonic()
                        if now >= deadline or self.stop_event.is_set():
                            break

                        values = parse_line(raw)
                        if values is None:
                            malformed += 1
                            continue
                        if expected_count is None:
                            expected_count = len(values)
                            data_header = ["timestamp"] + [
                                f"Data {index}"
                                for index in range(1, expected_count + 1)
                            ]
                        elif len(values) != expected_count:
                            mismatched[len(values)] = mismatched.get(len(values), 0) + 1
                            continue

                        if not header_written:
                            writer.writerow(data_header)
                            file.flush()
                            header_written = True
                            self.events.put((
                                "log",
                                f"Detected {expected_count} value column(s) "
                                "from the device data.",
                            ))

                        if now < next_sample:
                            continue
                        saved_values = [
                            Decimal(str(value)).scaleb(-settings["decimal_places"])
                            for value in values
                        ]
                        timestamp = datetime.now().isoformat(timespec="milliseconds")
                        writer.writerow([timestamp] + saved_values)
                        file.flush()
                        records += 1
                        self.events.put(("reading", timestamp, saved_values, records))
                        next_sample = now + settings["interval"]

        except (serial.SerialException, OSError, ValueError, csv.Error) as exc:
            self.events.put(("error", f"Experiment could not continue: {exc}"))
        finally:
            if (
                started_at is not None
                and started_monotonic is not None
                and metadata is not None
            ):
                elapsed = max(0, round(time.monotonic() - started_monotonic))
                try:
                    ended_at = datetime.now().isoformat(timespec="seconds")
                    if settings["user_summary"]:
                        notes = metadata.get("description", "")
                        if settings["user_summary"] not in notes.split("\n---\n"):
                            metadata["description"] = (
                                f"{notes}\n---\n{settings['user_summary']}"
                                if notes else settings["user_summary"]
                            )
                    metadata["project"] = settings["name"]
                    metadata["decimal_places"] = settings["decimal_places"]
                    metadata["intervals"] = list(dict.fromkeys(
                        metadata.get("intervals", []) + [settings["interval"]]
                    ))
                    metadata["ports"] = list(dict.fromkeys(
                        metadata.get("ports", []) + [settings["port"]]
                    ))
                    metadata.setdefault("first_started", started_at)
                    metadata["last_run_started"] = started_at
                    metadata["last_run_ended"] = ended_at
                    metadata["configured_duration_seconds"] = settings["duration"]
                    metadata["total_runtime_seconds"] = (
                        int(metadata.get("total_runtime_seconds", 0)) + elapsed
                    )
                    metadata.setdefault("runs", []).append({
                        "started": started_at,
                        "ended": ended_at,
                        "duration_seconds": elapsed,
                        "configured_duration_seconds": settings["duration"],
                        "records_saved": records,
                        "baud": settings["baud"],
                    })
                    data_report = inspect_csv(csv_path)
                    metadata["total_records"] = len(data_report["data_rows"])
                    metadata["value_columns"] = (
                        len(data_report["header"]) - 1
                        if data_report["header"] else expected_count or 0
                    )
                    save_project_metadata(metadata_path, metadata)
                    generate_summary_pdf(
                        pdf_path,
                        csv_path,
                        settings,
                        metadata,
                        started_at,
                        ended_at,
                        elapsed,
                        records,
                        data_report,
                    )
                except (OSError, ValueError, RuntimeError, csv.Error) as exc:
                    self.events.put((
                        "error",
                        f"Data was saved, but the PDF project summary could not "
                        f"be created: {exc}",
                    ))
                else:
                    self.events.put(("log", f"Data CSV saved to: {csv_path}"))
                    self.events.put(("log", f"Project summary PDF saved to: {pdf_path}"))
            if records == 0:
                self.events.put((
                    "log",
                    "No readings were saved. Check that the device sends "
                    "tab-separated numeric lines.",
                ))
            if malformed:
                self.events.put(("log", f"Ignored {malformed} malformed line(s)."))
            for count, occurrences in sorted(mismatched.items()):
                self.events.put((
                    "log",
                    f"Ignored {occurrences} line(s) with {count} values; "
                    f"expected {expected_count}.",
                ))
            self.events.put(("finished", records))

    def _set_idle_controls(self, enabled):
        state = "normal" if enabled else "disabled"
        for widget in (
            self.name_entry,
            self.port_box,
            self.baud_box,
            self.interval_entry,
            self.decimal_places_entry,
            self.destination_entry,
            self.refresh_button,
            self.test_button,
            self.browse_destination_button,
            self.summary_text,
            *self.duration_entries,
        ):
            widget.configure(state=state)
        self.start_button.configure(state=state)

    def _append_log(self, text):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{timestamp}] {text}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _process_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                kind = event[0]
                if kind == "status":
                    self.status_var.set(event[1])
                    self._append_log(event[1])
                elif kind == "connected":
                    self.status_var.set(event[1])
                    self._append_log(event[1])
                elif kind == "confirm_start":
                    self.status_var.set(event[1])
                    self._append_log(event[1])
                    if messagebox.askyesno(
                        "Connection confirmed",
                        f"{event[1]}\n"
                        f"Every received value will be divided by "
                        f"10^{self._active_decimal_places}.\n\n"
                        "Start collecting data now?",
                    ):
                        self.start_event.set()
                    else:
                        self.stop_event.set()
                        self.start_event.set()
                elif kind == "test_ok":
                    self.testing = False
                    self._set_idle_controls(True)
                    self.status_var.set(event[1])
                    self._append_log(event[1])
                elif kind == "test_error":
                    self.testing = False
                    self._set_idle_controls(True)
                    self.status_var.set("Connection test failed.")
                    self._append_log(event[1])
                    messagebox.showerror("Connection failed", event[1])
                elif kind == "reading":
                    _, timestamp, values, count = event
                    self.count_var.set(f"Records saved: {count}")
                    formatted_values = [format(value, "f") for value in values]
                    self._append_log(f"{timestamp}  {formatted_values}")
                elif kind == "log":
                    self._append_log(event[1])
                elif kind == "error":
                    self.had_error = True
                    self.status_var.set("An error occurred. See details.")
                    self._append_log(event[1])
                    messagebox.showerror("Experiment error", event[1])
                elif kind == "finished":
                    self.running = False
                    self.stop_button.configure(state="disabled")
                    self._set_idle_controls(True)
                    if self.stop_event.is_set():
                        self.status_var.set("Experiment stopped.")
                    elif self.had_error:
                        self.status_var.set("Experiment failed. See the output for details.")
                    else:
                        self.status_var.set("Experiment finished.")
        except queue.Empty:
            pass

        if not self.closing:
            self.root.after(100, self._process_events)

    def open_output_folder(self):
        try:
            name = sanitize_experiment_name(self.name_var.get())
        except ValueError as exc:
            messagebox.showerror("Project name required", str(exc))
            return
        destination_text = self.destination_var.get().strip()
        if not destination_text:
            messagebox.showerror(
                "Destination required", "Choose a report destination folder first."
            )
            return
        destination = Path(destination_text).expanduser()
        if not destination.is_dir():
            messagebox.showerror(
                "Destination not found",
                "The selected report destination is not an existing folder.",
            )
            return
        folder = destination / name
        if not folder.exists():
            messagebox.showinfo(
                "No output yet",
                f"The experiment folder will be created here when logging starts:\n{folder}",
            )
            return
        if hasattr(os, "startfile"):
            os.startfile(folder)
        else:
            webbrowser.open(folder.as_uri())

    def show_about(self):
        about = tk.Toplevel(self.root)
        about.title("About DMAcquire | DMAKERS")
        about.transient(self.root)
        about.resizable(False, False)

        content = ttk.Frame(about, padding=20)
        content.pack(fill="both", expand=True)
        if hasattr(self, "logo_image"):
            ttk.Label(content, image=self.logo_image).pack(pady=(0, 12))

        ttk.Label(
            content,
            text="DMAcquire | DMAKERS",
            font=("Segoe UI", 16, "bold"),
        ).pack(pady=(0, 12))
        ttk.Label(
            content,
            text=(
                "Built with 💻 and ☕ by FIKRAFORGE.\n\n"
                "DMAKERS DATA ACQUIRE (DMAcquire) was created to unlock "
                "the true value of our workshop machine experiments, "
                "making data acquisition easy and accessible for everyone."
            ),
            justify="center",
            wraplength=420,
        ).pack(pady=(0, 10))
        ttk.Label(
            content,
            text="If you love using this app, share it or explore our other projects:",
            justify="center",
            wraplength=420,
        ).pack()
        self._add_about_link(
            content, "www.fikraforge.com", "https://www.fikraforge.com"
        )
        ttk.Label(
            content, text="For technical enquiries:"
        ).pack(pady=(10, 0))
        self._add_about_link(
            content,
            "info@swahilidmakers.co.tz",
            "mailto:info@swahilidmakers.co.tz",
        )
        ttk.Button(content, text="Close", command=about.destroy).pack(pady=(16, 0))

        about.update_idletasks()
        about.geometry(
            f"+{self.root.winfo_rootx() + 60}+{self.root.winfo_rooty() + 60}"
        )
        about.grab_set()

    @staticmethod
    def _add_about_link(parent, text, target):
        link = tk.Label(
            parent,
            text=text,
            fg="#1261a0",
            cursor="hand2",
            font=("Segoe UI", 10, "underline"),
        )
        link.pack()

        def open_link(event):
            event.widget.focus_set()
            webbrowser.open(target)
            return "break"

        link.bind("<Button-1>", open_link)
        link.bind("<Return>", open_link)
        link.configure(takefocus=True)

    def _close_window(self):
        if self.running:
            self.closing = True
            self.stop_event.set()
            self.start_event.set()
            self.root.after(100, self._wait_for_worker)
        else:
            self.root.destroy()

    def _wait_for_worker(self):
        if self.worker and self.worker.is_alive():
            self.root.after(100, self._wait_for_worker)
        else:
            self.root.destroy()


def list_ports():
    """Keep the original command-line port listing available."""
    for port in serial.tools.list_ports.comports():
        print(f"{port.device}: {port.description}")


def main():
    if "--ports" in sys.argv:
        list_ports()
        return
    root = tk.Tk()
    DMAcquireApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
