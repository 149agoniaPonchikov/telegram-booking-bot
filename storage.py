from datetime import datetime
from pathlib import Path
from random import randint
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FILE_PATH = Path("bookings.xlsx")

STATUS_PENDING = "🟡 Pending"
STATUS_CONFIRMED = "🟢 Confirmed"
STATUS_RESCHEDULED = "🟢 Rescheduled"
STATUS_DECLINED = "🔴 Declined"
STATUS_CANCELLED = "🔴 Cancelled"

ACTIVE_SLOT_STATUSES = {
    STATUS_PENDING,
    STATUS_CONFIRMED,
    STATUS_RESCHEDULED,
}

TITLE_ROW = 1
HEADER_ROW = 3
DATA_START_ROW = 4

HEADERS = [
    "Booking ID",
    "Created At",
    "Updated At",
    "Status",
    "User ID",
    "Username",
    "Client Name",
    "Phone",
    "Service",
    "Date & Time",
]

TITLE_FILL = PatternFill("solid", fgColor="1E293B")
HEADER_FILL = PatternFill("solid", fgColor="0F766E")
ZEBRA_FILL = PatternFill("solid", fgColor="F8FAFC")
WHITE_FILL = PatternFill("solid", fgColor="FFFFFF")

STATUS_FILLS = {
    STATUS_PENDING: PatternFill("solid", fgColor="FEF9C3"),
    STATUS_CONFIRMED: PatternFill("solid", fgColor="DCFCE7"),
    STATUS_RESCHEDULED: PatternFill("solid", fgColor="DCFCE7"),
    STATUS_DECLINED: PatternFill("solid", fgColor="FEE2E2"),
    STATUS_CANCELLED: PatternFill("solid", fgColor="FEE2E2"),
}

TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
BODY_FONT = Font(name="Calibri", size=11, bold=False, color="0F172A")
BOLD_FONT = Font(name="Calibri", size=11, bold=True, color="0F172A")

THIN_SIDE = Side(border_style="thin", color="CBD5E1")
CELL_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)


def _ensure_title_merge(ws, last_col: int) -> None:
    end_col_letter = get_column_letter(last_col)
    target_range = f"A{TITLE_ROW}:{end_col_letter}{TITLE_ROW}"
    merged_strings = {str(rng) for rng in ws.merged_cells.ranges}
    if target_range not in merged_strings:
        for rng in list(ws.merged_cells.ranges):
            if rng.min_row == TITLE_ROW:
                ws.unmerge_cells(str(rng))
        ws.merge_cells(target_range)


def _style_sheet(ws) -> None:
    last_col = len(HEADERS)
    ws.views.sheetView[0].showGridLines = True

    _ensure_title_merge(ws, last_col)
    title_cell = ws.cell(row=TITLE_ROW, column=1, value="TELEGRAM BOOKINGS & RESERVATIONS")
    title_cell.font = TITLE_FONT
    title_cell.fill = TITLE_FILL
    title_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[TITLE_ROW].height = 30

    ws.row_dimensions[2].height = 10
    ws.row_dimensions[HEADER_ROW].height = 24

    for col_idx, text in enumerate(HEADERS, start=1):
        cell = ws.cell(row=HEADER_ROW, column=col_idx, value=text)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.border = CELL_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    ws.freeze_panes = f"A{DATA_START_ROW}"

    for row_idx in range(DATA_START_ROW, ws.max_row + 1):
        ws.row_dimensions[row_idx].height = 22
        row_fill = ZEBRA_FILL if row_idx % 2 == 1 else WHITE_FILL
        status_val = ws.cell(row=row_idx, column=4).value

        for col_idx in range(1, last_col + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.border = CELL_BORDER
            cell.font = BOLD_FONT if col_idx == 1 else BODY_FONT

            if col_idx == 4 and status_val in STATUS_FILLS:
                cell.fill = STATUS_FILLS[status_val]
                cell.font = BOLD_FONT
            else:
                cell.fill = row_fill

            if col_idx in (1, 2, 3, 4, 5):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)

            if col_idx in (5, 8) and cell.value is not None:
                cell.value = str(cell.value)
                cell.number_format = "@"

    for col_idx in range(1, last_col + 1):
        col_letter = get_column_letter(col_idx)
        max_len = len(str(HEADERS[col_idx - 1]))
        for row_idx in range(DATA_START_ROW, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[col_letter].width = max_len + 6


def _ensure_workbook():
    if FILE_PATH.exists():
        wb = load_workbook(FILE_PATH)
        ws = wb.active
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = "Bookings"
        _style_sheet(ws)
    return wb, ws


def _generate_booking_id(ws) -> str:
    existing = {
        ws.cell(row=r, column=1).value
        for r in range(DATA_START_ROW, ws.max_row + 1)
        if ws.cell(row=r, column=1).value
    }
    while True:
        code = f"BK-{randint(1000, 9999)}"
        if code not in existing:
            return code


def _row_to_dict(ws, row_idx: int) -> dict:
    raw_uid = ws.cell(row=row_idx, column=5).value
    uid_int = int(str(raw_uid).strip()) if str(raw_uid or "").strip().isdigit() else 0
    return {
        "booking_id": ws.cell(row=row_idx, column=1).value,
        "created_at": ws.cell(row=row_idx, column=2).value,
        "updated_at": ws.cell(row=row_idx, column=3).value,
        "status": ws.cell(row=row_idx, column=4).value,
        "user_id": uid_int,
        "username": ws.cell(row=row_idx, column=6).value,
        "client_name": ws.cell(row=row_idx, column=7).value,
        "phone": ws.cell(row=row_idx, column=8).value,
        "service": ws.cell(row=row_idx, column=9).value,
        "slot": ws.cell(row=row_idx, column=10).value,
    }


def get_booked_slots(exclude_booking_id: str | None = None) -> set[str]:
    if not FILE_PATH.exists():
        return set()

    wb = load_workbook(FILE_PATH)
    ws = wb.active
    booked = set()

    for row_idx in range(DATA_START_ROW, ws.max_row + 1):
        b_id = ws.cell(row=row_idx, column=1).value
        status = ws.cell(row=row_idx, column=4).value
        slot = ws.cell(row=row_idx, column=10).value
        if not b_id or not slot:
            continue
        if exclude_booking_id and b_id == exclude_booking_id:
            continue
        if status in ACTIVE_SLOT_STATUSES:
            booked.add(str(slot))

    return booked


def is_slot_available(slot: str, exclude_booking_id: str | None = None) -> bool:
    return slot not in get_booked_slots(exclude_booking_id=exclude_booking_id)


def create_booking(
    user_id: int,
    username: str | None,
    client_name: str,
    phone: str,
    service: str,
    slot: str,
) -> dict | None:
    if not is_slot_available(slot):
        return None

    wb, ws = _ensure_workbook()
    booking_id = _generate_booking_id(ws)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    tg_handle = f"@{username}" if username else "-"

    next_row = max(DATA_START_ROW, ws.max_row + 1)
    row_values = [
        booking_id,
        now_str,
        now_str,
        STATUS_PENDING,
        str(user_id),
        tg_handle,
        client_name,
        str(phone),
        service,
        slot,
    ]
    for col_idx, val in enumerate(row_values, start=1):
        ws.cell(row=next_row, column=col_idx, value=val)

    _style_sheet(ws)
    wb.save(FILE_PATH)
    return _row_to_dict(ws, next_row)


def get_booking_by_id(booking_id: str) -> dict | None:
    if not FILE_PATH.exists():
        return None
    wb = load_workbook(FILE_PATH)
    ws = wb.active
    for row_idx in range(DATA_START_ROW, ws.max_row + 1):
        if ws.cell(row=row_idx, column=1).value == booking_id:
            return _row_to_dict(ws, row_idx)
    return None


def get_user_bookings(user_id: int) -> list[dict]:
    if not FILE_PATH.exists():
        return []

    wb = load_workbook(FILE_PATH)
    ws = wb.active
    result = []
    target_id = str(user_id)

    for row_idx in range(DATA_START_ROW, ws.max_row + 1):
        row_user_id = str(ws.cell(row=row_idx, column=5).value or "")
        if row_user_id == target_id:
            result.append(_row_to_dict(ws, row_idx))

    return result


def get_all_bookings(status_filter: str | None = None) -> list[dict]:
    if not FILE_PATH.exists():
        return []

    wb = load_workbook(FILE_PATH)
    ws = wb.active
    result = []

    for row_idx in range(DATA_START_ROW, ws.max_row + 1):
        if not ws.cell(row=row_idx, column=1).value:
            continue
        item = _row_to_dict(ws, row_idx)
        if status_filter and status_filter != "ALL" and item["status"] != status_filter:
            continue
        result.append(item)

    return result


def update_booking_slot(booking_id: str, user_id: int, new_slot: str) -> dict | None:
    if not FILE_PATH.exists():
        return None

    if not is_slot_available(new_slot, exclude_booking_id=booking_id):
        return None

    wb = load_workbook(FILE_PATH)
    ws = wb.active
    target_id = str(user_id)

    for row_idx in range(DATA_START_ROW, ws.max_row + 1):
        b_id = ws.cell(row=row_idx, column=1).value
        u_id = str(ws.cell(row=row_idx, column=5).value or "")
        if b_id == booking_id and u_id == target_id:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            ws.cell(row=row_idx, column=3, value=now_str)
            ws.cell(row=row_idx, column=4, value=STATUS_RESCHEDULED)
            ws.cell(row=row_idx, column=10, value=new_slot)
            _style_sheet(ws)
            wb.save(FILE_PATH)
            return _row_to_dict(ws, row_idx)

    return None


def set_booking_status(booking_id: str, new_status: str) -> dict | None:
    if not FILE_PATH.exists():
        return None

    wb = load_workbook(FILE_PATH)
    ws = wb.active

    for row_idx in range(DATA_START_ROW, ws.max_row + 1):
        if ws.cell(row=row_idx, column=1).value == booking_id:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            ws.cell(row=row_idx, column=3, value=now_str)
            ws.cell(row=row_idx, column=4, value=new_status)
            _style_sheet(ws)
            wb.save(FILE_PATH)
            return _row_to_dict(ws, row_idx)

    return None


def cancel_booking(booking_id: str, user_id: int) -> dict | None:
    if not FILE_PATH.exists():
        return None

    wb = load_workbook(FILE_PATH)
    ws = wb.active
    target_id = str(user_id)

    for row_idx in range(DATA_START_ROW, ws.max_row + 1):
        b_id = ws.cell(row=row_idx, column=1).value
        u_id = str(ws.cell(row=row_idx, column=5).value or "")
        if b_id == booking_id and u_id == target_id:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            ws.cell(row=row_idx, column=3, value=now_str)
            ws.cell(row=row_idx, column=4, value=STATUS_CANCELLED)
            _style_sheet(ws)
            wb.save(FILE_PATH)
            return _row_to_dict(ws, row_idx)

    return None
