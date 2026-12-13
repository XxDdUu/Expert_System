"""Knowledge Base Validator for Motorcycle Diagnostic Expert System (Topic 9).

Provides `validate_kb(rule_files, symptom_files)` to verify JSON schema,
value ranges, rule_id uniqueness, condition references, and acyclic rule graphs
using directed DFS. Uses only Python 3.10+ standard library modules.
"""

from collections import defaultdict
import json
from pathlib import Path
import sys
from typing import Any

REQUIRED_FIELDS: dict[str, str] = {
    "rule_id": "str",
    "vehicle_type": "list[str]",
    "priority": "int",
    "hard_rule": "bool",
    "if_all": "list[str]",
    "if_any": "list[str]",
    "then": "str",
    "cf_rule": "float",
    "diagnosis_name": "str",
    "remedy": "str",
    "urgency": "str",
}

VALID_URGENCIES: set[str] = {"khan_cap", "cao", "trung_binh", "thap"}
VALID_VEHICLE_TYPES: set[str] = {"xe_so", "xe_tay_ga"}


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_int_strict(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number_strict(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_str_list(value: Any) -> bool:
    return isinstance(value, list) and all(_is_non_empty_str(item) for item in value)


def _load_json_file(file_path: str, errors: list[str], kind: str) -> Any:
    path = Path(file_path)
    if not path.is_file():
        errors.append(f"[Tệp không tồn tại] Không tìm thấy tệp {kind}: {file_path}")
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        errors.append(f"[Lỗi đọc JSON] Tệp {kind} '{file_path}' không hợp lệ: {exc}")
        return None


def _detect_cycles_dfs(graph: dict[str, set[str]]) -> list[str]:
    """Detect directed cycles using 3-color DFS and return descriptive error strings."""
    state: dict[str, int] = {}  # 0: unvisited, 1: visiting, 2: visited
    stack: list[str] = []
    seen_cycles: set[tuple[str, ...]] = set()
    cycle_errors: list[str] = []

    all_nodes = sorted(set(graph.keys()) | {v for nbrs in graph.values() for v in nbrs})

    def dfs(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for neighbor in sorted(graph.get(node, ())):
            nbr_state = state.get(neighbor, 0)
            if nbr_state == 0:
                dfs(neighbor)
            elif nbr_state == 1:
                idx = stack.index(neighbor)
                cycle_body = stack[idx:]
                min_idx = min(range(len(cycle_body)), key=lambda i: cycle_body[i])
                canonical = tuple(cycle_body[min_idx:] + cycle_body[:min_idx])
                if canonical not in seen_cycles:
                    seen_cycles.add(canonical)
                    cycle_path = " -> ".join(list(canonical) + [canonical[0]])
                    cycle_errors.append(
                        f"[Chu trình vòng lặp] Phát hiện vòng lặp trong tập luật: {cycle_path}"
                    )
        stack.pop()
        state[node] = 2

    for node in all_nodes:
        if state.get(node, 0) == 0:
            dfs(node)

    return cycle_errors


def validate_kb(rule_files: list[str], symptom_files: list[str]) -> list[str]:
    """
    Trả về danh sách các chuỗi mô tả lỗi.
    Nếu không có lỗi nào, trả về danh sách rỗng [].
    """
    errors: list[str] = []

    # 1. Load all symptom dictionaries
    known_symptoms: set[str] = set()
    for sym_file in symptom_files:
        data = _load_json_file(sym_file, errors, "triệu chứng")
        if data is None:
            continue
        if not isinstance(data, dict):
            errors.append(
                f"[Sai cấu trúc] Tệp triệu chứng '{sym_file}' phải là JSON Object (dict)."
            )
            continue
        for sym_key, sym_meta in data.items():
            if not _is_non_empty_str(sym_key):
                errors.append(
                    f"[Sai kiểu dữ liệu] Khóa triệu chứng không hợp lệ trong '{sym_file}': {sym_key!r}"
                )
                continue
            known_symptoms.add(sym_key)
            if not isinstance(sym_meta, dict):
                errors.append(
                    f"[Sai cấu trúc] Triệu chứng '{sym_key}' trong '{sym_file}' phải là JSON Object."
                )
                continue
            for field in ("question", "category", "vehicle_type"):
                if field not in sym_meta:
                    errors.append(
                        f"[Thiếu trường] Triệu chứng '{sym_key}' trong '{sym_file}' thiếu trường '{field}'."
                    )

    # 2. Load all rules and run schema, type, range, and duplicate rule_id checks
    loaded_rules: list[tuple[str, int, dict[str, Any]]] = []
    seen_rule_ids: dict[str, str] = {}

    for rule_file in rule_files:
        data = _load_json_file(rule_file, errors, "luật")
        if data is None:
            continue
        if not isinstance(data, list):
            errors.append(
                f"[Sai cấu trúc] Tệp luật '{rule_file}' phải là JSON Array (list)."
            )
            continue

        for idx, rule in enumerate(data):
            location = f"{Path(rule_file).name}#{idx}"
            if not isinstance(rule, dict):
                errors.append(
                    f"[Sai cấu trúc] Phần tử tại {location} phải là JSON Object (dict)."
                )
                continue

            # Check 1: Missing required fields
            missing_fields = [field for field in REQUIRED_FIELDS if field not in rule]
            if missing_fields:
                rule_label = rule.get("rule_id", location)
                errors.append(
                    f"[Thiếu trường bắt buộc] Luật '{rule_label}' ({location}) thiếu: {', '.join(missing_fields)}."
                )

            rule_id = rule.get("rule_id")
            rule_label = rule_id if _is_non_empty_str(rule_id) else location

            # Check 1 (continued): Field data types
            if "rule_id" in rule and not _is_non_empty_str(rule_id):
                errors.append(
                    f"[Sai kiểu dữ liệu] Luật tại {location}: 'rule_id' phải là chuỗi không rỗng."
                )

            if "vehicle_type" in rule:
                vtypes = rule["vehicle_type"]
                if not _is_str_list(vtypes) or len(vtypes) == 0:
                    errors.append(
                        f"[Sai kiểu dữ liệu] Luật '{rule_label}': 'vehicle_type' phải là mảng chuỗi không rỗng."
                    )
                else:
                    invalid_vtypes = [vt for vt in vtypes if vt not in VALID_VEHICLE_TYPES]
                    if invalid_vtypes:
                        errors.append(
                            f"[Giá trị không hợp lệ] Luật '{rule_label}': 'vehicle_type' chứa giá trị lạ {invalid_vtypes}."
                        )

            if "priority" in rule and not _is_int_strict(rule["priority"]):
                errors.append(
                    f"[Sai kiểu dữ liệu] Luật '{rule_label}': 'priority' phải là số nguyên (int)."
                )

            if "hard_rule" in rule and not isinstance(rule["hard_rule"], bool):
                errors.append(
                    f"[Sai kiểu dữ liệu] Luật '{rule_label}': 'hard_rule' phải là boolean (true/false)."
                )

            if_all_valid = "if_all" in rule and _is_str_list(rule["if_all"])
            if "if_all" in rule and not if_all_valid:
                errors.append(
                    f"[Sai kiểu dữ liệu] Luật '{rule_label}': 'if_all' phải là mảng các chuỗi điều kiện."
                )

            if_any_valid = "if_any" in rule and _is_str_list(rule["if_any"])
            if "if_any" in rule and not if_any_valid:
                errors.append(
                    f"[Sai kiểu dữ liệu] Luật '{rule_label}': 'if_any' phải là mảng các chuỗi điều kiện."
                )

            if if_all_valid and if_any_valid:
                has_all = len(rule["if_all"]) > 0
                has_any = len(rule["if_any"]) > 0
                if not has_all and not has_any:
                    errors.append(
                        f"[Thiếu điều kiện] Luật '{rule_label}': cả 'if_all' và 'if_any' đều rỗng."
                    )
                elif has_all and has_any:
                    errors.append(
                        f"[Sai quy ước AND/OR] Luật '{rule_label}': không được điền đồng thời cả 'if_all' và 'if_any'."
                    )

            if "then" in rule and not _is_non_empty_str(rule["then"]):
                errors.append(
                    f"[Sai kiểu dữ liệu] Luật '{rule_label}': 'then' phải là chuỗi kết luận không rỗng."
                )

            # Check 2: cf_rule in [-1.0, 1.0] and urgency in VALID_URGENCIES
            if "cf_rule" in rule:
                cf_val = rule["cf_rule"]
                if not _is_number_strict(cf_val):
                    errors.append(
                        f"[Sai kiểu dữ liệu] Luật '{rule_label}': 'cf_rule' phải là số thực trong [-1.0, 1.0]."
                    )
                elif not (-1.0 <= float(cf_val) <= 1.0):
                    errors.append(
                        f"[Ngoài miền giá trị] Luật '{rule_label}': 'cf_rule' = {cf_val} nằm ngoài đoạn [-1.0, 1.0]."
                    )

            if "diagnosis_name" in rule and not _is_non_empty_str(rule["diagnosis_name"]):
                errors.append(
                    f"[Sai kiểu dữ liệu] Luật '{rule_label}': 'diagnosis_name' phải là chuỗi không rỗng."
                )

            if "remedy" in rule and not _is_non_empty_str(rule["remedy"]):
                errors.append(
                    f"[Sai kiểu dữ liệu] Luật '{rule_label}': 'remedy' phải là chuỗi không rỗng."
                )

            if "urgency" in rule:
                urgency = rule["urgency"]
                if not isinstance(urgency, str) or urgency not in VALID_URGENCIES:
                    errors.append(
                        f"[Giá trị urgency không hợp lệ] Luật '{rule_label}': "
                        f"'urgency' = {urgency!r} không thuộc {sorted(VALID_URGENCIES)}."
                    )

            if rule.get("hard_rule") is True:
                if _is_int_strict(rule.get("priority")) and rule["priority"] != 1:
                    errors.append(
                        f"[Sai quy ước Hard Rule] Luật '{rule_label}': hard_rule=true yêu cầu priority=1."
                    )
                if isinstance(rule.get("urgency"), str) and rule["urgency"] != "khan_cap":
                    errors.append(
                        f"[Sai quy ước Hard Rule] Luật '{rule_label}': hard_rule=true yêu cầu urgency='khan_cap'."
                    )

            # Check 3: Duplicate rule_id
            if _is_non_empty_str(rule_id):
                if rule_id in seen_rule_ids:
                    errors.append(
                        f"[Trùng lặp rule_id] Mã luật '{rule_id}' bị trùng tại {location} "
                        f"(đã xuất hiện ở {seen_rule_ids[rule_id]})."
                    )
                else:
                    seen_rule_ids[rule_id] = location

            loaded_rules.append((rule_file, idx, rule))

    # 3. Collect all derived conclusions (`then`) and build dependency graph
    all_conclusions: set[str] = {
        rule["then"]
        for _, _, rule in loaded_rules
        if _is_non_empty_str(rule.get("then"))
    }
    graph: dict[str, set[str]] = defaultdict(set)

    # Check 4: Unknown conditions in if_all / if_any
    for rule_file, idx, rule in loaded_rules:
        rule_label = (
            rule["rule_id"]
            if _is_non_empty_str(rule.get("rule_id"))
            else f"{Path(rule_file).name}#{idx}"
        )
        conditions: list[str] = []
        if _is_str_list(rule.get("if_all")):
            conditions.extend(rule["if_all"])
        if _is_str_list(rule.get("if_any")):
            conditions.extend(rule["if_any"])

        target = rule.get("then")
        for cond in conditions:
            if cond not in known_symptoms and cond not in all_conclusions:
                errors.append(
                    f"[Điều kiện không tồn tại] Luật '{rule_label}': mã điều kiện '{cond}' "
                    f"không có trong từ điển triệu chứng và không phải kết luận 'then' của luật nào."
                )
            if _is_non_empty_str(target):
                graph[cond].add(target)

    # Check 5: Directed graph cycle detection (DFS)
    errors.extend(_detect_cycles_dfs(graph))

    return errors


def main() -> int:
    """Run validation on the merged Knowledge Base and symptom files in `data/`."""
    data_dir = Path(__file__).resolve().parent.parent / "data"
    default_rule_files = [
        str(data_dir / "kb_engine_fuel.json"),
        str(data_dir / "kb_electric_start.json"),
    ]
    default_symptom_files = [
        str(data_dir / "symptoms_engine_fuel.json"),
        str(data_dir / "symptoms_electric_start.json"),
    ]

    errors = validate_kb(default_rule_files, default_symptom_files)
    if not errors:
        print(
            "OK: Kiểm chuẩn hoàn tất — 0 lỗi "
            "(đã gộp kb_engine_fuel.json + kb_electric_start.json và 2 tệp triệu chứng)."
        )
        return 0

    print(f"PHÁT HIỆN {len(errors)} LỖI TRONG CƠ SỞ TRI THỨC:")
    for i, err in enumerate(errors, start=1):
        print(f"  {i}. {err}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
