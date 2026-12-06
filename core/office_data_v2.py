from __future__ import annotations
"""
[الطبقة 6: محرك التقارير المكتبية]
توليد تقارير Word و Excel احترافية ثنائية اللغة مع رسوم بيانية.
"""
import csv
from datetime import datetime
import io
import os
from pathlib import Path
import re
import statistics
from typing import Any

EXECUTIVE_EDITORIAL_CONTRACT = (
    "You are an Executive Management Consultant and Technical Writer. "
    "Write clear, authoritative reports and letters with strict structural discipline: "
    "1. NARRATIVE PROSE (Paragraphs): Use ONLY for executive summaries, context, and closing remarks. "
    "2. BULLET POINTS (- ): Use ONLY for unordered features, observations, or parallel key points. "
    "3. NUMBERED LISTS (1. ): Use ONLY for sequential steps, ranked priorities, or action plans."
)

class OfficeAndDataEngine:
    def __init__(self, exports_dir: Path) -> None:
        self.exports_dir = exports_dir
        self.exports_dir.mkdir(parents=True, exist_ok=True)

    def _atomic_swap(self, tmp_file: Path, final_file: Path) -> Path:
        os.replace(tmp_file, final_file)
        return final_file

    def _is_arabic(self, text: str) -> bool:
        return bool(re.search(r"[\u0600-\u06FF]", text))

    def _fix_ar_label(self, text: str) -> str:
        if not self._is_arabic(text):
            return text
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))

    def generate_chart_buffer(self, title: str, labels: list[str], values: list[float]) -> io.BytesIO:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(6.2, 3.2), dpi=300)
        colors = ["#0F766E", "#1D4ED8", "#047857", "#B45309", "#4338CA"]
        bars = ax.bar([self._fix_ar_label(l) for l in labels], values, color=[colors[i % len(colors)] for i in range(len(labels))], width=0.52)

        ax.set_title(self._fix_ar_label(title), fontsize=11, fontweight="bold", pad=12, color="#1E293B")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#CBD5E1")
        ax.spines["bottom"].set_color("#CBD5E1")
        ax.grid(axis="y", linestyle="--", alpha=0.4, color="#94A3B8")
        ax.tick_params(axis="both", labelsize=9, colors="#334155")

        for bar in bars:
            h = bar.get_height()
            ax.annotate(f"{h:g}", xy=(bar.get_x() + bar.get_width() / 2, h),
                        xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8.5, fontweight="bold")

        plt.tight_layout()
        buf = io.BytesIO()
        plt.savefig(buf, format="png", dpi=300)
        plt.close(fig)
        buf.seek(0)
        return buf


    def create_executive_docx(
        self,
        filename: str,
        title: str,
        blocks: list[dict[str, Any]],
        header_org: str = "Adaptive Hybrid AI • Executive Office",
        recipient: str | None = None,
        sender: str = "إدارة الهندسة والتحليل",
        chart_data: dict[str, Any] | None = None,
        lang: str = "auto",
    ) -> Path:
        import docx
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement, parse_xml
        from docx.oxml.ns import nsdecls
        from docx.shared import Cm, Pt, RGBColor

        is_rtl = self._is_arabic(title) if lang == "auto" else (lang.lower() == "ar")
        target = self.exports_dir / (filename if filename.endswith(".docx") else f"{filename}.docx")
        tmp = target.with_suffix(".docx.tmp")
        doc = docx.Document()

        for section in doc.sections:
            section.top_margin = Cm(2.0)
            section.bottom_margin = Cm(2.0)
            section.left_margin = Cm(2.2)
            section.right_margin = Cm(2.2)
            section.header_distance = Cm(1.0)
            section.footer_distance = Cm(1.0)

            hdr = section.header.paragraphs[0]
            hdr.text = f"{header_org}  |  {datetime.now().strftime('%Y-%m-%d')}"
            hdr.alignment = WD_ALIGN_PARAGRAPH.LEFT if is_rtl else WD_ALIGN_PARAGRAPH.RIGHT
            hdr.runs[0].font.size = Pt(8.5)
            hdr.runs[0].font.color.rgb = RGBColor(100, 116, 139)

            ftr = section.footer.paragraphs[0]
            ftr.text = "وثيقة مُولّدة ومُدققة آلياً • سري ومهني" if is_rtl else "Generated & Verified Document • Confidential"
            ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
            ftr.runs[0].font.size = Pt(8.5)
            ftr.runs[0].font.color.rgb = RGBColor(148, 163, 184)

        def style_p(p, sb: float = 0, sa: float = 6, ls: float = 1.25, align=None) -> None:
            p.paragraph_format.space_before = Pt(sb)
            p.paragraph_format.space_after = Pt(sa)
            p.paragraph_format.line_spacing = ls
            p.alignment = align if align is not None else (WD_ALIGN_PARAGRAPH.RIGHT if is_rtl else WD_ALIGN_PARAGRAPH.LEFT)
            if is_rtl:
                p._p.get_or_add_pPr().append(OxmlElement("w:bidi"))

        title_p = doc.add_paragraph()
        style_p(title_p, sb=0, sa=10, ls=1.15)
        tr = title_p.add_run(title)
        tr.bold = True
        tr.font.size = Pt(16)
        tr.font.color.rgb = RGBColor(15, 118, 110)

        if recipient:
            rec_p = doc.add_paragraph()
            style_p(rec_p, sb=2, sa=4)
            rr = rec_p.add_run(f"سعادة / {recipient} المحترم،" if is_rtl else f"Dear {recipient},")
            rr.bold = True
            rr.font.size = Pt(11.5)
            if is_rtl:
                gr_p = doc.add_paragraph("السلام عليكم ورحمة الله وبركاته،،")
                style_p(gr_p, sb=0, sa=8)

        for blk in blocks:
            btype = blk.get("type", "paragraph")
            if btype == "heading":
                hp = doc.add_paragraph()
                style_p(hp, sb=10, sa=4, ls=1.15)
                hr = hp.add_run(str(blk.get("text", "")))
                hr.bold = True
                hr.font.size = Pt(12.5)
                hr.font.color.rgb = RGBColor(30, 41, 59)
            elif btype == "paragraph":
                pp = doc.add_paragraph()
                style_p(pp, sb=0, sa=6, ls=1.28)
                pr = pp.add_run(str(blk.get("text", "")))
                pr.font.size = Pt(11)
            elif btype == "bullets":
                for item in blk.get("items", []):
                    bp = doc.add_paragraph(style="List Bullet")
                    style_p(bp, sb=0, sa=3, ls=1.2)
                    bp.add_run(str(item)).font.size = Pt(10.5)
            elif btype == "numbered":
                for item in blk.get("items", []):
                    np = doc.add_paragraph(style="List Number")
                    style_p(np, sb=0, sa=3.5, ls=1.2)
                    np.add_run(str(item)).font.size = Pt(10.5)
            elif btype == "table":
                headers = blk.get("headers", [])
                rows = blk.get("rows", [])
                if headers:
                    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
                    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                    tbl.style = "Table Grid"
                    if is_rtl:
                        tbl._tbl.tblPr.append(OxmlElement("w:bidiVisual"))
                    for c_idx, h_text in enumerate(headers):
                        cell = tbl.rows[0].cells[c_idx]
                        cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="0F766E"/>'))
                        cp = cell.paragraphs[0]
                        style_p(cp, sb=2, sa=2, align=WD_ALIGN_PARAGRAPH.CENTER)
                        cr = cp.add_run(str(h_text))
                        cr.bold = True
                        cr.font.size = Pt(10)
                        cr.font.color.rgb = RGBColor(255, 255, 255)
                    for r_idx, r_data in enumerate(rows, start=1):
                        for c_idx, val in enumerate(r_data):
                            cell = tbl.rows[r_idx].cells[c_idx]
                            if r_idx % 2 == 0:
                                cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="F8FAFC"/>'))
                            cp = cell.paragraphs[0]
                            style_p(cp, sb=2, sa=2, align=WD_ALIGN_PARAGRAPH.CENTER)
                            cp.add_run(str(val)).font.size = Pt(9.8)

        if chart_data and chart_data.get("labels") and chart_data.get("values"):
            img_buf = self.generate_chart_buffer(
                title=chart_data.get("title", "Data Visualization"),
                labels=chart_data["labels"],
                values=chart_data["values"],
            )
            pic_p = doc.add_paragraph()
            style_p(pic_p, sb=8, sa=8, align=WD_ALIGN_PARAGRAPH.CENTER)
            pic_p.add_run().add_picture(img_buf, width=Cm(14.5))

        if recipient:
            sign_p = doc.add_paragraph()
            style_p(sign_p, sb=10, sa=0, ls=1.25)
            closing = f"وتفضلوا بقبول فائق الاحترام والتقدير،،{chr(10)}مقدمه: {sender}" if is_rtl else f"Sincerely,{chr(10)}{sender}"
            sr = sign_p.add_run(closing)
            sr.bold = True
            sr.font.size = Pt(11)

        doc.save(tmp)
        return self._atomic_swap(tmp, target)


    def analyze_tabular_file(self, file_path: Path, sample_rows: int = 5) -> dict[str, Any]:
        if not file_path.exists():
            return {"status": "error", "reason": f"File not found: {file_path}"}
        ext = file_path.suffix.lower()
        headers, rows = [], []
        if ext == ".csv":
            with open(file_path, "r", encoding="utf-8-sig", errors="ignore") as f:
                reader = list(csv.reader(f))
                if reader:
                    headers, rows = reader[0], reader[1:]
        elif ext in (".xlsx", ".xlx"):
            import openpyxl
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            all_data = list(wb.active.iter_rows(values_only=True))
            wb.close()
            if all_data:
                headers = [str(h or f"Col_{i}") for i, h in enumerate(all_data[0])]
                rows = [list(r) for r in all_data[1:]]
        else:
            return {"status": "unsupported", "reason": f"Unsupported extension: {ext}"}

        numeric_stats: dict[str, dict[str, float]] = {}
        for col_idx, col_name in enumerate(headers):
            nums = []
            for r in rows:
                if col_idx < len(r) and r[col_idx] is not None:
                    try:
                        nums.append(float(str(r[col_idx]).strip()))
                    except ValueError:
                        pass
            if nums:
                numeric_stats[col_name] = {
                    "count": len(nums), "sum": round(sum(nums), 3),
                    "mean": round(statistics.mean(nums), 3), "min": round(min(nums), 3), "max": round(max(nums), 3),
                }
        return {"status": "analyzed", "file": file_path.name, "total_rows": len(rows), "columns": headers, "numeric_summary": numeric_stats}

    def create_xlsx_file(self, filename: str, sheet_name: str, headers: list[str], rows: list[list[Any]], is_rtl: bool = True) -> Path:
        import openpyxl
        from openpyxl.styles import Alignment, Font, PatternFill

        target = self.exports_dir / (filename if filename.endswith(".xlsx") else f"{filename}.xlsx")
        tmp = target.with_suffix(".xlsx.tmp")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = sheet_name[:30]
        ws.views.sheetView[0].rightToLeft = is_rtl

        ws.append(headers)
        fill = PatternFill(start_color="0F766E", end_color="0F766E", fill_type="solid")
        font = Font(bold=True, color="FFFFFF", size=11)
        for cell in ws[1]:
            cell.fill = fill
            cell.font = font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        for r in rows:
            ws.append(r)

        for col in ws.columns:
            max_len = max(len(str(c.value or "")) for c in col) + 5
            ws.column_dimensions[__import__('openpyxl.utils').utils.get_column_letter(getattr(col, 'column', 1))].width = max(14, min(40, max_len))

        wb.save(tmp)
        wb.close()
        return self._atomic_swap(tmp, target)
