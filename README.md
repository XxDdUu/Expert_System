# Hệ Chuyên Gia Chẩn Đoán Sự Cố Xe Máy (Đề tài 9) — Module Uncertainty Math & Backward Inference

Repository lưu trữ phần mã nguồn, cơ sở tri thức và bộ kiểm thử của **Thành viên 3** (**Uncertainty Math & Backward Inference Lead**) cho **Đề tài 9: Hệ chuyên gia Chẩn đoán Sự cố Xe máy** (cụm **Điện & Khởi động**).

Toàn bộ mã nguồn chỉ sử dụng **Python 3.10+** và thư viện chuẩn (không phụ thuộc thư viện ngoài), sẵn sàng tích hợp trực tiếp vào hệ thống tổng của Nhóm trưởng.

---

## 1. Cấu trúc tệp tin

| Tệp | Mô tả |
| --- | --- |
| `cf_engine.py` | Thư viện tính toán hệ số chắc chắn **Stanford CF (MYCIN)** với 6 hàm chuẩn. |
| `backward_engine.py` | Bộ **suy diễn lùi (DFS)** tìm danh sách triệu chứng gốc còn thiếu để hỏi ngược người dùng, có cơ chế chống vòng lặp vô hạn. |
| `symptoms_electric_start.json` | Từ điển **26 triệu chứng** cụm Điện (`15`) & Khởi động (`11`) theo chuẩn OAV (`object.attribute=value`), UTF-8. |
| `kb_electric_start.json` | Tập **24 luật chẩn đoán** (`R3_01` – `R3_24`), gồm **5 luật tầng 1** sinh kết luận trung gian, **9 luật 2 tầng** (`R3_07` – `R3_15`) và **2 luật cảnh báo khẩn cấp** (`R3_16`, `R3_17`). |
| `beta_tests.json` | **10 kịch bản kiểm thử** (`BETA_01` – `BETA_10`) cho trường hợp thiếu dữ liệu, CF thấp, nhiễu chéo và triệu chứng mâu thuẫn. |
| `test_engines.py` | Bộ **13 unit & integration tests** kiểm chứng `cf_engine.py`, `backward_engine.py`, Bài tập 1 & 2 Chương 4 và 3 file JSON. |

---

## 2. Đặc tả kỹ thuật các module

### A. `cf_engine.py` — Thư viện Stanford CF (MYCIN)

Cài đặt đầy đủ 6 hàm bắt buộc:

- `cf_and(cf_values: list[float]) -> float`: Trả về `min(cf_values)` (`0.0` nếu rỗng).
- `cf_or(cf_values: list[float]) -> float`: Trả về `max(cf_values)` (`0.0` nếu rỗng).
- `cf_not(cf_value: float) -> float`: Trả về `-cf_value`.
- `propagate_cf(cf_premise: float, cf_rule: float) -> float`:
  - Nếu `cf_premise > 0`: trả về `round(cf_premise * cf_rule, 4)`.
  - Nếu `cf_premise <= 0`: trả về `0.0` (luật không kích hoạt).
- `combine_cf(cf1: float, cf2: float) -> float`: Kết hợp 2 bằng chứng cùng kết luận theo công thức MYCIN (làm tròn 4 chữ số thập phân):
  - Cùng dương (`cf1 > 0` và `cf2 > 0`): `cf1 + cf2 - cf1 * cf2`
  - Cùng âm (`cf1 < 0` và `cf2 < 0`): `cf1 + cf2 + cf1 * cf2`
  - Trái dấu hoặc bằng `0`: `(cf1 + cf2) / (1 - min(|cf1|, |cf2|))` (trả về `0.0` nếu mẫu số bằng `0`).
- `is_converged(old_cf: float, new_cf: float, iteration: int, max_iter: int = 3, eps: float = 0.01) -> bool`: Trả về `True` khi `abs(new_cf - old_cf) < eps` hoặc `iteration >= max_iter`.

### B. `backward_engine.py` — Bộ suy diễn lùi (DFS)

```python
get_missing_questions(
    goal: str,
    known_facts: dict[str, float],
    rules: list[dict],
    vehicle_type: str,
) -> list[str]
```

- Lọc các luật có `vehicle_type` phù hợp (`"xe_so"`, `"xe_tay_ga"`) và `rule["then"] == goal`.
- Duyệt các điều kiện trong `if_all` và `if_any`:
  - Bỏ qua điều kiện đã có trong `known_facts`.
  - Nếu điều kiện là kết luận trung gian (`then` của luật khác), đệ quy tìm triệu chứng gốc kèm tập `visited` để tránh `RecursionError` khi có chu trình (`A -> B -> A`).
  - Nếu là triệu chứng gốc chưa biết, thêm vào danh sách kết quả (giữ nguyên thứ tự DFS và loại bỏ trùng lặp).

---

## 3. Quy ước dữ liệu OAV & Tri thức (`*.json`)

- **Định dạng khóa:** `"object.attribute=value"` không dấu, mã hóa UTF-8.
- **Phân vùng Object của Thành viên 3:** `khoi_dong`, `dien`, `ket_luan_trung_gian`, `nguyen_nhan`.
- **Mã luật (`rule_id`):** Bắt đầu bằng tiền tố `R3_` (`R3_01` đến `R3_24`).
- **Mức độ khẩn cấp (`urgency`):** `"khan_cap"`, `"cao"`, `"trung_binh"`, `"thap"`.
- **Luật kết hợp:** Dùng `if_all` cho `AND` (`if_any = []`) hoặc `if_any` cho `OR` (`if_all = []`).

---

## 4. Hướng dẫn chạy kiểm thử

Yêu cầu: **Python 3.10+** (không cần cài thêm package).

```bash
python3 test_engines.py
```

Hoặc sử dụng `unittest`:

```bash
python3 -m unittest test_engines.py
```

### Nội dung kiểm chứng

- **6 hàm nguyên thủy** của `cf_engine.py` và các trường hợp biên (`[]`, `cf_premise <= 0`, `CF = ±1.0`).
- **Bài tập 1 Chương 4 (Slide 77):** Xác nhận `bi_nhiem_trung = 0.62`, `bi_chan_thuong = 0.56`, `qua_moi = 0.504`, `bi_gay = 0.08`.
- **Bài tập 2 Chương 4 (Slide 78):** Xác nhận `viem = 0.24`, `nhiem_trung = 0.5512`, `met_moi = 0.6653`, vòng lặp hội tụ `suy_nhuoc = 0.326` và `van_dong_kem = 0.4141` sau 3 vòng, xung đột `chan_thuong` với `NOT chan_thuong` cho `0.1546`, `gay = 0.0928`.
- **Suy diễn lùi DFS:** Truy ngược luật 2 tầng và đồ thị có vòng lặp `A -> B -> A` không lỗi `RecursionError`.
- **Toàn vẹn dữ liệu & Beta Test:** Kiểm tra schema OAV cho cả 3 file JSON và mô phỏng suy diễn tiến/lùi trên toàn bộ **10/10 kịch bản** trong `beta_tests.json`.
