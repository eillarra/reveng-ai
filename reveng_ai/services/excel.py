"""Reusable Excel report generation.

Provides a base class for building Excel exports using openpyxl.
Subclass :class:`ExcelReport` and implement :meth:`get_sheets` to
define report content.  Call :meth:`to_response` to produce a
downloadable ``HttpResponse``.
"""

from io import BytesIO
from typing import Any, NamedTuple

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet


class ExcelSheet(NamedTuple):
    """A single worksheet definition.

    :param name: Sheet tab name (max 31 chars per Excel spec).
    :param headers: Column header labels.
    :param rows: List of row data (each row is a list of cell values).
    """

    name: str
    headers: list[str]
    rows: list[list[Any]]


HEADER_FONT = Font(bold=True, color="FFFFFF")
HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
HEADER_ALIGNMENT = Alignment(horizontal="left", vertical="center")

INVALID_SHEET_TITLE_CHARS = str.maketrans({c: None for c in r"[]:*?/\\"})


def _sanitize_sheet_name(name: str) -> str:
    """Remove characters that Excel forbids in sheet tab names.

    :param name: Raw sheet name.
    :returns: Sanitized name, truncated to 31 characters.
    """
    return name.translate(INVALID_SHEET_TITLE_CHARS)[:31]


def _apply_header_style(ws: Worksheet, col_count: int) -> None:
    """Apply consistent styling to the header row.

    :param ws: The openpyxl worksheet.
    :param col_count: Number of columns with headers.
    """
    for col_idx in range(1, col_count + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = HEADER_ALIGNMENT


def _auto_fit_columns(ws: Worksheet) -> None:
    """Auto-fit column widths based on cell content.

    :param ws: The openpyxl worksheet.
    """
    for col_idx, column_cells in enumerate(ws.columns, start=1):
        max_length = 0
        for cell in column_cells:
            value = str(cell.value) if cell.value is not None else ""
            max_length = max(max_length, len(value))
        adjusted_width = min(max_length + 3, 60)
        ws.column_dimensions[get_column_letter(col_idx)].width = adjusted_width


def build_workbook(sheets: list[ExcelSheet]) -> Workbook:
    """Build an openpyxl Workbook from a list of sheet definitions.

    :param sheets: List of :class:`ExcelSheet` instances.
    :returns: A populated Workbook ready for saving.
    """
    wb = Workbook()

    for idx, sheet in enumerate(sheets):
        ws = wb.active if idx == 0 else wb.create_sheet()
        ws.title = _sanitize_sheet_name(sheet.name)

        ws.append(sheet.headers)
        for row in sheet.rows:
            ws.append(row)

        _apply_header_style(ws, len(sheet.headers))
        _auto_fit_columns(ws)
        ws.auto_filter.ref = ws.dimensions

    return wb


class ExcelReport:
    """Abstract base for Excel report generation.

    Subclasses must implement :meth:`get_filename` and :meth:`get_sheets`.
    """

    def get_filename(self) -> str:
        """Return the download filename (without extension).

        :returns: Filename stem.
        :raises NotImplementedError: Must be overridden.
        """
        raise NotImplementedError

    def get_sheets(self) -> list[ExcelSheet]:
        """Return the list of sheets to include in the workbook.

        :returns: List of :class:`ExcelSheet` instances.
        :raises NotImplementedError: Must be overridden.
        """
        raise NotImplementedError

    def to_response(self) -> HttpResponse:
        """Generate the Excel file and return it as a downloadable response.

        :returns: HttpResponse with ``application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`` content type.
        """
        wb = build_workbook(self.get_sheets())
        buffer = BytesIO()
        wb.save(buffer)
        buffer.seek(0)

        filename = f"{self.get_filename()}.xlsx"
        response = HttpResponse(
            buffer.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
