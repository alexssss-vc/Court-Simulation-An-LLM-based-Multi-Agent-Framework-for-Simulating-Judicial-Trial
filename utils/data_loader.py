"""已处理数据的加载工具"""
import json
import os
from typing import Dict, List
import docx

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
PROCESSED_DIR = os.path.join(BASE_DIR, "data", "processed")

CASE_PATH = os.path.join(PROCESSED_DIR, "case_background.json")
LAWS_PATH = os.path.join(PROCESSED_DIR, "laws.json")
EVID_PATH = os.path.join(PROCESSED_DIR, "evidence.json")
CASES_PATH = os.path.join(PROCESSED_DIR, "cases.json")


def load_case_background() -> str:
    if not os.path.exists(CASE_PATH):
        return ""
    with open(CASE_PATH, "r", encoding="utf-8") as f:
        d = json.load(f)
    title = d.get("title", "案情数据")
    body = d.get("case_background", "")
    return f"{title}\n{body}"


def load_laws() -> List[Dict[str, str]]:
    if not os.path.exists(LAWS_PATH):
        return []
    with open(LAWS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_evidence_text() -> str:
    if not os.path.exists(EVID_PATH):
        return ""
    with open(EVID_PATH, "r", encoding="utf-8") as f:
        items = json.load(f)
    lines = [f"- {item.get('title', '')}" for item in items]
    return "证据材料：\n" + "\n".join(lines)


def load_cases() -> List[Dict[str, str]]:
    """加载类案数据"""
    if not os.path.exists(CASES_PATH):
        return []
    with open(CASES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_docx(path: str) -> str:
    """加载docx文件内容"""
    if not os.path.exists(path):
        raise FileNotFoundError(f"文件不存在: {path}")
    try:
        doc = docx.Document(path)
        full_text = []
        for para in doc.paragraphs:
            full_text.append(para.text)
        return '\n'.join(full_text)
    except Exception as e:
        raise ValueError(f"无法读取docx文件 {path}: {e}")


def load_text_file(path: str) -> str:
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()
