"""Build the two Vietnamese Word reports from checked-in experimental evidence.

Document tooling only: python-docx, matplotlib, numpy. Run from any directory.
This script checks the saved split/results and redraws descriptive figures;
it does not train models, modify notebook outputs, or claim a new experiment.
"""

from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
FIGURES = ROOT / "reports/figures"
PEOPLE = [
    ["Nguyễn Duy Thuận", "25TX810025"],
    ["Đoàn Thị Mỹ Thiện", "25TX810023"],
    ["Phạm Văn Bình", "25TX610001"],
]
REFERENCES = [
    ("[1] Sakar, C. và Kastro, Y. (2018). Online Shoppers Purchasing Intention Dataset [Dataset]. UCI Machine Learning Repository. Giấy phép CC BY 4.0.", "https://doi.org/10.24432/C5F88Q"),
    ("[2] Saito, T. và Rehmsmeier, M. (2015). The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets. PLOS ONE, 10(3), e0118432.", "https://doi.org/10.1371/journal.pone.0118432"),
    ("[3] scikit-learn. Tuning the decision threshold for class prediction. Tài liệu trực tuyến, truy cập ngày 03/12/2026.", "https://scikit-learn.org/stable/modules/classification_threshold.html"),
    ("[4] scikit-learn. Probability calibration. Tài liệu trực tuyến, truy cập ngày 03/12/2026.", "https://scikit-learn.org/stable/modules/calibration.html"),
]


def evidence():
    path = ROOT / "data/online_shoppers_intention.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    split = json.loads((ROOT / "data/split_indices.json").read_text())
    scores = list(csv.DictReader((ROOT / "reports/validation_scores.csv").open()))
    assert hashlib.sha256(path.read_bytes()).hexdigest() == split["csv_sha256"]
    train, test = split["train_indices"], split["test_indices"]
    assert len(train) == len(set(train)) == 9864
    assert len(test) == len(set(test)) == 2466
    assert not set(train).intersection(test)
    assert set(train + test) == set(range(len(rows)))
    assert len(rows) == split["n_rows"] == 12330
    assert Counter(r["Revenue"] for r in rows) == {"TRUE": 1908, "FALSE": 10422}
    assert sum(rows[i]["Revenue"] == "TRUE" for i in train) == 1526
    assert sum(rows[i]["Revenue"] == "TRUE" for i in test) == 382
    assert sum(v == "" for r in rows for v in r.values()) == 0
    assert len(rows) - len({tuple(r.values()) for r in rows}) == 125
    for score in scores:
        fold_values = [float(score[f"ap_fold_{i}"]) for i in range(1, 6)]
        assert abs(statistics.mean(fold_values) - float(score["mean_average_precision"])) < 1e-7
        assert abs(statistics.pstdev(fold_values) - float(score["std_average_precision"])) < 1e-7
    assert round(223 / (223 + 513), 4) == 0.3030
    assert round(223 / 382, 4) == 0.5838
    assert round(446 / (446 + 513 + 159), 4) == 0.3989
    return rows, train, scores


def figures(rows, train):
    FIGURES.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.6), layout="constrained")
    for ax, column, label in zip(axes, ["ProductRelated", "ProductRelated_Duration"], ["Số trang sản phẩm", "Thời gian xem sản phẩm (giây)"]):
        for target, name, style in [("TRUE", "Có mua", "-"), ("FALSE", "Không mua", "--")]:
            values = np.sort([float(rows[i][column]) for i in train if rows[i]["Revenue"] == target])
            ax.step(values, np.arange(1, len(values) + 1) / len(values), where="post", color="black", linestyle=style, label=name, linewidth=1.4)
        ax.set(xlabel=label, ylabel="Tỷ lệ tích lũy", ylim=(0, 1.02))
        ax.set_xscale("symlog", linthresh=1)
        ax.set_xlim(left=0)
        ax.grid(axis="y", color="0.85", linewidth=0.5)
        ax.legend(loc="upper left", frameon=False)
    fig.savefig(FIGURES / "report_eda.png", dpi=210)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(5.4, 3.6), layout="constrained")
    matrix = np.array([[1571, 513], [159, 223]])
    ax.imshow(matrix, cmap="Greys", vmin=0, vmax=1900)
    for (y, x), value in np.ndenumerate(matrix):
        ax.text(x, y, f"{value:,}".replace(",", "."), ha="center", va="center", color="white" if value > 1000 else "black", fontsize=14)
    ax.set(xticks=[0, 1], yticks=[0, 1], xticklabels=["Không mua", "Có mua"], yticklabels=["Không mua", "Có mua"], xlabel="Nhãn dự đoán", ylabel="Nhãn thực tế")
    fig.savefig(FIGURES / "report_confusion_matrix.png", dpi=210)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(7.5, 3.5), layout="constrained")
    ax.errorbar([25, 50, 75, 100], [0.35310, 0.37836, 0.37779, 0.38277], yerr=[0.02233, 0.02889, 0.02338, 0.02026], color="black", marker="o", capsize=4, linewidth=1.3)
    ax.set(xticks=[25, 50, 75, 100], xlabel="Tỷ lệ nhóm dùng để huấn luyện (%)", ylabel="AP trung bình trên validation", ylim=(0.32, 0.42))
    ax.grid(axis="y", color="0.85", linewidth=0.5)
    fig.savefig(FIGURES / "report_learning_curve.png", dpi=210)
    plt.close(fig)


def elem(tag, **attrs):
    node = OxmlElement(tag)
    for key, value in attrs.items():
        node.set(qn("w:" + key), str(value))
    return node


def field(paragraph, instruction, cached="1"):
    r = paragraph.add_run()
    r._r.append(elem("w:fldChar", fldCharType="begin"))
    node = elem("w:instrText")
    node.set(qn("xml:space"), "preserve")
    node.text = " " + instruction + " "
    r._r.append(node)
    r._r.append(elem("w:fldChar", fldCharType="separate"))
    paragraph.add_run(cached)
    paragraph.add_run()._r.append(elem("w:fldChar", fldCharType="end"))


class Report:
    def __init__(self, short_title, cover=False):
        self.d = Document()
        self.bookmarks = []
        self.toc_entries = []
        self.table_number = 0
        sec = self.d.sections[0]
        sec.page_width, sec.page_height = Cm(21), Cm(29.7)
        sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.2)
        sec.left_margin, sec.right_margin = Cm(3), Cm(2)
        sec.header_distance, sec.footer_distance = Cm(1), Cm(1)
        sec.different_first_page_header_footer = cover
        for name in ["Normal", "Title", "Subtitle", "Heading 1", "Heading 2", "Heading 3", "Caption"]:
            st = self.d.styles[name]
            st.font.name = "Times New Roman"
            st.font.color.rgb = RGBColor(0, 0, 0)
            st._element.get_or_add_rPr().append(elem("w:rFonts", ascii="Times New Roman", hAnsi="Times New Roman", eastAsia="Times New Roman", cs="Times New Roman"))
        normal = self.d.styles["Normal"]
        normal.font.size = Pt(13)
        pf = normal.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf.line_spacing = 1.3
        pf.space_after = Pt(6)
        pf.first_line_indent = Cm(0.75)
        pf.widow_control = True
        for name, size in [("Heading 1", 14), ("Heading 2", 13), ("Heading 3", 13)]:
            st = self.d.styles[name]
            st.font.size, st.font.bold = Pt(size), True
            st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
            st.paragraph_format.first_line_indent = Cm(0)
            st.paragraph_format.space_before = Pt(12)
            st.paragraph_format.space_after = Pt(6)
            st.paragraph_format.keep_with_next = True
            st.paragraph_format.keep_together = True
        for name in ["Title", "Subtitle", "Caption"]:
            self.d.styles[name].paragraph_format.first_line_indent = Cm(0)
        self.d.styles["Title"].font.size = Pt(17)
        self.d.styles["Title"].font.bold = True
        self.d.styles["Caption"].font.size = Pt(11.5)
        self.d.styles["Caption"].font.italic = False
        self.d.styles["Caption"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        header = sec.header.paragraphs[0]
        header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        header.paragraph_format.first_line_indent = Cm(0)
        r = header.add_run(short_title)
        r.font.size = Pt(10)
        footer = sec.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        footer.paragraph_format.first_line_indent = Cm(0)
        field(footer, "PAGE")
        self.d.core_properties.author = "; ".join(row[0] for row in PEOPLE)
        self.d.core_properties.title = short_title
        self.d.core_properties.language = "vi-VN"
        self.d.core_properties.comments = "Nội dung đối chiếu với CSV, mã nguồn và kết quả notebook đã lưu; không huấn luyện lại trong lần biên tập."

    def para(self, text, *, bold=False, indent=True, align=None, size=None):
        p = self.d.add_paragraph()
        if not indent:
            p.paragraph_format.first_line_indent = Cm(0)
        if align is not None:
            p.alignment = align
        run = p.add_run(text)
        run.bold = bold
        if size:
            run.font.size = Pt(size)
        return p

    def heading(self, text, level=1, page=False):
        p = self.d.add_heading(text, level)
        p.paragraph_format.page_break_before = page
        if level == 1:
            name = "section" + str(len(self.bookmarks) + 1)
            start = elem("w:bookmarkStart", id=len(self.bookmarks) + 1, name=name)
            end = elem("w:bookmarkEnd", id=len(self.bookmarks) + 1)
            p._p.insert(0, start)
            p._p.append(end)
            self.bookmarks.append((text, name))
        return p

    def caption(self, text, before=False):
        p = self.d.add_paragraph(text, "Caption")
        p.paragraph_format.keep_with_next = before
        p.paragraph_format.space_before = Pt(5)
        p.paragraph_format.space_after = Pt(6)
        return p

    def table(self, caption, headers, rows, widths, numeric=()):
        self.table_number += 1
        self.caption(f"Bảng {self.table_number}. {caption}", before=True)
        t = self.d.add_table(rows=1, cols=len(headers))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        props = t._tbl.tblPr
        props.append(elem("w:tblLayout", type="fixed"))
        borders = elem("w:tblBorders")
        for side in ["top", "left", "bottom", "right", "insideH", "insideV"]:
            borders.append(elem("w:" + side, val="single", sz=4, color="000000"))
        props.append(borders)
        margins = elem("w:tblCellMar")
        for side in ["top", "bottom"]:
            margins.append(elem("w:" + side, w=65, type="dxa"))
        for side in ["left", "right"]:
            margins.append(elem("w:" + side, w=85, type="dxa"))
        props.append(margins)
        for col, width in zip(t.columns, widths):
            col.width = Cm(width)
        row_values = [headers] + list(rows)
        keep_table = len(row_values) <= 7 and sum(len(str(v)) for row in row_values for v in row) < 1500
        for index, values in enumerate(row_values):
            row = t.rows[0] if index == 0 else t.add_row()
            row._tr.get_or_add_trPr().append(elem("w:cantSplit"))
            if index == 0:
                row._tr.get_or_add_trPr().append(elem("w:tblHeader"))
            for j, (cell, value, width) in enumerate(zip(row.cells, values, widths)):
                cell.width = Cm(width)
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                p = cell.paragraphs[0]
                p.paragraph_format.first_line_indent = Cm(0)
                p.paragraph_format.line_spacing = 1.1
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1)
                p.paragraph_format.keep_with_next = index == 0 or (keep_table and index < len(row_values) - 1)
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER if index == 0 else (WD_ALIGN_PARAGRAPH.RIGHT if j in numeric else WD_ALIGN_PARAGRAPH.LEFT)
                run = p.add_run(str(value))
                run.font.size = Pt(11.5)
                run.bold = index == 0
        spacer = self.d.add_paragraph()
        spacer.paragraph_format.space_after = Pt(0)
        spacer.paragraph_format.space_before = Pt(0)
        spacer.paragraph_format.line_spacing = Pt(3)
        spacer.add_run().font.size = Pt(2)
        return t

    def image(self, file, caption, width=15.5):
        p = self.d.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_after = Pt(0)
        p.add_run().add_picture(str(FIGURES / file), width=Cm(width))
        self.caption(caption)

    def note(self, text):
        p = self.para(text, indent=False, size=10.5)
        p.paragraph_format.line_spacing = 1.1
        p.runs[0].italic = True

    def references(self, count=4, page=False):
        self.heading("TÀI LIỆU THAM KHẢO", page=page)
        for description, url in REFERENCES[:count]:
            p = self.para(description + "\n" + url, indent=False, size=11.5)
            p.paragraph_format.left_indent = Cm(0.65)
            p.paragraph_format.first_line_indent = Cm(-0.65)
            p.paragraph_format.line_spacing = 1.15
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.keep_together = True

    def toc(self):
        self.heading("MỤC LỤC", page=True)
        self.toc_anchor = self.d.paragraphs[-1]

    def fill_toc(self):
        anchor = self.toc_anchor
        from docx.text.paragraph import Paragraph
        for title, bookmark in self.bookmarks:
            if title == "MỤC LỤC":
                continue
            node = OxmlElement("w:p")
            anchor._p.addnext(node)
            p = Paragraph(node, anchor._parent)
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_after = Pt(8)
            p.paragraph_format.tab_stops.add_tab_stop(Cm(15.7), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
            p.add_run(title + "\t")
            field(p, f"PAGEREF {bookmark} \\h", "")
            anchor = p

    def save(self, filename):
        self.d.save(ROOT / "submission" / filename)


def validation_table(report, scores):
    f = lambda s: f"{float(s):.4f}".replace(".", ",")
    report.table("Average Precision trên cùng 5 fold phân tầng của tập train", ["Mô hình", "AP trung bình", "Độ lệch chuẩn"], [[r["model"], f(r["mean_average_precision"]), f(r["std_average_precision"])] for r in scores], [7.4, 4.3, 4.3], numeric=(1, 2))
    report.note("Nguồn: reports/validation_scores.csv. Độ lệch chuẩn tính trên 5 điểm AP với ddof=0; không phải khoảng tin cậy.")


def milestone(scores):
    r = Report("Báo cáo tiến độ lần 1 • Dự đoán khả năng mua hàng")
    r.para("BÁO CÁO TIẾN ĐỘ LẦN 1", bold=True, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=17)
    r.para("DỰ ĐOÁN KHẢ NĂNG MUA HÀNG TRÊN WEBSITE", bold=True, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=14)
    r.para("Học phần: Machine Learning | Học kỳ 1, năm học 2026–2027", indent=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    r.para("Ngày lập: 02/12/2026 | Phạm vi: dữ liệu, EDA và mô hình ban đầu", indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=11.5)
    r.table("Thành viên nhóm", ["Họ tên", "MSSV"], PEOPLE, [10, 6])
    r.heading("1. Mục tiêu và phạm vi")
    r.para("Đề tài nghiên cứu khả năng xếp hạng và phân loại một phiên truy cập website theo khả năng có mua hàng. Mỗi dòng là một phiên; nhãn Revenue=True biểu thị có mua. Đầu vào gồm các đặc trưng hành vi và ngữ cảnh đã tổng hợp theo phiên. Phạm vi hiện tại là thực nghiệm offline trên bộ dữ liệu UCI, chưa đánh giá dự đoán sớm trong lúc phiên đang diễn ra.")
    r.para("Tại mốc báo cáo lần 1, mục tiêu là kiểm tra dữ liệu, cố định cách chia train/test, phân tích khám phá dữ liệu (EDA) trên train và so sánh năm mô hình bằng validation thống nhất. Đầu ra của mốc này là cấu hình ứng viên cho bước đánh giá cuối; chưa sử dụng kết quả test để xếp hạng mô hình.")
    r.heading("2. Dữ liệu và chuẩn bị đầu vào")
    r.para("Sử dụng Online Shoppers Purchasing Intention Dataset của Sakar và Kastro (2018), công bố tại UCI theo giấy phép CC BY 4.0 [1]. CSV có 12.330 phiên, 17 đặc trưng gốc và nhãn Revenue. Có 1.908 phiên mua (15,47%) và 10.422 phiên không mua; lớp mua là lớp dương trong mọi phép đánh giá.")
    r.para("Kiểm tra CSV ghi nhận không có giá trị thiếu và có 125 dòng trùng hoàn toàn, tính từ lần xuất hiện thứ hai. Giữ các dòng này do CSV không có mã phiên để phân biệt phiên bị lặp với các phiên có cùng giá trị tổng hợp. Tách Revenue khỏi đầu vào; loại PageValues trong cấu hình chính do chưa xác minh thời điểm chỉ số này có sẵn khi dự đoán. Bộ đầu vào còn 16 đặc trưng trước mã hóa.")
    r.para("Dữ liệu được chia phân tầng 80/20 bằng random_state=42: tập huấn luyện (train) có 9.864 phiên, gồm 1.526 phiên mua; tập kiểm tra (test) có 2.466 phiên, gồm 382 phiên mua. Hai tập không chung vị trí dòng. Chỉ mục được lưu trong split_indices.json cùng SHA-256 của CSV để khôi phục đúng dữ liệu và thứ tự dòng ở các lần chạy sau.")
    r.heading("3. Công việc đã hoàn thành")
    r.table("Sản phẩm tại mốc tiến độ lần 1", ["Hạng mục", "Nội dung đã thực hiện", "Minh chứng"], [
        ["Kiểm tra dữ liệu", "Kiểm tra kích thước, kiểu biến, nhãn, giá trị thiếu và dòng trùng; xác định 16 biến cho cấu hình chính.", "Notebook 01; data/README.md"],
        ["Cố định train/test", "Lưu split 80/20; kiểm tra index duy nhất, hai tập rời nhau và phủ đủ dữ liệu; kiểm tra hash CSV.", "Notebook 01; split_indices.json"],
        ["EDA trên train", "Vẽ phân bố nhãn và ECDF; so sánh mức tương tác giữa nhóm mua và không mua.", "Notebook 01"],
        ["Huấn luyện sơ bộ", "Dựng pipeline, so sánh 5 mô hình trên cùng 5 fold và xuất AP từng fold.", "Notebook 02; validation_scores.csv"],
    ], [3.0, 9.0, 4.0])
    r.note("Notebook 01: notebooks/01_eda.ipynb; Notebook 02: notebooks/02_training.ipynb. Bảng điểm nằm trong reports/; split nằm trong data/.")
    r.para("EDA trên train cho thấy nhóm mua có trung vị 29 trang sản phẩm và 1.120,8 giây xem sản phẩm, cao hơn nhóm không mua với 16 trang và 511,3 giây. Khoảng tứ phân vị số trang tương ứng là 15–57 và 6–35. Hai phân bố vẫn chồng lấn: mức tương tác là tín hiệu liên quan đến nhãn nhưng chưa đủ để quyết định một phiên chắc chắn mua hàng.")
    r.heading("4. Phương pháp và kết quả sơ bộ")
    r.para("Bảy biến danh mục gồm Month, OperatingSystems, Browser, Region, TrafficType, VisitorType và Weekend được one-hot encode; các mã số danh mục không được coi là đại lượng có thứ tự. Logistic Regression và kNN dùng StandardScaler cho biến số; hai mô hình cây giữ thang số gốc. Toàn bộ tiền xử lý nằm trong Pipeline và chỉ được fit trên phần học của mỗi fold.")
    r.para("Dùng StratifiedKFold(n_splits=5, shuffle=True, random_state=42) trên train. Năm mô hình dùng đúng các cặp phần học/validation giống nhau. Chọn Average Precision (AP) làm độ đo chính để phản ánh chất lượng xếp hạng lớp mua trong dữ liệu mất cân bằng [2]. AP không phải tỷ lệ phân loại đúng; mô hình có Accuracy cao vẫn có thể bỏ sót phần lớn phiên mua.")
    validation_table(r, scores)
    r.para("Random Forest đạt AP trung bình 0,3762, cao nhất trong các cấu hình đã thử; Logistic Regression đạt 0,3232 và DummyClassifier đạt 0,1547. Cấu hình Random Forest gồm 100 cây, max_depth=12, min_samples_leaf=5, random_state=42 và class_weight=None. AP của mô hình qua năm fold dao động từ 0,3463 đến 0,4293. Nhóm chọn đây là ứng viên cho bước tiếp theo, chưa kết luận hiệu năng triển khai thực tế.")
    r.heading("5. Khó khăn và hướng xử lý")
    r.para("Lớp mua chỉ chiếm khoảng 15,47%, nên giai đoạn đánh giá cuối cần báo cáo thêm Precision, Recall, F1 và confusion matrix. Ngưỡng phân loại phải được chọn bằng dữ liệu train/validation thay vì mặc định 0,5 hoặc điều chỉnh theo test.")
    r.para("Không trùng index chưa đồng nghĩa không trùng vector đặc trưng. Các dòng có cùng đầu vào có thể nằm ở hai phía của một fold, làm việc đánh giá cần được kiểm tra thêm. Dự kiến dùng validation theo nhóm vector giống nhau để kiểm tra độ ổn định. Việc loại PageValues là lựa chọn thận trọng về thời điểm có dữ liệu; chưa đủ bằng chứng để khẳng định cột này chắc chắn gây rò rỉ nhãn.")
    r.heading("6. Phân công phụ trách")
    r.table("Phạm vi phụ trách theo kế hoạch nhóm", ["Thành viên", "Công việc phụ trách"], [
        ["Nguyễn Duy Thuận", "Chia và lưu train/test; xây dựng pipeline; huấn luyện và so sánh mô hình; tổng hợp nội dung kỹ thuật."],
        ["Đoàn Thị Mỹ Thiện", "Đối chiếu nguồn dữ liệu, quy mô và phân bố nhãn; kiểm tra số liệu EDA; chuẩn bị giải thích hành vi xem sản phẩm."],
        ["Phạm Văn Bình", "Chuẩn bị nội dung đối chiếu kết quả và confusion matrix cho giai đoạn đánh giá; hỗ trợ tài liệu trình bày."],
    ], [4.5, 11.5])
    r.note("Phân công dẫn theo hồ sơ dự án; không dùng bảng này để thay cho minh chứng đóng góp cá nhân.")
    r.heading("7. Kế hoạch giai đoạn tiếp theo")
    r.para("Bước 1. Giữ cấu hình được chọn bằng validation; tạo dự đoán out-of-fold (OOF) trên train và chọn ngưỡng tối đa hóa F1 lớp mua. Mỗi dự đoán OOF phải đến từ mô hình chưa học dòng tương ứng.", indent=False)
    r.para("Bước 2. Fit lại pipeline trên toàn bộ train rồi đánh giá cấu hình đã chốt trên test. Báo cáo AP, ROC-AUC, Precision, Recall, F1 và confusion matrix; phân tích phiên mua bị bỏ sót và phiên không mua bị báo nhầm.", indent=False)
    r.para("Bước 3. Kiểm tra độ ổn định bằng grouped CV; tổng hợp báo cáo cuối kỳ, slide và demo cục bộ. Điều kiện hoàn thành là các bảng, biểu đồ và báo cáo thống nhất với output notebook.", indent=False)
    r.note("Báo cáo phản ánh phạm vi mốc Milestone. Kết quả test và thực nghiệm mở rộng được trình bày trong báo cáo cuối kỳ.")
    r.references(count=2)
    r.save("Bao_cao_tien_do_lan_1.docx")


def final_report(scores):
    r = Report("Đồ án Machine Learning • Dự đoán khả năng mua hàng", cover=True)
    r.para("HỌC PHẦN MACHINE LEARNING", bold=True, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=15)
    r.para("Học kỳ 1 • Năm học 2026–2027", indent=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    p = r.para("BÁO CÁO ĐỒ ÁN CUỐI KỲ", bold=True, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=19)
    p.paragraph_format.space_before = Pt(72)
    p.paragraph_format.space_after = Pt(24)
    r.para("DỰ ĐOÁN KHẢ NĂNG MUA HÀNG\nTRÊN WEBSITE", bold=True, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=17)
    r.para("Online Shoppers Purchasing Intention", indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=13)
    r.para("", indent=False)
    r.table("Thành viên thực hiện", ["Họ tên", "MSSV"], PEOPLE, [10, 6])
    p = r.para("Ngày lập báo cáo: 03/12/2026", indent=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    p.paragraph_format.space_before = Pt(60)
    # Cover membership is not part of the numbered scientific tables.
    for p in r.d.paragraphs:
        if p.text == "Bảng 1. Thành viên thực hiện":
            p.text = "Thành viên thực hiện"
    r.table_number = 0
    r.toc()
    r.heading("TÓM TẮT", page=True)
    r.para("Đồ án nghiên cứu khả năng xếp hạng và phân loại phiên truy cập có dẫn đến mua hàng trên bộ Online Shoppers Purchasing Intention. Dữ liệu gồm 12.330 phiên, trong đó 15,47% có mua. Cấu hình chính dùng 16 đặc trưng và loại PageValues vì chưa xác minh thời điểm chỉ số này có sẵn. Dữ liệu được chia phân tầng thành 9.864 phiên huấn luyện (train) và 2.466 phiên kiểm tra (test); mọi lựa chọn mô hình và ngưỡng trong quy trình chính đều dựa trên train.")
    r.para("Năm mô hình được so sánh trên cùng năm fold validation, với tiền xử lý được fit trong từng fold. Random Forest đạt Average Precision (AP) trung bình cao nhất là 0,3762. Trên test, mô hình đạt AP 0,3542 và ROC-AUC 0,7610. Ở ngưỡng 0,209649 chọn từ dự đoán out-of-fold, mô hình phát hiện đúng 223/382 phiên mua, bỏ sót 159 phiên và báo nhầm 513 phiên; Precision là 30,30%, Recall là 58,38%, F1 là 0,3989.")
    r.para("Các phép kiểm tra trên train gồm grouped CV, nested CV, learning curve, so sánh bộ đặc trưng và calibration. Random Forest vẫn đứng trên Logistic Regression khi tách fold theo nhóm vector giống nhau; quy trình tinh chỉnh đã thử chưa cải thiện AP. Kết quả cho thấy mô hình có tín hiệu xếp hạng lớp mua, đồng thời còn nhiều báo nhầm và khoảng cách lớn giữa điểm fit với validation. Kết luận giới hạn ở đánh giá offline trên dữ liệu phiên đã tổng hợp.")
    r.para("Từ khóa: phân loại nhị phân; dữ liệu mất cân bằng; Random Forest; Average Precision; hành vi mua hàng.", indent=False, size=12)
    r.heading("1. GIỚI THIỆU")
    r.heading("1.1. Bối cảnh và câu hỏi nghiên cứu", 2)
    r.para("Một website bán hàng có nhiều lượt truy cập không kết thúc bằng giao dịch. Việc nhận diện tín hiệu mua hàng có thể hỗ trợ phân tích và ưu tiên các phiên cần quan tâm. Tuy nhiên, hệ thống chỉ có ích khi đo được cả khả năng phát hiện phiên mua lẫn lượng cảnh báo sai. Đồ án đặt hai câu hỏi: mô hình nào xếp hạng lớp mua tốt nhất trong các cấu hình cơ bản đã thử, và ngưỡng chọn trên train tạo ra mức bỏ sót, báo nhầm nào trên test?")
    r.heading("1.2. Mục tiêu và phạm vi", 2)
    r.para("Các mục tiêu gồm kiểm tra dữ liệu, khảo sát hành vi theo nhãn, xây dựng pipeline tiền xử lý, so sánh mô hình bằng AP, chọn ngưỡng và phân tích lỗi; đồng thời kiểm tra độ nhạy với cách chia fold, bộ đặc trưng và calibration. Đơn vị quan sát là một phiên truy cập; Revenue=True là lớp dương. CSV chỉ có các giá trị tổng hợp, nên đồ án chưa đánh giá dự đoán tại một thời điểm sớm trong phiên hoặc hiệu quả can thiệp làm tăng doanh thu.")
    r.heading("2. DỮ LIỆU VÀ PHÂN TÍCH KHÁM PHÁ")
    r.heading("2.1. Nguồn dữ liệu và chất lượng", 2)
    r.para("Bộ Online Shoppers Purchasing Intention Dataset được Sakar và Kastro công bố năm 2018 trên UCI, giấy phép CC BY 4.0 [1]. CSV trong dự án có 12.330 phiên, 17 đặc trưng gốc và nhãn Revenue. Kiểm tra trực tiếp ghi nhận không có giá trị thiếu và có 125 dòng trùng hoàn toàn sau lần xuất hiện đầu tiên. Do thiếu mã phiên để xác minh bản ghi lặp, nhóm giữ nguyên dữ liệu và bổ sung kiểm tra theo nhóm đặc trưng giống nhau.")
    r.table("Quy mô dữ liệu và phân bố nhãn", ["Tập dữ liệu", "Số phiên", "Phiên mua", "Tỷ lệ mua"], [["Toàn bộ", "12.330", "1.908", "15,47%"], ["Train", "9.864", "1.526", "15,47%"], ["Test", "2.466", "382", "15,49%"]], [5.5, 3.5, 3.5, 3.5], numeric=(1, 2, 3))
    r.heading("2.2. Nhóm đặc trưng và lựa chọn đầu vào", 2)
    r.table("Các nhóm biến trong dữ liệu", ["Nhóm", "Biến và cách sử dụng"], [
        ["Số trang và thời lượng", "Administrative, Informational, ProductRelated và ba biến thời lượng tương ứng (_Duration). Dùng như biến số."],
        ["Chỉ số thoát", "BounceRates, ExitRates. Dùng như biến số; diễn giải theo chỉ số phân tích web của dữ liệu nguồn."],
        ["Ngữ cảnh phiên", "SpecialDay là biến số. Month, OperatingSystems, Browser, Region, TrafficType, VisitorType, Weekend là bảy biến danh mục."],
        ["Biến kiểm tra riêng", "PageValues liên quan đến giá trị trang/giao dịch; loại khỏi cấu hình chính, chỉ dùng trong thí nghiệm độ nhạy."],
        ["Nhãn", "Revenue: TRUE là có mua, FALSE là không mua; không đưa nhãn vào ma trận đầu vào."],
    ], [4.0, 12.0])
    r.para("Sau khi tách nhãn và bỏ PageValues, mô hình chính có 16 đặc trưng gốc. Việc loại PageValues nhằm tránh dựa vào thông tin chưa xác minh thời điểm có sẵn, không đồng nghĩa đã chứng minh biến này gây rò rỉ nhãn. Kết quả có và không có biến này được so sánh trên cùng các fold ở mục 5.3.")
    r.heading("2.3. Cố định train/test và EDA trên train", 2)
    r.para("Chia phân tầng 80/20 bằng train_test_split với random_state=42. Các vị trí dòng được lưu theo thứ tự trong data/split_indices.json; SHA-256 của CSV được kiểm tra trước khi sử dụng. Index của hai tập rời nhau, không lặp trong từng tập và phủ đủ 12.330 dòng. Không trùng index vẫn có thể có vector đặc trưng giống nhau; vấn đề này được xem xét ở mục 5.1.")
    r.para("EDA theo nhãn chỉ dùng train. Nhóm mua có trung vị 29 trang sản phẩm và 1.120,8 giây xem sản phẩm; nhóm không mua có các giá trị tương ứng là 16 trang và 511,3 giây. Khoảng tứ phân vị số trang là 15–57 ở nhóm mua và 6–35 ở nhóm không mua. Mức tương tác cao có liên hệ với nhãn mua, nhưng vùng chồng lấn cho thấy không thể dùng riêng số trang để phân loại chắc chắn.")
    r.image("report_eda.png", "Hình 1. Phân bố tích lũy số trang và thời gian xem sản phẩm trên train")
    r.note("ECDF biểu diễn tỷ lệ phiên có giá trị không vượt quá mức trên trục ngang, với mẫu số riêng cho mỗi nhóm. Trục ngang dùng symlog để giữ giá trị 0 và quan sát phần đuôi dài. Nguồn: CSV gốc và split đã lưu.")
    r.heading("3. PHƯƠNG PHÁP THỰC NGHIỆM")
    r.heading("3.1. Tiền xử lý trong Pipeline", 2)
    r.para("ColumnTransformer one-hot encode bảy biến danh mục với handle_unknown=\"ignore\". Các mã như Browser, Region và TrafficType được xem là danh mục thay vì số có khoảng cách. Logistic Regression và kNN áp dụng StandardScaler cho chín biến số còn lại; Decision Tree và Random Forest giữ thang số gốc. Không cần điền dữ liệu thiếu trong CSV hiện tại.")
    r.para("Encoder, scaler và bộ phân loại được đóng gói trong cùng Pipeline. Ở mỗi fold, toàn bộ pipeline chỉ được fit trên phần học, sau đó mới biến đổi và dự đoán validation. Cách tổ chức này hạn chế rò rỉ từ khâu tiền xử lý; các vector trùng nhau giữa hai phía của fold vẫn cần được kiểm tra riêng.")
    r.heading("3.2. Mô hình và thiết kế validation", 2)
    r.table("Cấu hình ban đầu của năm mô hình", ["Mô hình", "Vai trò và tham số chính"], [
        ["DummyClassifier", "strategy=\"prior\"; trả cùng điểm mua theo tỷ lệ lớp trong phần học, làm mốc so sánh tối thiểu."],
        ["Logistic Regression", "max_iter=1000; chuẩn hóa biến số trước khi học."],
        ["kNN", "n_neighbors=25; chuẩn hóa biến số để so sánh khoảng cách."],
        ["Decision Tree", "max_depth=5, min_samples_leaf=20, random_state=42."],
        ["Random Forest", "n_estimators=100, max_depth=12, min_samples_leaf=5, class_weight=None, random_state=42, n_jobs=1."],
    ], [5.0, 11.0])
    r.para("Dùng cùng danh sách năm fold từ StratifiedKFold(n_splits=5, shuffle=True, random_state=42) trên train. Chọn cấu hình theo AP trung bình của năm phần validation. Độ lệch chuẩn sử dụng ddof=0. Đây là so sánh các cấu hình cụ thể đã thử, chưa chứng minh một họ thuật toán luôn tốt hơn trên mọi dữ liệu.")
    r.heading("3.3. Độ đo và ý nghĩa", 2)
    r.para("Do lớp mua chiếm tỷ lệ thấp, nhóm ưu tiên AP và đường Precision–Recall để xem chất lượng nhận diện lớp dương [2]. AP tính từ thứ hạng điểm dự đoán qua các mức recall; không phải Accuracy. ROC-AUC là chỉ số bổ sung. Cả AP và ROC-AUC dùng điểm mua, không phụ thuộc vào ngưỡng phân loại đang chọn.")
    r.para("Với TP là phiên mua phát hiện đúng, FP là phiên không mua bị báo nhầm, FN là phiên mua bị bỏ sót và TN là phiên không mua được nhận diện đúng:")
    r.para("Precision = TP / (TP + FP)\nRecall = TP / (TP + FN)\nF1 = 2TP / (2TP + FP + FN)", indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=12)
    r.heading("3.4. Chọn ngưỡng và đánh giá cuối", 2)
    r.para("Sau khi chọn Random Forest bằng validation, tạo điểm out-of-fold (OOF) với cùng năm fold phân tầng trên train. Mỗi dòng có điểm từ một pipeline chưa được fit trên chính dòng đó. Chọn ngưỡng tối đa hóa F1 lớp mua trên các điểm OOF; khi đồng hạng chọn ngưỡng cao nhất. Giá trị thu được là 0,20964924233624288; F1 OOF tại đây là 0,4239, so với 0,0405 tại ngưỡng 0,5.")
    r.para("Giữ nguyên bộ biến, tham số và ngưỡng; fit pipeline trên toàn bộ train rồi đo trên test. Việc lựa chọn ngưỡng không dùng test [3]. F1 OOF dùng để chọn ngưỡng là điểm phục vụ lựa chọn, không phải một ước lượng độc lập cho toàn bộ quy trình chọn mô hình và ngưỡng. Trong báo cáo, ngưỡng được làm tròn để trình bày nhưng mã dự đoán dùng giá trị đầy đủ.")
    r.heading("4. KẾT QUẢ VÀ PHÂN TÍCH LỖI")
    r.heading("4.1. So sánh trên validation", 2)
    validation_table(r, scores)
    r.para("Random Forest có AP trung bình cao nhất (0,3762), hơn Logistic Regression 0,0530 điểm AP và cao hơn baseline (0,1547). AP qua năm fold của Random Forest nằm trong khoảng 0,3463–0,4293. Chênh lệch này hỗ trợ chọn cấu hình để đánh giá tiếp; báo cáo không thực hiện kiểm định để kết luận khác biệt có ý nghĩa thống kê.")
    r.heading("4.2. Kết quả trên tập test", 2)
    r.table("Kết quả Random Forest tại ngưỡng đã chốt", ["Chỉ số", "Giá trị"], [["Average Precision", "0,3542"], ["ROC-AUC", "0,7610"], ["Precision lớp mua", "30,30%"], ["Recall lớp mua", "58,38%"], ["F1 lớp mua", "0,3989"]], [10, 6], numeric=(1,))
    r.note("Nguồn: output notebooks/03_evaluation.ipynb; test có 2.466 phiên. AP test thấp hơn AP validation trung bình; không điều chỉnh lại mô hình hoặc ngưỡng theo kết quả này.")
    r.image("report_confusion_matrix.png", "Hình 2. Confusion matrix trên test tại ngưỡng 0,209649", width=10.5)
    r.para("Mô hình dự đoán có mua cho 736 phiên, trong đó 223 phiên thực sự mua và 513 phiên không mua. Trong tổng số 382 phiên mua, mô hình bỏ sót 159 phiên. Vì vậy, Recall 58,38% phản ánh khả năng tìm được hơn một nửa lớp mua, còn Precision 30,30% cho thấy phần lớn cảnh báo mua vẫn là báo nhầm. Chưa có cơ sở quy đổi các cảnh báo này thành lợi ích kinh doanh khi thiếu chi phí can thiệp và giá trị giao dịch.")
    r.para("Baseline luôn đoán không mua đạt Accuracy 84,51% nhưng Recall lớp mua bằng 0. Accuracy của Random Forest tại ngưỡng đang xét là 72,75% (1.794/2.466 phiên đúng). Việc Accuracy thấp hơn baseline phản ánh sự đánh đổi khi mô hình bắt đầu phát hiện lớp mua; không thể chỉ dựa vào Accuracy để đánh giá mục tiêu của đề tài.")
    r.heading("4.3. Đặc điểm của lỗi", 2)
    r.table("Trung vị một số đặc trưng theo nhóm dự đoán trên test", ["Nhóm", "Điểm mua", "Số trang sản phẩm", "Thời gian sản phẩm (giây)"], [["TP", "0,3088", "42", "1.460,9083"], ["FN", "0,1526", "18", "603,7071"], ["FP", "0,2628", "35", "1.199,9167"], ["TN", "0,0871", "12", "324,7692"]], [2.0, 3.2, 4.8, 6.0], numeric=(1, 2, 3))
    r.para("Các phiên mua bị bỏ sót có mức tương tác trung vị thấp hơn nhóm mua được phát hiện; nhóm không mua bị báo nhầm lại có tương tác cao hơn nhóm không mua được phân loại đúng. Ví dụ, dòng CSV 9.576 (đếm vị trí từ 0) xem 337 trang sản phẩm, có điểm 0,6187 nhưng không mua; dòng 2.392 có mua sau khi xem 3 trang, song điểm chỉ 0,0180. Đây là mô tả lỗi quan sát được, không chứng minh số trang hay thời gian xem là nguyên nhân gây mua hàng.")
    r.heading("5. KIỂM TRA ĐỘ ỔN ĐỊNH VÀ ĐỘ TIN CẬY")
    r.para("Các thí nghiệm ở mục 5.1–5.5 chỉ dùng train; mục 5.6 ước lượng biến động trên test với mô hình và ngưỡng giữ cố định. Kết quả bổ sung không thay thế cấu hình đã dùng cho bảng test ở mục 4.2.")
    r.heading("5.1. Validation theo nhóm và khoảng cách fit–validation", 2)
    r.para("Gom các dòng có cùng bộ 16 đặc trưng trước tiền xử lý thành 9.773 nhóm; 61 nhóm chứa từ hai phiên trở lên. Với StratifiedKFold, mỗi fold có 21–33 dòng validation trùng vector với phần học. StratifiedGroupKFold giữ trọn nhóm ở một phía và đưa số dòng trùng vector về 0 trong cả năm fold. Nhóm này dựa trên vector đầu vào, không phải mã khách hàng.")
    r.table("AP khi chia fold thông thường và theo nhóm", ["Mô hình", "5 fold phân tầng", "5 fold phân tầng theo nhóm"], [["Random Forest", "0,3762 ± 0,0294", "0,3828 ± 0,0203"], ["Logistic Regression", "0,3232 ± 0,0196", "0,3251 ± 0,0158"]], [5.0, 5.0, 6.0])
    r.para("Random Forest vẫn có AP trung bình cao hơn Logistic Regression trong cách chia theo nhóm. AP tăng nhẹ không chứng minh việc trùng vector là có lợi hoặc có hại, vì thành phần các fold cũng thay đổi. Với Random Forest cố định trên cùng năm fold nhóm, AP phần fit trung bình là 0,6825 và AP validation là 0,3828. Khoảng cách khoảng 0,2997 cho thấy mô hình còn khớp mạnh với dữ liệu đã học; điểm fit không đại diện cho hiệu năng khái quát.")
    r.heading("5.2. Tinh chỉnh siêu tham số bằng nested grouped CV", 2)
    r.para("Grid gồm 12 tổ hợp: max_depth thuộc {8, 12, None}, min_samples_leaf thuộc {5, 15} và class_weight thuộc {None, balanced}. Trong mỗi fold ngoài, GridSearchCV chọn tham số theo AP trên bốn fold nhóm nội bộ; cấu hình được chọn sau đó chấm trên validation ngoài. Cấu hình cố định và quy trình tinh chỉnh dùng cùng năm fold ngoài để so sánh.")
    r.para("AP trung bình ngoài của cấu hình cố định là 0,38277, còn quy trình tinh chỉnh là 0,38083; chênh lệch trung bình theo cặp là −0,00193. Tìm trên toàn bộ train cho ứng viên max_depth=None, min_samples_leaf=5, class_weight=None với AP chọn cấu hình 0,38332. Điểm chọn cấu hình này không phải đánh giá độc lập; kết quả nested CV chưa cho thấy lợi ích của grid đã thử, nên giữ cấu hình ban đầu cho kết luận chính.")
    r.heading("5.3. Độ nhạy với bộ đặc trưng và mô hình boosting", 2)
    r.table("So sánh trên cùng năm fold nhóm của train", ["Cấu hình", "AP trung bình ± độ lệch chuẩn"], [["Random Forest – 16 đặc trưng chính", "0,38277 ± 0,02026"], ["Random Forest – thêm PageValues", "0,74265 ± 0,01810"], ["Random Forest – 8 biến ngữ cảnh", "0,26739 ± 0,01231"], ["HistGradientBoosting – 16 đặc trưng", "0,35902 ± 0,02126"]], [10.0, 6.0])
    r.para("Thêm PageValues làm AP tăng mạnh, nhưng để diễn giải hiệu năng cần xác minh chỉ số được tính từ dữ liệu nào và có sẵn tại thời điểm dự đoán hay không. Bộ tám biến ngữ cảnh gồm bảy biến danh mục cộng SpecialDay; AP thấp hơn cấu hình chính cho thấy việc bỏ các biến tổng hợp hành vi làm giảm khả năng xếp hạng trong thí nghiệm này. Đây chưa phải phép đo dự đoán sớm vì CSV không có chuỗi sự kiện và timestamp.")
    r.para("HistGradientBoosting được thử với max_iter=100, learning_rate=0.1, max_leaf_nodes=31 và random_state=42, xử lý danh mục theo dtype. AP thấp hơn Random Forest trên cùng các fold; kết luận chỉ áp dụng cho cấu hình boosting đã thử. Nhóm vector được cố định theo 16 biến chính trong mọi phương án để giữ thống nhất cách chia.")
    r.heading("5.4. Learning curve theo nhóm", 2)
    r.table("AP khi tăng lượng dữ liệu huấn luyện", ["Tỷ lệ nhóm fit", "Số phiên fit trung bình", "AP trung bình ± độ lệch chuẩn"], [["25%", "1.972,6", "0,35310 ± 0,02233"], ["50%", "3.942,2", "0,37836 ± 0,02889"], ["75%", "5.917,0", "0,37779 ± 0,02338"], ["100%", "7.891,2", "0,38277 ± 0,02026"]], [4.0, 5.5, 6.5], numeric=(1,))
    r.image("report_learning_curve.png", "Hình 3. Learning curve; thanh sai số là độ lệch chuẩn giữa năm fold", width=13.5)
    r.para("Trong từng fold, các tập fit nhỏ nằm trong tập lớn hơn, lấy trọn nhóm và giữ nguyên validation. AP tăng rõ nhất từ 25% lên 50%; từ 50% lên 100% tăng trung bình 0,00441, còn mốc 75% thấp hơn nhẹ so với 50%. Các mức sai số chồng lấn và đây chỉ là một cách lấy mẫu lồng nhau; chưa thể khẳng định mô hình đã đạt trần hoặc dự đoán hiệu năng với lượng dữ liệu ngoài các mốc đã thử.")
    r.heading("5.5. Calibration của điểm mua", 2)
    r.para("So sánh điểm Random Forest gốc với hiệu chỉnh sigmoid. Bộ hiệu chỉnh học từ OOF trên bốn fold nhóm bên trong từng fold ngoài; validation ngoài chỉ dùng để đo. Baseline trả tỷ lệ mua của phần fit cho mọi phiên validation tương ứng. Bảng dưới tổng hợp dự đoán OOF ngoài; loss càng nhỏ càng tốt. Brier loss và log loss đánh giá chất lượng dự đoán xác suất tổng thể, không chỉ riêng calibration [4].")
    r.table("Chất lượng điểm dự đoán trên OOF theo nhóm", ["Phương án", "Brier loss", "Log loss"], [["Random Forest gốc", "0,11315", "0,36059"], ["Hiệu chỉnh sigmoid", "0,11361", "0,36560"], ["Tỷ lệ mua phần fit", "0,13077", "0,43078"]], [8.0, 4.0, 4.0], numeric=(1, 2))
    r.para("Ở nhóm điểm cao nhất, điểm gốc trung bình là 33,10% và tỷ lệ mua quan sát là 36,64%; với sigmoid là 38,27% và 36,59%. Các nhóm được chia theo phân vị riêng của từng phương án nên không nhất thiết chứa cùng phiên. Sigmoid làm hai loss tổng thể tăng nhẹ; vì vậy nhóm chưa thay điểm gốc bằng sigmoid. Demo dùng điểm gốc để xếp hạng và gán nhãn, không coi điểm này là xác suất đã được bảo đảm hiệu chỉnh trong thực tế.")
    r.heading("5.6. Bootstrap và độ nhạy trên test", 2)
    r.para("Test có 2.454 nhóm vector trên 2.466 phiên. Lấy mẫu có hoàn lại 2.000 lần theo nhóm, với seed=42; các dòng cùng nhóm nhận cùng trọng số. Nhãn và điểm luôn được lấy cùng nhau; mô hình và ngưỡng không thay đổi. Lấy phân vị 2,5% và 97,5% để tạo khoảng bootstrap 95%, giả định các nhóm độc lập.")
    r.table("Khoảng bootstrap 95% với mô hình và ngưỡng cố định", ["Chỉ số", "Ước lượng test", "Khoảng bootstrap 95%"], [["Average Precision", "0,3542", "0,3101–0,4053"], ["Precision lớp mua", "30,30%", "26,94–33,65%"], ["Recall lớp mua", "58,38%", "53,20–63,23%"]], [5.5, 4.5, 6.0])
    r.para("Khoảng này chỉ mô tả biến động do lấy mẫu test có điều kiện theo mô hình đã fit; không bao gồm bất định do huấn luyện lại, chọn mô hình hoặc chuyển website. Có 29 phiên test trùng vector với train, đều thuộc lớp không mua. Bỏ tạm các phiên này trong kiểm tra độ nhạy làm AP đổi từ 0,354242 thành 0,354243, còn Precision và Recall không đổi. Kết quả chính vẫn dùng toàn bộ test; phép kiểm tra này không thay thế đánh giá trên dữ liệu độc lập.")
    r.heading("6. GIỚI HẠN VÀ HƯỚNG PHÁT TRIỂN")
    r.para("Thứ nhất, dữ liệu tổng hợp theo phiên không cho phép dựng lại chính xác những gì đã biết ở một lượt xem cụ thể. Muốn đánh giá dự đoán sớm cần log sự kiện có timestamp, mốc dự đoán rõ ràng và feature chỉ dùng thông tin có trước mốc đó.")
    r.para("Thứ hai, kết quả dựa trên một bộ UCI và một split train/test đã cố định. Grouped CV chỉ kiểm soát các vector giống hệt nhau, không chứng minh độc lập theo người dùng hoặc theo thời gian. Cần kiểm thử trên website khác hoặc một giai đoạn thời gian mới để đánh giá khả năng chuyển miền và biến động hành vi.")
    r.para("Thứ ba, mô hình còn nhiều báo nhầm, bỏ sót và khoảng cách fit–validation lớn. Ngưỡng hiện tại tối ưu F1 trên train, chưa tối ưu một mục tiêu kinh doanh có chi phí cụ thể. Trước khi áp dụng cần xác định chi phí FP/FN, ngân sách can thiệp và cách đo lợi ích thực tế; không suy ra tăng doanh thu chỉ từ AP hoặc Recall.")
    r.para("Hướng tiếp theo là thu thập dữ liệu theo thời gian, kiểm tra nguồn và thời điểm tính PageValues, đánh giá ngoài mẫu độc lập và thử các lựa chọn mô hình/hiệu chỉnh có kiểm soát. Nếu thay đổi cấu hình sau khi đã xem test, cần một tập đánh giá mới để kết luận về cải tiến.")
    r.heading("7. KẾT LUẬN")
    r.para("Đồ án đã hoàn thành quy trình kiểm tra dữ liệu, EDA trên train, tiền xử lý trong Pipeline, so sánh năm mô hình, chọn ngưỡng bằng OOF và đánh giá test. Random Forest là cấu hình tốt nhất trong so sánh validation ban đầu, đạt AP test 0,3542 và ROC-AUC 0,7610. Tại ngưỡng 0,209649, mô hình phát hiện 223/382 phiên mua, tương ứng Recall 58,38%, với 513 báo nhầm và Precision 30,30%.")
    r.para("Các kiểm tra bổ sung giữ nguyên thứ hạng Random Forest so với Logistic Regression và chưa cho thấy grid tinh chỉnh hay calibration sigmoid cải thiện mục tiêu đo tương ứng. Kết quả hỗ trợ kết luận rằng bộ biến hành vi chứa tín hiệu mua hàng trong đánh giá offline, đồng thời cho thấy chất lượng cảnh báo còn hạn chế. Mô hình hiện là sản phẩm nghiên cứu và minh họa cục bộ; cần dữ liệu đúng thời điểm và kiểm thử độc lập trước khi đánh giá ứng dụng thực tế.")
    r.heading("8. PHÂN CÔNG VÀ SẢN PHẨM")
    r.table("Phạm vi phụ trách theo hồ sơ nhóm", ["Thành viên", "Công việc phụ trách"], [["Nguyễn Duy Thuận\n25TX810025", "Chia/lưu dữ liệu; xây dựng pipeline; huấn luyện và so sánh mô hình; chọn ngưỡng; đánh giá test, phân tích lỗi và tổng hợp báo cáo kỹ thuật."], ["Đoàn Thị Mỹ Thiện\n25TX810023", "Đối chiếu nguồn, quy mô và phân bố dữ liệu; kiểm tra EDA; giải thích số trang và thời gian xem sản phẩm; chuẩn bị phần dữ liệu khi trình bày."], ["Phạm Văn Bình\n25TX610001", "Đối chiếu kết quả test và confusion matrix; giải thích phát hiện đúng, bỏ sót và báo nhầm; hỗ trợ diễn tập và chuẩn bị video theo kế hoạch."]], [4.6, 11.4])
    r.para("Các sản phẩm có trong dự án gồm sáu notebook thực nghiệm, CSV và split cố định, bảng điểm validation, báo cáo ở dạng notebook/HTML, slide PowerPoint và demo Gradio cục bộ. Phân công nêu trên dẫn theo hồ sơ dự án; tình trạng thực hiện từng phần việc cá nhân, diễn tập hoặc video cần được thành viên xác nhận bằng minh chứng tương ứng.")
    r.references(page=True)
    r.heading("PHỤ LỤC A. ĐÁNH ĐỔI GIỮA HAI NGƯỠNG", page=True)
    r.para("Trên dự đoán OOF theo nhóm của Random Forest cố định, đặt mục tiêu minh họa Precision tối thiểu 40%, rồi chọn ngưỡng có Recall cao nhất thỏa điều kiện; khi đồng hạng lấy ngưỡng lớn nhất. Ngưỡng ban đầu vẫn giữ từ quy trình OOF phân tầng thông thường ở mục 3.4. Bảng dưới đo cả hai ngưỡng trên cùng OOF theo nhóm, không phải test.")
    r.table("Hai ngưỡng trên cùng OOF theo nhóm của train", ["Phương án", "Ngưỡng", "Precision", "Recall", "FP", "FN"], [["Ngưỡng ban đầu", "0,209649", "32,21%", "61,99%", "1.991", "580"], ["Ưu tiên Precision", "0,275864", "40,11%", "38,14%", "869", "944"]], [3.6, 2.8, 2.8, 2.8, 2.0, 2.0], numeric=(1, 2, 3, 4, 5))
    r.para("Ngưỡng cao hơn giảm 1.122 báo nhầm nhưng bỏ sót thêm 364 phiên mua. Precision 40,11% được đo trên chính OOF dùng để chọn ngưỡng, vì vậy không bảo đảm đạt mức này trên dữ liệu mới. Không dùng phương án minh họa này để thay đổi kết quả test đã chốt.")
    r.heading("PHỤ LỤC B. MINH CHỨNG VÀ TÁI LẬP")
    r.table("Bản đồ sản phẩm thực nghiệm", ["Tệp/thư mục", "Nội dung đối chiếu"], [["data/", "CSV gốc, mô tả biến và split_indices.json."], ["notebooks/01_eda.ipynb", "Kiểm tra dữ liệu, chia tập và EDA trên train."], ["notebooks/02_training.ipynb", "Pipeline, 5-fold CV và so sánh năm mô hình."], ["reports/validation_scores.csv", "AP từng fold, trung bình, độ lệch chuẩn và tham số."], ["notebooks/03_evaluation.ipynb", "OOF chọn ngưỡng, kết quả test và ví dụ lỗi."], ["notebooks/04_robustness.ipynb", "Grouped CV, hai ngưỡng và nested CV."], ["notebooks/05_learning_curve.ipynb", "Learning curve theo nhóm."], ["notebooks/06_model_review.ipynb", "Bộ biến, boosting, calibration và bootstrap test."], ["project_model.py; demo.py", "Pipeline dùng chung và demo Gradio trên localhost."]], [7.3, 8.7])
    r.para("Mở thư mục gốc dự án trong VS Code, tạo môi trường Python riêng và cài thư viện từ requirements.txt; chọn đúng kernel của môi trường. Chạy Run All lần lượt notebook 01 → 02 → 03 → 04 → 05 → 06. Giữ nguyên CSV, thứ tự dòng và split_indices.json. Đối chiếu quy mô tập dữ liệu, AP validation và confusion matrix test với các bảng trong báo cáo.")
    r.para("README ghi môi trường đã dùng là Python 3.15.2 và requirements.txt khóa phiên bản thư viện; đây là thông tin cấu hình trong hồ sơ, chưa được kiểm chứng bằng một lượt cài và huấn luyện mới trong lần biên tập báo cáo. Thời gian thực thi phụ thuộc máy; hướng dẫn lệnh Windows/macOS nằm trong README và file giải thích đi kèm.")
    r.para("Demo: chạy Python của môi trường với demo.py, mở http://127.0.0.1:7860, chọn một phiên mẫu rồi nhấn Submit. Mô hình được fit lại trên train khi khởi động; đầu ra gồm điểm gốc và nhãn theo ngưỡng cố định. Demo là minh họa offline bằng giá trị đầu vào theo phiên, chưa kết nối website bán hàng thực tế.")
    r.note("Nguồn số liệu: CSV, bảng validation và output notebook đã lưu trong repository. Lần biên tập này kiểm tra trực tiếp CSV/hash/split, tính lại thống kê bảng validation và các chỉ số suy từ confusion matrix; không huấn luyện lại mô hình.")
    r.fill_toc()
    r.save("Bao_cao_cuoi_ky.docx")


def cache_page_refs(pdf_directory):
    """Cache PAGEREF results after rendering; requires optional PyMuPDF.

    Only field display values change. Word can recalculate the fields after edits.
    Example: python scripts/build_reports.py --cache-pages /tmp/rendered-reports
    """
    import re
    from zipfile import ZipFile, ZIP_DEFLATED
    from lxml import etree
    import pymupdf

    name = "Bao_cao_cuoi_ky"
    pdf = pymupdf.open(Path(pdf_directory) / (name + ".pdf"))
    pages = {title: page for level, title, page in pdf.get_toc() if level == 1}
    path = ROOT / "submission" / (name + ".docx")
    with ZipFile(path) as archive:
        files = {item: archive.read(item) for item in archive.namelist()}
    root = etree.fromstring(files["word/document.xml"])
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    bookmarks = {}
    for p in root.findall(".//w:body/w:p", ns):
        title = "".join(p.xpath(".//w:t/text()", namespaces=ns))
        for node in p.findall("w:bookmarkStart", ns):
            if node.get(qn("w:name"), "").startswith("section"):
                bookmarks[node.get(qn("w:name"))] = title
    changed = 0
    for p in root.findall(".//w:body/w:p", ns):
        for instruction in p.findall(".//w:instrText", ns):
            match = re.search(r"PAGEREF\s+(\w+)", instruction.text or "")
            if not match:
                continue
            title = bookmarks[match[1]]
            assert title in pages, title
            # Instructions and separators occupy the same run; the cached text
            # is in the following run, immediately before fldCharType=end.
            run = instruction.getparent().getnext()
            while run is not None:
                text = run.find("w:t", ns)
                if text is None and not len(run):
                    text = etree.SubElement(run, qn("w:t"))
                if text is not None:
                    text.text = str(pages[title])
                    changed += 1
                    break
                run = run.getnext()
    assert changed == 12, changed
    files["word/document.xml"] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        for item, content in files.items():
            archive.writestr(item, content)
    print(f"Cached {changed} table-of-contents page references from the rendered PDF.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-pages", type=Path, help="Read page references from a rendered PDF directory; do not rebuild reports.")
    args = parser.parse_args()
    if args.cache_pages:
        cache_page_refs(args.cache_pages)
    else:
        rows, train, scores = evidence()
        figures(rows, train)
        milestone(scores)
        final_report(scores)
        print("Built and checked both reports; no models were retrained. Render once, then cache page references with --cache-pages.")
