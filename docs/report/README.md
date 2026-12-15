# Tài liệu Báo cáo & Slide Thuyết trình — Hệ Chuyên Gia Chẩn Đoán Sự Cố Xe Máy (Đề tài 9)

Thư mục này chứa bộ sản phẩm tài liệu học thuật và trình chiếu bảo vệ đồ án được tổng hợp trực tiếp từ mã nguồn, cơ sở tri thức JSON và kết quả thực nghiệm thực tế của dự án.

---

## 1. Cấu trúc tệp tin

| Tệp / Thư mục | Mô tả |
| --- | --- |
| `report.docx` | Báo cáo đồ án đầy đủ định dạng Microsoft Word (Trang bìa, Mục lục tự động, Danh mục Hình/Bảng, 6 Chương kỹ thuật + Tài liệu tham khảo, code có syntax highlighting). |
| `report.pdf` | Bản xuất PDF từ `report.docx` sẵn sàng in ấn hoặc nộp bài. |
| `presentation.pptx` | Bộ 16 slide PowerPoint tỷ lệ 16:9 (phong cách Technology / AI / Engineering) kèm **Speaker Notes** hướng dẫn thuyết trình cho từng slide. |
| `assets/` | Bộ 7 sơ đồ kiến trúc, Use Case, biểu diễn OAV, luồng suy diễn, minh họa `BETA_01`, biểu đồ kiểm thử 25 ca và tổng quan giao diện Streamlit (độ phân giải 300 DPI). |

---

## 2. Danh sách hình ảnh & sơ đồ trong `assets/`

1. `01_use_case_diagram.png` — Biểu đồ Use Case (6 Use Cases cho Người dùng/Thợ sửa xe & Kỹ sư tri thức).
2. `02_system_architecture.png` — Kiến trúc phân tầng 3 lớp (`data/`, `engine/`, `app.py` & `tests/`).
3. `03_knowledge_representation.png` — Chuẩn OAV (`object.attribute=value`), phân vùng TV2/TV3 và chuỗi 2 tầng.
4. `04_inference_workflow.png` — Luồng khép kín Forward Chaining (3-tier + CF) kết hợp Backward Chaining (DFS).
5. `05_beta01_walkthrough.png` — Minh họa định lượng kịch bản `BETA_01` (`CF: 0.3000 → 0.7075` sau 2 câu hỏi DFS).
6. `06_evaluation_charts.png` — Phân bổ 62 triệu chứng theo 6 phân vùng và biểu đồ CF Top-1 trên 25 ca α/β-test.
7. `07_ui_wireframe_overview.png` — Tổng quan cấu trúc 3 Tab tích hợp của ứng dụng web `app.py`.

---

## 3. Thông tin cần điền bổ sung trước khi nộp bản cuối

Theo nguyên tắc không tự bịa đặt dữ liệu chưa được cung cấp, các mục sau trên **Trang bìa** của `report.docx` và **Slide 1** của `presentation.pptx` được đánh dấu `[Bổ sung: ...]`:

- **Tên Trường Đại học / Tên Khoa – Bộ môn**
- **Họ và tên Giảng viên hướng dẫn**

Thông tin nhóm sinh viên đã được điền đầy đủ:
- Trần Quang Duy — MSSV: `24AI014`
- Nguyễn Văn Hữu — MSSV: `24AI022`
- Lê Hồng Phong — MSSV: `24AI042`

---

## 4. Hướng dẫn chỉnh sửa & xuất lại

### Chỉnh sửa Báo cáo (`report.docx` → `report.pdf`)
1. Mở `docs/report/report.docx` bằng **Microsoft Word** hoặc **LibreOffice Writer**.
2. Điền tên Trường/Khoa và Giảng viên hướng dẫn tại Trang bìa.
3. Nhấn chuột phải vào vùng **Mục lục** (Trang 2) → chọn **Update Field → Update entire table** để cập nhật số trang tự động sau khi chỉnh sửa.
4. Xuất lại PDF (`File → Export as PDF` hoặc chạy lệnh):
   ```bash
   libreoffice --headless --convert-to pdf --outdir docs/report docs/report/report.docx
   ```

### Chỉnh sửa & Trình chiếu Slide (`presentation.pptx`)
1. Mở `docs/report/presentation.pptx` bằng **Microsoft PowerPoint**, **LibreOffice Impress** hoặc **Google Slides**.
2. Cập nhật Trường/Khoa và Giảng viên hướng dẫn ở Slide 1.
3. Bật chế độ **Presenter View** để đọc **Speaker Notes** đi kèm ở tất cả 16 slide.

### Chạy lại kiểm chứng số liệu từ mã nguồn dự án
```bash
python3 engine/kb_validator.py
python3 tests/evaluate_tests.py
python3 -m unittest -v tests/test_engines.py
```
