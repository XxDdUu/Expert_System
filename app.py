"""Streamlit Web Application for Motorcycle Diagnostic Expert System (Topic 9).

Integrates all components across the team:
- `engine.kb_loader`: load/merge symptoms & rules, append live rules to JSON
- `engine.forward_engine`: 3-tier conflict resolution + Stanford CF forward chaining
- `engine.backward_engine`: DFS backward chaining for missing symptoms
- `engine.kb_validator`: schema, OAV reference & cycle validation
- `tests.evaluate_tests`: 25 Alpha + Beta test suite evaluation

Run with: `streamlit run app.py` (or directly via Python Run button).
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import unicodedata

BASE_DIR = Path(__file__).resolve().parent

try:
    import streamlit as st
    import streamlit.runtime as st_runtime
except ModuleNotFoundError:
    if __name__ == "__main__":
        for candidate in (
            BASE_DIR / ".venv" / "bin" / "streamlit",
            BASE_DIR / ".venv" / "Scripts" / "streamlit.exe",
        ):
            if candidate.is_file():
                os.execv(
                    str(candidate),
                    [str(candidate), "run", str(Path(__file__).resolve()), *sys.argv[1:]],
                )
    raise

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from engine.backward_engine import get_missing_questions
from engine.forward_engine import run_forward_chaining
from engine.kb_loader import append_rule, load_rules, load_symptoms, load_test_cases
from engine.kb_validator import validate_kb
from tests.evaluate_tests import evaluate_all_tests

DATA_DIR = BASE_DIR / "data"
RULE_FILES = [
    str(DATA_DIR / "kb_engine_fuel.json"),
    str(DATA_DIR / "kb_electric_start.json"),
]
SYMPTOM_FILES = [
    str(DATA_DIR / "symptoms_engine_fuel.json"),
    str(DATA_DIR / "symptoms_electric_start.json"),
]
ALPHA_TEST_FILE = str(DATA_DIR / "alpha_tests.json")
BETA_TEST_FILE = str(DATA_DIR / "beta_tests.json")

CATEGORY_ORDER = [
    "an_toan",
    "khoi_dong",
    "dien",
    "dong_co",
    "nhien_lieu",
    "truyen_dong",
]
CATEGORY_LABELS = {
    "an_toan": "An toàn (Khẩn cấp)",
    "khoi_dong": "Khởi động",
    "dien": "Điện & Đánh lửa",
    "dong_co": "Động cơ",
    "nhien_lieu": "Nhiên liệu",
    "truyen_dong": "Truyền động",
}
VEHICLE_LABELS = {
    "xe_tay_ga": "Xe tay ga — Nồi CVT, dây curoa, Smartkey, chân chống điện",
    "xe_so": "Xe số / Côn tay — Sên tải, lá bố nồi, hộp số, cần đạp chân",
}
VEHICLE_SHORT = {
    "xe_tay_ga": "Xe tay ga",
    "xe_so": "Xe số",
}
URGENCY_LABELS = {
    "khan_cap": "Khẩn cấp",
    "cao": "Cao",
    "trung_binh": "Trung bình",
    "thap": "Thấp",
}
CF_PRESETS = {
    "Chắc chắn (1.0)": 1.0,
    "Khá rõ (0.7)": 0.7,
    "Nghi ngờ (0.4)": 0.4,
    "Không có (-0.8)": -0.8,
}


def load_kb_bundle() -> tuple[dict[str, dict], list[dict], list[dict]]:
    """Load merged symptoms, rules, and Alpha/Beta benchmark cases."""
    symptoms = load_symptoms(SYMPTOM_FILES)
    rules = load_rules(RULE_FILES)
    test_cases = load_test_cases([ALPHA_TEST_FILE, BETA_TEST_FILE])
    return symptoms, rules, test_cases


def _build_target_labels(rules: list[dict]) -> dict[str, str]:
    """Map internal conclusion keys (`nguyen_nhan.*`, `ket_luan_trung_gian.*`) to Vietnamese names."""
    labels: dict[str, str] = {}
    for rule in rules:
        target = rule.get("then", "")
        name = rule.get("diagnosis_name", "")
        if target and name and target not in labels:
            labels[target] = name
    return labels


def _humanize_fact(
    key: str,
    symptoms: dict[str, dict],
    target_labels: dict[str, str],
) -> str:
    """Convert an internal OAV key to clean Vietnamese text."""
    if key in symptoms:
        return symptoms[key].get("question", key)
    if key in target_labels:
        return target_labels[key]
    return key


def _normalize_vi(text: str) -> str:
    """Lowercase and strip Vietnamese diacritics for forgiving search matching."""
    text = text.replace("đ", "d").replace("Đ", "d").lower()
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _matches_search(query: str, text: str) -> bool:
    """Return True if all whitespace-separated tokens in query appear in text."""
    tokens = _normalize_vi(query).split()
    if not tokens:
        return True
    haystack = _normalize_vi(text)
    return all(tok in haystack for tok in tokens)


def _cf_level_text(cf_val: float) -> str:
    """Describe numeric CF in plain Vietnamese."""
    if cf_val >= 0.85:
        return "Chắc chắn"
    if cf_val >= 0.6:
        return "Khá rõ"
    if cf_val > 0.0:
        return "Nghi ngờ"
    if cf_val == 0.0:
        return "Chưa rõ"
    return "Không có"


def _init_session_state(symptoms: dict[str, dict]) -> None:
    """Initialize Streamlit session state defaults safely."""
    if "vehicle_type" not in st.session_state:
        st.session_state.vehicle_type = "xe_tay_ga"
    if "selected_facts" not in st.session_state:
        st.session_state.selected_facts = {}
    if "diagnosis_result" not in st.session_state:
        st.session_state.diagnosis_result = None
    if "show_backward" not in st.session_state:
        st.session_state.show_backward = False
    if "kb_errors" not in st.session_state:
        st.session_state.kb_errors = validate_kb(RULE_FILES, SYMPTOM_FILES)
    if "eval_summary" not in st.session_state:
        st.session_state.eval_summary = None
    if "loaded_case_notice" not in st.session_state:
        st.session_state.loaded_case_notice = None
    if "kb_add_notice" not in st.session_state:
        st.session_state.kb_add_notice = None
    if "pending_widget_sync" not in st.session_state:
        st.session_state.pending_widget_sync = False

    if st.session_state.pending_widget_sync:
        for code in symptoms:
            st.session_state[f"chk_{code}"] = code in st.session_state.selected_facts
            st.session_state[f"cf_{code}"] = float(
                st.session_state.selected_facts.get(code, 1.0)
            )
            st.session_state.pop(f"bw_{code}", None)
        st.session_state.pending_widget_sync = False
        return

    for code in symptoms:
        chk_key = f"chk_{code}"
        cf_key = f"cf_{code}"
        if chk_key not in st.session_state:
            st.session_state[chk_key] = code in st.session_state.selected_facts
        if cf_key not in st.session_state:
            st.session_state[cf_key] = float(
                st.session_state.selected_facts.get(code, 1.0)
            )


def _apply_facts_to_state(
    vehicle_type: str,
    facts: dict[str, float],
    rules: list[dict],
    notice: str | None = None,
) -> None:
    """Queue widget state sync for the next rerun and update diagnosis state."""
    st.session_state.vehicle_type = vehicle_type
    st.session_state.selected_facts = {k: float(v) for k, v in facts.items()}
    st.session_state.diagnosis_result = (
        run_forward_chaining(vehicle_type, st.session_state.selected_facts, rules)
        if st.session_state.selected_facts
        else None
    )
    st.session_state.show_backward = False
    st.session_state.loaded_case_notice = notice
    st.session_state.pending_widget_sync = True


def _sync_symptom_widgets(symptoms: dict[str, dict], vehicle_type: str) -> None:
    """Read symptom checkbox/slider states into `st.session_state.selected_facts`."""
    updated: dict[str, float] = {}
    for code, meta in symptoms.items():
        if vehicle_type not in meta.get("vehicle_type", []):
            continue
        if st.session_state.get(f"chk_{code}", False):
            updated[code] = float(st.session_state.get(f"cf_{code}", 1.0))
    st.session_state.selected_facts = updated


def _suggest_partial_goals(
    vehicle_type: str,
    known_facts: dict[str, float],
    rules: list[dict],
) -> list[str]:
    """Suggest missing symptoms when no complete diagnosis fired yet."""
    positive_facts = {k for k, v in known_facts.items() if v > 0}
    if not positive_facts:
        return []
    candidates: list[tuple[int, str]] = []
    for rule in rules:
        if vehicle_type not in rule.get("vehicle_type", []):
            continue
        conds = list(rule.get("if_all") or []) + list(rule.get("if_any") or [])
        overlap = sum(1 for c in conds if c in positive_facts)
        if overlap > 0:
            candidates.append((overlap, rule["then"]))
    candidates.sort(key=lambda pair: -pair[0])

    missing: list[str] = []
    seen: set[str] = set()
    for _, goal in candidates[:5]:
        for key in get_missing_questions(goal, known_facts, rules, vehicle_type):
            if key not in seen:
                seen.add(key)
                missing.append(key)
            if len(missing) >= 6:
                return missing
    return missing


def _render_diagnosis_tab(
    symptoms: dict[str, dict],
    rules: list[dict],
    test_cases: list[dict],
    target_labels: dict[str, str],
) -> None:
    """Render Tab 1: Forward Chaining, Backward Chaining, and Explanation Trace."""
    if st.session_state.loaded_case_notice:
        st.info(st.session_state.loaded_case_notice)

    col_left, col_right = st.columns([1.08, 1.0], gap="large")

    with col_left:
        st.subheader("1. Chọn dòng xe và triệu chứng")

        vtype_options = ["xe_tay_ga", "xe_so"]
        selected_vtype = st.radio(
            "Dòng xe",
            options=vtype_options,
            index=vtype_options.index(st.session_state.vehicle_type),
            format_func=lambda v: VEHICLE_LABELS[v],
        )
        if selected_vtype != st.session_state.vehicle_type:
            compatible = {
                k: v
                for k, v in st.session_state.selected_facts.items()
                if selected_vtype in symptoms.get(k, {}).get("vehicle_type", [])
            }
            _apply_facts_to_state(selected_vtype, compatible, rules)
            st.rerun()

        st.caption("Triệu chứng gợi ý:")
        demo_cols = st.columns(4)
        case_map = {c["case_id"]: c for c in test_cases}
        if demo_cols[0].button("Rung đầu", width="stretch"):
            c = case_map["ALPHA_01"]
            _apply_facts_to_state(
                c["vehicle_type"],
                c["facts"],
                rules,
                f"Đã nạp kịch bản mẫu {c['case_id']}: {c['description']}",
            )
            st.rerun()
        if demo_cols[1].button("Thiếu dữ liệu", width="stretch"):
            c = case_map["BETA_01"]
            _apply_facts_to_state(
                c["vehicle_type"],
                c["facts"],
                rules,
                f"Đã nạp kịch bản mẫu {c['case_id']}: {c['description']}",
            )
            st.rerun()
        if demo_cols[2].button("Khẩn cấp", width="stretch"):
            c = case_map["ALPHA_12"]
            _apply_facts_to_state(
                c["vehicle_type"],
                c["facts"],
                rules,
                f"Đã nạp kịch bản mẫu {c['case_id']}: {c['description']}",
            )
            st.rerun()
        if demo_cols[3].button("Xóa hết", width="stretch"):
            _apply_facts_to_state(st.session_state.vehicle_type, {}, rules)
            st.rerun()

        search_col, cat_col = st.columns([1.35, 1.0])
        search_text = search_col.text_input(
            "Tìm nhanh triệu chứng",
            placeholder="Ví dụ: rung đầu, hư phanh...",
            help="Hỗ trợ gõ có dấu hoặc không dấu; nhấn Enter hoặc click ra ngoài ô để lọc.",
        ).strip()
        cat_choices = ["all"] + CATEGORY_ORDER
        chosen_cat = cat_col.selectbox(
            "Nhóm triệu chứng",
            options=cat_choices,
            format_func=lambda c: "Tất cả nhóm" if c == "all" else CATEGORY_LABELS[c],
        )

        st.caption("Mức độ chắc chắn (CF): 1.0 (Chắc chắn) | 0.7 (Khá rõ) | 0.4 (Nghi ngờ) | -0.8 (Không có)")

        matched_categories = 0
        for cat in CATEGORY_ORDER:
            if chosen_cat != "all" and cat != chosen_cat:
                continue
            cat_items = [
                (code, meta)
                for code, meta in symptoms.items()
                if meta.get("category") == cat
                and selected_vtype in meta.get("vehicle_type", [])
                and _matches_search(
                    search_text,
                    f"{meta.get('question', '')} {CATEGORY_LABELS.get(cat, '')}",
                )
            ]
            if not cat_items:
                continue
            matched_categories += 1

            selected_in_cat = sum(
                1 for code, _ in cat_items if st.session_state.get(f"chk_{code}", False)
            )
            has_sel = selected_in_cat > 0
            expander_label = (
                f"{CATEGORY_LABELS[cat]} — đã chọn {selected_in_cat}/{len(cat_items)}"
                if has_sel
                else f"{CATEGORY_LABELS[cat]} ({len(cat_items)})"
            )
            with st.expander(expander_label, expanded=bool(search_text or has_sel)):
                for code, meta in cat_items:
                    checked = st.checkbox(
                        meta["question"],
                        key=f"chk_{code}",
                    )
                    if checked:
                        current_val = float(st.session_state.get(f"cf_{code}", 1.0))
                        st.slider(
                            f"Độ chắc chắn: {_cf_level_text(current_val)} ({current_val:.2f})",
                            min_value=-1.0,
                            max_value=1.0,
                            step=0.05,
                            key=f"cf_{code}",
                        )

        if matched_categories == 0:
            st.info(
                "Không tìm thấy triệu chứng nào khớp với từ khóa cho dòng xe đang chọn. "
                "Hãy thử từ khóa ngắn hơn hoặc chọn 'Tất cả nhóm'."
            )

        _sync_symptom_widgets(symptoms, selected_vtype)
        sel_facts = st.session_state.selected_facts

        if sel_facts:
            with st.expander(f"Triệu chứng đang chọn ({len(sel_facts)})", expanded=False):
                selected_rows = [
                    {
                        "Triệu chứng": symptoms[k]["question"] if k in symptoms else k,
                        "Mức độ": _cf_level_text(v),
                        "CF": round(v, 2),
                    }
                    for k, v in sel_facts.items()
                ]
                st.dataframe(
                    selected_rows,
                    width="stretch",
                    hide_index=True,
                    row_height=56,
                    column_config={
                        "Triệu chứng": st.column_config.TextColumn("Triệu chứng", width="large"),
                        "Mức độ": st.column_config.TextColumn("Mức độ", width="small"),
                        "CF": st.column_config.NumberColumn("CF", width="small", format="%.2f"),
                    },
                )

        if st.button(
            "Chẩn đoán (Forward Chaining)",
            type="primary",
            width="stretch",
        ):
            if not sel_facts:
                st.warning("Vui lòng chọn ít nhất 1 triệu chứng trước khi chẩn đoán.")
            else:
                st.session_state.diagnosis_result = run_forward_chaining(
                    vehicle_type=selected_vtype,
                    initial_facts=sel_facts,
                    rules=rules,
                )
                st.session_state.show_backward = False
                st.session_state.loaded_case_notice = None

    with col_right:
        st.subheader("2. Kết quả chẩn đoán")
        result = st.session_state.diagnosis_result
        if not result:
            st.info(
                "Chọn dòng xe và tick các triệu chứng ở cột bên trái (hoặc chọn kịch bản mẫu), "
                "sau đó nhấn Chẩn đoán."
            )
        else:
            if result["hard_alerts"]:
                for alert in result["hard_alerts"]:
                    st.error(
                        f"CẢNH BÁO AN TOÀN KHẨN CẤP ({alert['rule_id']})\n\n"
                        f"**{alert['diagnosis_name']}** — Độ tin cậy {alert['cf'] * 100:.1f}%\n\n"
                        f"**Xử lý ngay:** {alert['remedy']}"
                    )

            diagnoses = result["diagnoses"]

            # Summary metrics
            m1, m2, m3 = st.columns(3)
            if diagnoses:
                top = diagnoses[0]
                m1.metric("Số nguyên nhân", len(diagnoses))
                m2.metric("Độ chắc chắn", f"{top['cf'] * 100:.1f}%")
                m3.metric(
                    "Mức độ",
                    URGENCY_LABELS.get(top["urgency"], top["urgency"]),
                    f"{result['iterations']} vòng / {len(result['trace'])} luật",
                )
            else:
                m1.metric("Số nguyên nhân", 0)
                m2.metric("Độ chắc chắn", "0.0%")
                m3.metric("Luật kích hoạt", len(result["trace"]))

            if not diagnoses:
                st.warning(
                    "Chưa đủ triệu chứng để suy ra nguyên nhân cụ thể. "
                    "Hãy bấm Xác minh thêm bằng Suy diễn lùi bên dưới."
                )
            else:
                st.markdown("#### Top nguyên nhân khả dĩ nhất")
                for idx, diag in enumerate(diagnoses[:3], start=1):
                    cf_val = float(diag["cf"])
                    pct = max(0.0, min(1.0, cf_val))
                    urgency_txt = URGENCY_LABELS.get(diag["urgency"], diag["urgency"])
                    with st.container(border=True):
                        st.markdown(f"**#{idx}. {diag['diagnosis_name']}** — {urgency_txt}")
                        st.progress(
                            pct,
                            text=f"Độ chắc chắn: {cf_val * 100:.1f}% (CF = {cf_val:.4f})",
                        )
                        st.markdown(f"**Hướng dẫn xử lý:** {diag['remedy']}")

                if len(diagnoses) > 3:
                    with st.expander(f"Xem thêm {len(diagnoses) - 3} nguyên nhân khác"):
                        extra_rows = [
                            {
                                "Hạng": idx,
                                "Nguyên nhân": d["diagnosis_name"],
                                "Mức độ": URGENCY_LABELS.get(d["urgency"], d["urgency"]),
                                "CF": round(d["cf"], 4),
                            }
                            for idx, d in enumerate(diagnoses[3:], start=4)
                        ]
                        st.dataframe(
                            extra_rows,
                            width="stretch",
                            hide_index=True,
                            row_height=52,
                            column_config={
                                "Hạng": st.column_config.NumberColumn("Hạng", width="small", format="%d"),
                                "Nguyên nhân": st.column_config.TextColumn("Nguyên nhân", width="large"),
                                "Mức độ": st.column_config.TextColumn("Mức độ", width="small"),
                                "CF": st.column_config.NumberColumn("CF", width="small", format="%.4f"),
                            },
                        )

            if result["intermediate_facts"]:
                with st.expander(
                    f"Kết luận trung gian 2 tầng ({len(result['intermediate_facts'])})"
                ):
                    inter_rows = [
                        {
                            "Kết luận trung gian": inter["diagnosis_name"],
                            "Mức độ": URGENCY_LABELS.get(inter["urgency"], inter["urgency"]),
                            "CF": round(inter["cf"], 4),
                        }
                        for inter in result["intermediate_facts"]
                    ]
                    st.dataframe(
                        inter_rows,
                        width="stretch",
                        hide_index=True,
                        row_height=52,
                        column_config={
                            "Kết luận trung gian": st.column_config.TextColumn("Kết luận trung gian", width="large"),
                            "Mức độ": st.column_config.TextColumn("Mức độ", width="small"),
                            "CF": st.column_config.NumberColumn("CF", width="small", format="%.4f"),
                        },
                    )

            # Backward Chaining verification
            if st.button(
                "Xác minh thêm bằng Suy diễn lùi (Backward Chaining)",
                width="stretch",
            ):
                st.session_state.show_backward = True

            if st.session_state.show_backward:
                with st.container(border=True):
                    st.markdown("#### Suy diễn lùi — Kiểm tra triệu chứng còn thiếu")
                    if diagnoses:
                        target_goal = diagnoses[0]["code"]
                        target_label = diagnoses[0]["diagnosis_name"]
                        missing_keys = get_missing_questions(
                            goal=target_goal,
                            known_facts=st.session_state.selected_facts,
                            rules=rules,
                            vehicle_type=selected_vtype,
                        )
                        st.caption(f"Đang xác minh nguyên nhân: {target_label}")
                    else:
                        missing_keys = _suggest_partial_goals(
                            selected_vtype, st.session_state.selected_facts, rules
                        )
                        st.caption("Gợi ý các câu hỏi liên quan đến triệu chứng đã chọn:")

                    missing_keys = [k for k in missing_keys if k in symptoms]

                    if not missing_keys:
                        st.success(
                            "Tất cả triệu chứng liên quan đến nguyên nhân hàng đầu đã được cung cấp."
                        )
                    else:
                        with st.form("backward_questions_form"):
                            answers: dict[str, float] = {}
                            answer_options = [
                                "Chưa kiểm tra",
                                "Chắc chắn (1.0)",
                                "Khá rõ (0.7)",
                                "Nghi ngờ (0.4)",
                                "Không có (-0.8)",
                            ]
                            for q_key in missing_keys:
                                q_meta = symptoms[q_key]
                                choice = st.radio(
                                    q_meta["question"],
                                    options=answer_options,
                                    horizontal=True,
                                    key=f"bw_{q_key}",
                                )
                                if choice in CF_PRESETS:
                                    answers[q_key] = CF_PRESETS[choice]
                            submitted = st.form_submit_button(
                                "Cập nhật triệu chứng & Chẩn đoán lại",
                                type="primary",
                                width="stretch",
                            )
                            if submitted:
                                if not answers:
                                    st.warning("Hãy chọn mức độ cho ít nhất 1 câu hỏi ở trên.")
                                else:
                                    merged_facts = dict(st.session_state.selected_facts)
                                    merged_facts.update(answers)
                                    _apply_facts_to_state(
                                        selected_vtype,
                                        merged_facts,
                                        rules,
                                        notice=f"Đã bổ sung {len(answers)} câu trả lời từ Suy diễn lùi và cập nhật CF.",
                                    )
                                    st.rerun()

    # Full-width Explanation Trace below the 2 columns so no column gets clipped
    if result:
        with st.expander(
            f"Giải thích chuỗi suy luận — {len(result['trace'])} bước"
        ):
            if not result["trace"]:
                st.write("Chưa có luật nào được kích hoạt.")
            else:
                trace_rows = []
                for idx, step in enumerate(result["trace"], start=1):
                    cond_str = "\n\n".join(
                        f"• {_humanize_fact(k, symptoms, target_labels)} ({v})"
                        for k, v in step["matched_facts"].items()
                    )
                    old_txt = "—" if step["old_cf"] is None else f"{step['old_cf']:.4f}"
                    trace_rows.append(
                        {
                            "Bước": str(idx),
                            "Vòng": str(step["iteration"]),
                            "Mã luật": step["rule_id"],
                            "Logic": step["logic"],
                            "Điều kiện khớp": cond_str,
                            "Kết luận": step["diagnosis_name"],
                            "CF tiền đề": f"{step['cf_premise']:.4f}",
                            "CF luật": f"{step['cf_rule']:.2f}",
                            "CF suy ra": f"{step['cf_inferred']:.4f}",
                            "CF trước → sau": f"{old_txt} → {step['new_cf']:.4f}",
                            "Khẩn cấp": "Có" if step["hard_rule"] else "Không",
                        }
                    )
                st.table(trace_rows, width="stretch", hide_index=True)


def _render_kb_tab(
    symptoms: dict[str, dict],
    rules: list[dict],
    target_labels: dict[str, str],
) -> None:
    """Render Tab 2: Knowledge Base Viewer & Live JSON Rule Addition."""
    st.subheader("Quản lý Cơ sở Tri thức")

    if st.session_state.kb_add_notice:
        kind, msg = st.session_state.kb_add_notice
        if kind == "success":
            st.success(msg)
        else:
            st.warning(msg)
        st.session_state.kb_add_notice = None

    intermediate_targets = {
        r["then"] for r in rules if r["then"].startswith("ket_luan_trung_gian.")
    }
    r2_count = sum(1 for r in rules if r["rule_id"].startswith("R2_"))
    r3_count = sum(1 for r in rules if r["rule_id"].startswith("R3_"))
    hard_count = sum(1 for r in rules if r.get("hard_rule"))
    tier2_count = sum(
        1
        for r in rules
        if any(c in intermediate_targets for c in (r.get("if_all", []) + r.get("if_any", [])))
    )

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Tổng số luật", len(rules))
    m2.metric("Luật Động cơ & Nhiên liệu", r2_count)
    m3.metric("Luật Điện & Khởi động", r3_count)
    m4.metric("Luật 2 tầng", tier2_count)
    m5.metric("Luật khẩn cấp", hard_count)

    f1, f2, f3 = st.columns([1.1, 1.0, 1.4])
    source_filter = f1.selectbox(
        "Lọc nhóm luật",
        options=[
            "Tất cả",
            "Động cơ & Nhiên liệu (R2_)",
            "Điện & Khởi động (R3_)",
            "Luật mới thêm",
            "Luật khẩn cấp",
            "Tầng 1 (trung gian)",
            "2 tầng",
        ],
    )
    vtype_filter = f2.selectbox(
        "Lọc theo dòng xe",
        options=["Tất cả", "xe_tay_ga", "xe_so"],
        format_func=lambda v: "Tất cả" if v == "Tất cả" else VEHICLE_SHORT[v],
    )
    keyword = f3.text_input(
        "Tìm theo mã luật hoặc tên chẩn đoán",
        placeholder="VD: R2_01, bugi, ắc quy...",
    ).strip().lower()

    filtered_rules = []
    for r in rules:
        rid = r.get("rule_id", "")
        conds = list(r.get("if_all") or []) + list(r.get("if_any") or [])
        if source_filter == "Động cơ & Nhiên liệu (R2_)" and not rid.startswith("R2_"):
            continue
        if source_filter == "Điện & Khởi động (R3_)" and not rid.startswith("R3_"):
            continue
        if source_filter == "Luật mới thêm" and (rid.startswith("R2_") or rid.startswith("R3_")):
            continue
        if source_filter == "Luật khẩn cấp" and not r.get("hard_rule"):
            continue
        if source_filter == "Tầng 1 (trung gian)" and not r["then"].startswith("ket_luan_trung_gian."):
            continue
        if source_filter == "2 tầng" and not any(c in intermediate_targets for c in conds):
            continue
        if vtype_filter != "Tất cả" and vtype_filter not in r.get("vehicle_type", []):
            continue
        if keyword:
            human_conds = [_humanize_fact(c, symptoms, target_labels) for c in conds]
            blob = " ".join([rid, r.get("diagnosis_name", ""), *human_conds])
            if not _matches_search(keyword, blob):
                continue
        filtered_rules.append(r)

    table_rows = []
    for r in filtered_rules:
        logic = "AND" if r.get("if_all") else "OR"
        conds = r.get("if_all") or r.get("if_any") or []
        human_conds = "\n\n".join(
            f"• {_humanize_fact(c, symptoms, target_labels)}" for c in conds
        )
        vtype_txt = ", ".join(VEHICLE_SHORT.get(v, v) for v in r.get("vehicle_type", []))
        table_rows.append(
            {
                "Mã luật": r["rule_id"],
                "Dòng xe": vtype_txt,
                "Ưu tiên": str(r.get("priority", "")),
                "Khẩn cấp": "Có" if r.get("hard_rule") else "Không",
                "Logic": logic,
                "Điều kiện": human_conds,
                "Kết luận": r.get("diagnosis_name", ""),
                "CF": f"{float(r.get('cf_rule', 0.0)):.2f}",
                "Mức độ": URGENCY_LABELS.get(r.get("urgency", ""), r.get("urgency", "")),
            }
        )
    if not table_rows:
        st.info("Không có luật nào khớp với bộ lọc hiện tại.")
    else:
        st.table(
            table_rows,
            width="stretch",
            height=540,
            hide_index=True,
        )

    st.divider()
    st.subheader("Thêm luật mới trực tiếp vào JSON")
    st.caption(
        "Luật mới được ghi trực tiếp vào tệp JSON qua append_rule() và áp dụng ngay ở Tab Chẩn đoán."
    )

    all_condition_keys = sorted(list(symptoms.keys()) + list(intermediate_targets))
    with st.form("add_live_rule_form"):
        c1, c2, c3, c4 = st.columns([1.2, 1.0, 0.8, 0.8])
        target_file = c1.selectbox(
            "Tệp JSON đích",
            options=RULE_FILES,
            format_func=lambda p: Path(p).name,
        )
        new_rule_id = c2.text_input("Mã luật", placeholder="VD: R_DEMO_01")
        new_priority = c3.number_input("Ưu tiên", min_value=1, max_value=5, value=2, step=1)
        new_hard_rule = c4.checkbox("Luật khẩn cấp")

        v_col, l_col, u_col, cf_col = st.columns([1.2, 1.0, 1.0, 1.0])
        new_vtypes = v_col.multiselect(
            "Dòng xe áp dụng",
            options=["xe_tay_ga", "xe_so"],
            default=["xe_tay_ga", "xe_so"],
            format_func=lambda v: VEHICLE_SHORT[v],
        )
        logic_type = l_col.radio("Toán tử điều kiện", options=["if_all (AND)", "if_any (OR)"])
        new_urgency = u_col.selectbox(
            "Mức độ",
            options=["thap", "trung_binh", "cao", "khan_cap"],
            index=1,
            format_func=lambda u: URGENCY_LABELS[u],
        )
        new_cf_rule = cf_col.slider("Độ chắc chắn luật (CF)", 0.05, 1.0, 0.85, 0.05)

        selected_conds = st.multiselect(
            "Chọn điều kiện từ từ điển triệu chứng / kết luận trung gian",
            options=all_condition_keys,
            format_func=lambda k: (
                symptoms[k]["question"]
                if k in symptoms
                else f"[Trung gian] {target_labels.get(k, k)}"
            ),
        )
        new_then = st.text_input(
            "Mã kết luận nội bộ (chuẩn OAV)",
            placeholder="VD: nguyen_nhan.dong_co=loi_demo_moi",
        )
        new_diag_name = st.text_input(
            "Tên chẩn đoán",
            placeholder="VD: Hỏng cảm biến nhiệt độ nước làm mát",
        )
        new_remedy = st.text_area(
            "Khuyến nghị xử lý",
            placeholder="VD: Kiểm tra giắc cắm và thay cảm biến nếu sai điện trở.",
        )

        submit_rule = st.form_submit_button("Lưu luật mới vào JSON", type="primary")
        if submit_rule:
            all_conds = list(dict.fromkeys(selected_conds))

            validation_msgs: list[str] = []
            if not new_rule_id.strip():
                validation_msgs.append("Thiếu mã luật.")
            if not new_vtypes:
                validation_msgs.append("Phải chọn ít nhất 1 dòng xe.")
            if not all_conds:
                validation_msgs.append("Phải chọn ít nhất 1 điều kiện.")
            if not new_then.strip():
                validation_msgs.append("Thiếu mã kết luận.")
            if not new_diag_name.strip():
                validation_msgs.append("Thiếu tên chẩn đoán.")
            if not new_remedy.strip():
                validation_msgs.append("Thiếu khuyến nghị xử lý.")

            effective_priority = 1 if new_hard_rule else int(new_priority)
            effective_urgency = "khan_cap" if new_hard_rule else new_urgency

            if validation_msgs:
                st.error("Không thể lưu luật:\n- " + "\n- ".join(validation_msgs))
            else:
                candidate_rule = {
                    "rule_id": new_rule_id.strip(),
                    "vehicle_type": new_vtypes,
                    "priority": effective_priority,
                    "hard_rule": bool(new_hard_rule),
                    "if_all": all_conds if logic_type.startswith("if_all") else [],
                    "if_any": all_conds if logic_type.startswith("if_any") else [],
                    "then": new_then.strip(),
                    "cf_rule": round(float(new_cf_rule), 4),
                    "diagnosis_name": new_diag_name.strip(),
                    "remedy": new_remedy.strip(),
                    "urgency": effective_urgency,
                }
                try:
                    append_rule(target_file, candidate_rule)
                    kb_errs = validate_kb(RULE_FILES, SYMPTOM_FILES)
                    st.session_state.kb_errors = kb_errs
                    st.session_state.eval_summary = None
                    if kb_errs:
                        st.session_state.kb_add_notice = (
                            "warning",
                            f"Đã thêm luật {candidate_rule['rule_id']} vào {Path(target_file).name}, "
                            f"nhưng kiểm chuẩn cảnh báo {len(kb_errs)} lỗi: {kb_errs[0]}",
                        )
                    else:
                        st.session_state.kb_add_notice = (
                            "success",
                            f"Đã thêm thành công luật {candidate_rule['rule_id']} vào "
                            f"{Path(target_file).name} (kiểm chuẩn: 0 lỗi). Hãy quay lại Tab Chẩn đoán để thử.",
                        )
                    st.rerun()
                except Exception as exc:
                    st.error(f"Lỗi khi lưu luật: {exc}")


def _render_validation_tab(rules: list[dict], target_labels: dict[str, str]) -> None:
    """Render Tab 3: KB Validator + 25 Alpha/Beta Evaluation Suite."""
    st.subheader("Kiểm định cơ sở tri thức và 25 ca kiểm thử")

    col_val, col_eval = st.columns([1.0, 1.0])
    if col_val.button("Kiểm chuẩn cơ sở tri thức", width="stretch"):
        st.session_state.kb_errors = validate_kb(RULE_FILES, SYMPTOM_FILES)
    if col_eval.button("Chạy lại 25 ca α/β-test", type="primary", width="stretch"):
        st.session_state.eval_summary = evaluate_all_tests(
            rule_files=RULE_FILES,
            alpha_file=ALPHA_TEST_FILE,
            beta_file=BETA_TEST_FILE,
        )

    kb_errors = st.session_state.kb_errors
    if not kb_errors:
        st.success(
            "Kiểm chuẩn cơ sở tri thức hoàn tất — 0 lỗi "
            "(đầy đủ trường bắt buộc, miền CF hợp lệ, không trùng mã luật, không chu trình)."
        )
    else:
        st.error(f"Phát hiện {len(kb_errors)} lỗi trong cơ sở tri thức:")
        for err in kb_errors:
            st.write(f"- {err}")

    if st.session_state.eval_summary is None:
        st.session_state.eval_summary = evaluate_all_tests(
            rule_files=RULE_FILES,
            alpha_file=ALPHA_TEST_FILE,
            beta_file=BETA_TEST_FILE,
        )

    summary = st.session_state.eval_summary
    alpha_pass = sum(1 for r in summary["alpha"] if r["passed"])
    beta_pass = sum(1 for r in summary["beta"] if r["passed"])

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(
        "Độ chính xác Top-1",
        f"{summary['top1_accuracy']:.1f}%",
        f"{summary['top1_correct']}/{summary['total']} ca",
    )
    c2.metric(
        "Đúng cảnh báo khẩn cấp",
        f"{summary['hard_accuracy']:.1f}%",
        f"{summary['hard_correct']}/{summary['total']} ca",
    )
    c3.metric("Alpha-Test (TV2)", f"{alpha_pass}/{len(summary['alpha'])}")
    c4.metric("Beta-Test (TV3)", f"{beta_pass}/{len(summary['beta'])}")
    c5.metric(
        "False Pos / False Neg",
        f"{len(summary['false_positives'])} / {len(summary['false_negatives'])}",
    )

    rows = []
    for rec in summary["results"]:
        exp_name = target_labels.get(
            rec["expected_top_diagnosis"], rec["expected_top_diagnosis"]
        )
        act_name = rec["actual_diagnosis_name"] or "(không có)"
        suite_short = "Alpha" if "Alpha" in rec["suite"] else "Beta"
        rows.append(
            {
                "Mã ca": rec["case_id"],
                "Bộ test": suite_short,
                "Dòng xe": VEHICLE_SHORT.get(rec["vehicle_type"], rec["vehicle_type"]),
                "Mô tả": rec["description"],
                "Chẩn đoán kỳ vọng": exp_name,
                "Chẩn đoán thực tế": act_name,
                "CF": rec["actual_cf"],
                "Khẩn cấp (TT/KV)": (
                    f"{'Có' if rec['actual_hard_alert'] else 'Không'} / "
                    f"{'Có' if rec['expect_hard_alert'] else 'Không'}"
                ),
                "Trạng thái": "PASS" if rec["passed"] else "FAIL",
            }
        )
    st.dataframe(
        rows,
        width="stretch",
        height=560,
        hide_index=True,
        row_height=74,
        column_config={
            "Mã ca": st.column_config.TextColumn("Mã ca", width=80),
            "Bộ test": st.column_config.TextColumn("Bộ test", width=72),
            "Dòng xe": st.column_config.TextColumn("Dòng xe", width=80),
            "Mô tả": st.column_config.TextColumn("Mô tả", width=245),
            "Chẩn đoán kỳ vọng": st.column_config.TextColumn("Chẩn đoán kỳ vọng", width=200),
            "Chẩn đoán thực tế": st.column_config.TextColumn("Chẩn đoán thực tế", width=200),
            "CF": st.column_config.NumberColumn("CF", width=65, format="%.4f"),
            "Khẩn cấp (TT/KV)": st.column_config.TextColumn("Khẩn cấp (TT/KV)", width=100),
            "Trạng thái": st.column_config.TextColumn("Trạng thái", width=72),
        },
    )

    if summary["failed_cases"]:
        fail_rows = [
            {
                "Mã ca": f["case_id"],
                "Kỳ vọng": target_labels.get(
                    f["expected_top_diagnosis"], f["expected_top_diagnosis"]
                ),
                "Thực tế": f["actual_diagnosis_name"] or "(không có)",
                "CF": f["actual_cf"],
                "Phân loại lỗi": "; ".join(f["error_tags"]),
            }
            for f in summary["failed_cases"]
        ]
        st.warning(f"Có {len(fail_rows)} ca chưa đạt:")
        st.dataframe(
            fail_rows,
            width="stretch",
            hide_index=True,
            row_height=68,
            column_config={
                "Mã ca": st.column_config.TextColumn("Mã ca", width=80),
                "Kỳ vọng": st.column_config.TextColumn("Kỳ vọng", width=230),
                "Thực tế": st.column_config.TextColumn("Thực tế", width=230),
                "CF": st.column_config.NumberColumn("CF", width=70, format="%.4f"),
                "Phân loại lỗi": st.column_config.TextColumn("Phân loại lỗi", width=420),
            },
        )

    with st.expander("Nạp một ca test sang Tab Chẩn đoán"):
        case_lookup = {r["case_id"]: r for r in summary["results"]}
        chosen_id = st.selectbox("Chọn mã ca test", options=list(case_lookup.keys()))
        if st.button("Nạp ca này vào Tab Chẩn đoán"):
            chosen = case_lookup[chosen_id]
            _apply_facts_to_state(
                chosen["vehicle_type"],
                chosen["facts"],
                rules,
                notice=f"Đã nạp {chosen['case_id']} từ Tab Kiểm định. Chuyển sang Tab Chẩn đoán để xem chi tiết.",
            )
            st.rerun()


def main() -> None:
    st.set_page_config(
        page_title="Hệ Chuyên Gia Chẩn Đoán Xe Máy — Đề tài 9",
        layout="wide",
    )

    symptoms, rules, test_cases = load_kb_bundle()
    target_labels = _build_target_labels(rules)
    _init_session_state(symptoms)

    st.title("Hệ Chuyên Gia Chẩn Đoán Sự Cố Xe Máy")
    kb_status_txt = (
        "0 lỗi KB"
        if not st.session_state.kb_errors
        else f"{len(st.session_state.kb_errors)} lỗi KB"
    )
    st.caption(
        f"Stanford CF (MYCIN) | Suy diễn tiến & Suy diễn lùi (DFS) | "
        f"{len(rules)} luật | {len(symptoms)} triệu chứng | Kiểm chuẩn: {kb_status_txt}"
    )

    tab1, tab2, tab3 = st.tabs(
        [
            "Chẩn đoán sự cố",
            "Quản lý tri thức",
            "Kiểm định hệ thống",
        ]
    )

    with tab1:
        _render_diagnosis_tab(symptoms, rules, test_cases, target_labels)
    with tab2:
        _render_kb_tab(symptoms, rules, target_labels)
    with tab3:
        _render_validation_tab(rules, target_labels)


if __name__ == "__main__":
    if not st_runtime.exists():
        os.execv(
            sys.executable,
            [sys.executable, "-m", "streamlit", "run", str(Path(__file__).resolve()), *sys.argv[1:]],
        )
    main()
