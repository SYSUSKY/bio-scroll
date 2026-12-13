"""Shared resource-table field aliases and required-field rules."""
from __future__ import annotations

RESOURCE_COLUMN_ALIASES: dict[str, list[str]] = {
    "category": ["类别", "类别/类型", "资源类别", "category", "type"],
    "name": ["名称", "资源名称", "name", "resource"],
    "supplier": ["供应商/来源", "供应商", "来源", "supplier", "source"],
    "catalog": ["货号/编号", "货号", "编号", "catalog", "catalog number", "item no."],
    "lot": ["批号/克隆号", "批号", "克隆号", "lot", "lot no.", "clone"],
    "identifier": ["标识符", "rrid", "cellosaurus", "identifier"],
    "version": ["版本/代次", "版本", "代次", "型号", "version", "passage", "model"],
    "condition": ["工作条件/稀释比", "工作条件", "稀释比", "用量", "condition", "dilution", "dose"],
    "species": ["种属/类型", "种属", "类型", "species", "host"],
    "validation": ["验证方式", "验证", "validation", "verified"],
    "notes": ["备注", "notes", "note"],
}

# Required fields are mandatory for the listed category. For fields where
# either of two columns is acceptable, use RESOURCE_ANY_OF below.
RESOURCE_REQUIRED: dict[str, list[tuple[str, str]]] = {
    "antibody": [
        ("supplier", "供应商/来源"),
        ("catalog", "货号/编号"),
        ("lot", "批号/克隆号"),
        ("condition", "工作条件/稀释比"),
        ("species", "种属/类型"),
        ("validation", "验证方式"),
    ],
    "cell": [
        ("supplier", "供应商/来源"),
        ("version", "版本/代次/型号"),
        ("validation", "验证方式"),
    ],
    "plasmid": [
        ("supplier", "供应商/来源"),
        ("catalog", "货号/编号"),
        ("validation", "验证方式"),
    ],
    "reagent": [
        ("supplier", "供应商/来源"),
        ("catalog", "货号/编号"),
    ],
    "software": [
        ("name", "名称"),
        ("version", "版本/代次/型号"),
    ],
    "instrument": [
        ("name", "名称"),
        ("version", "版本/型号"),
    ],
}

RESOURCE_ANY_OF: dict[str, list[tuple[str, str]]] = {
    "reagent": [("lot", "批号/克隆号"), ("version", "版本")],
}


def match_column(header: str, aliases: list[str]) -> bool:
    h = header.strip().lower()
    return any(a.lower() == h or a.lower() in h for a in aliases)


def resource_category(item: dict[str, str]) -> str:
    cat = item.get("category", "")
    name = item.get("name", "")
    text = f"{cat} {name}"
    if "抗体" in text:
        return "antibody"
    if "细胞" in text:
        return "cell"
    if "质粒" in text or "菌株" in text:
        return "plasmid"
    if "试剂" in text or "试剂盒" in text:
        return "reagent"
    if "软件" in text:
        return "software"
    if "仪器" in text:
        return "instrument"
    return "other"


def missing_resource_fields(item: dict[str, str], category: str) -> list[str]:
    missing = [label for key, label in RESOURCE_REQUIRED.get(category, []) if not item.get(key)]
    alternatives = RESOURCE_ANY_OF.get(category, [])
    if alternatives and not any(item.get(key) for key, _ in alternatives):
        missing.append("或".join(label for _, label in alternatives))
    return missing
