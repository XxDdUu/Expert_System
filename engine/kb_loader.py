"""Knowledge Base Loader & Live Rule Writer for Motorcycle Expert System.

Provides standard utilities using `json` and `pathlib` to:
- Load and merge symptom dictionaries (`symptoms_*.json`).
- Load and merge diagnostic rule bases (`kb_*.json`).
- Append new rules directly to a JSON rule file at runtime (live demo).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def get_project_root() -> Path:
    """Return the repository root directory."""
    return Path(__file__).resolve().parent.parent


def load_symptoms(symptom_files: list[str]) -> dict[str, dict]:
    """Load and merge multiple `symptoms_*.json` files into a single dictionary."""
    merged: dict[str, dict] = {}
    for file_path in symptom_files:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Không tìm thấy tệp triệu chứng: {file_path}")
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError(f"Tệp triệu chứng '{file_path}' phải là JSON object (dict).")
        for key, meta in data.items():
            merged[key] = dict(meta) if isinstance(meta, dict) else meta
    return merged


def load_rules(rule_files: list[str]) -> list[dict]:
    """Load and merge multiple `kb_*.json` files into a single rule list."""
    merged: list[dict] = []
    for file_path in rule_files:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Không tìm thấy tệp luật: {file_path}")
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError(f"Tệp luật '{file_path}' phải là JSON array (list).")
        for rule in data:
            merged.append(dict(rule) if isinstance(rule, dict) else rule)
    return merged


def append_rule(rule_file: str, new_rule: dict) -> None:
    """Append a new rule to the end of a JSON rule file and save as UTF-8."""
    if not isinstance(new_rule, dict):
        raise ValueError("Luật mới phải là một dictionary hợp lệ.")

    path = Path(rule_file)
    if path.is_file():
        with path.open("r", encoding="utf-8") as f:
            existing_rules: Any = json.load(f)
        if not isinstance(existing_rules, list):
            raise ValueError(f"Tệp luật '{rule_file}' phải là JSON array (list).")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        existing_rules = []

    new_rule_id = new_rule.get("rule_id")
    if new_rule_id:
        existing_ids = {
            r.get("rule_id") for r in existing_rules if isinstance(r, dict)
        }
        if new_rule_id in existing_ids:
            raise ValueError(
                f"Mã luật '{new_rule_id}' đã tồn tại trong '{path.name}'."
            )

    existing_rules.append(dict(new_rule))
    with path.open("w", encoding="utf-8") as f:
        json.dump(existing_rules, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load_test_cases(test_files: list[str]) -> list[dict]:
    """Load and merge test suite JSON files (e.g., alpha_tests, beta_tests)."""
    cases: list[dict] = []
    for file_path in test_files:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Không tìm thấy tệp kiểm thử: {file_path}")
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError(f"Tệp kiểm thử '{file_path}' phải là JSON array (list).")
        cases.extend(dict(item) if isinstance(item, dict) else item for item in data)
    return cases
