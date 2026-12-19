from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from openpyxl import Workbook
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet


@dataclass
class AttendanceStats:
    attended: float
    conducted: int
    present_count: int
    late_count: int
    absent_count: int
    excused_count: int
    pending_review_count: int
    rejected_count: int
    percentage: float
    minimum_required: float
    is_shortage: bool
    classes_needed_for_target: int
    classes_can_miss: int


def calculate_attendance_stats(
    statuses: list[str],
    minimum_percentage: float = 75.0,
    late_counts_as_present: bool = True,
    late_weight: float = 1.0,
    excused_excluded_from_denominator: bool = True,
) -> AttendanceStats:
    present_count = sum(1 for s in statuses if s == "present")
    late_count = sum(1 for s in statuses if s == "late")
    absent_count = sum(1 for s in statuses if s == "absent")
    excused_count = sum(1 for s in statuses if s == "excused")
    pending_review_count = sum(1 for s in statuses if s == "pending_review")
    rejected_count = sum(1 for s in statuses if s == "rejected")

    attended = float(present_count) + (late_count * late_weight if late_counts_as_present else 0.0)
    conducted = present_count + late_count + absent_count + rejected_count
    if not excused_excluded_from_denominator:
        conducted += excused_count
        attended += excused_count

    percentage = round((attended / conducted) * 100.0, 2) if conducted > 0 else 100.0
    target = minimum_percentage / 100.0
    is_shortage = conducted > 0 and percentage < minimum_percentage

    needed = 0
    can_miss = 0
    if conducted > 0 and 0 < target < 1:
        if attended / conducted < target:
            # (attended + x) / (conducted + x) >= target => x >= (target*conducted - attended) / (1 - target)
            needed = max(0, math.ceil((target * conducted - attended) / (1.0 - target)))
        else:
            # attended / (conducted + y) >= target => y <= attended/target - conducted
            can_miss = max(0, math.floor((attended / target) - conducted))

    return AttendanceStats(
        attended=round(attended, 2),
        conducted=conducted,
        present_count=present_count,
        late_count=late_count,
        absent_count=absent_count,
        excused_count=excused_count,
        pending_review_count=pending_review_count,
        rejected_count=rejected_count,
        percentage=percentage,
        minimum_required=minimum_percentage,
        is_shortage=is_shortage,
        classes_needed_for_target=needed,
        classes_can_miss=can_miss,
    )


def export_rows_to_csv(headers: list[str], rows: list[list]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def export_rows_to_xlsx(title: str, headers: list[str], rows: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    ws.append(headers)
    for row in rows:
        ws.append([str(v) if v is not None else "" for v in row])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_rows_to_pdf(title: str, headers: list[str], rows: list[list]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(letter), title=title)
    styles = getSampleStyleSheet()
    elements = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
    data = [headers] + [[str(v) if v is not None else "" for v in row] for row in rows]
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    elements.append(table)
    doc.build(elements)
    return buf.getvalue()
