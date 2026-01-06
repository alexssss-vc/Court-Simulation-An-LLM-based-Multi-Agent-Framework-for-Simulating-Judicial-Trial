"""数据整理与入库工具
- 将 docx 转 txt 后的原始文件解析为结构化 JSON
- 输出到 data/processed/
"""
import json
import os
import re
from typing import List, Dict

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
PROCESSED_DIR = os.path.join(DATA_DIR, "processed")

RAW_CASE = os.path.join(DATA_DIR, "case_facts_raw.txt")
RAW_LAWS = os.path.join(DATA_DIR, "laws_raw.txt")
RAW_EVID = os.path.join(DATA_DIR, "evidence_raw.txt")

OUT_CASE = os.path.join(PROCESSED_DIR, "case_background.json")
OUT_LAWS = os.path.join(PROCESSED_DIR, "laws.json")
OUT_EVID = os.path.join(PROCESSED_DIR, "evidence.json")


def _ensure_dirs():
    os.makedirs(PROCESSED_DIR, exist_ok=True)


def _read_lines(path: str) -> List[str]:
    with open(path, "r", encoding="utf-8") as f:
        return [line.rstrip("\n") for line in f]


def parse_case_background(lines: List[str]) -> Dict[str, str]:
    title = lines[0].strip() if lines else "案情数据"
    body = "\n".join(l.strip() for l in lines[1:] if l.strip())
    return {"title": title, "case_background": body}


def parse_laws(lines: List[str]) -> List[Dict[str, str]]:
    laws: List[Dict[str, str]] = []
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        # 去掉项目符号
        line = line.lstrip("• ")
        if not line:
            continue
        # 形如：《民法典》第xx条：“内容”
        # 分割第一个中文冒号（：）或英文冒号(:)前后
        # 优先匹配中文引号中的内容
        m = re.match(r"^(.*?)[:：]\s*[“\"]?(.*?)[”\"]?$", line)
        if m:
            title = m.group(1).strip()
            content = m.group(2).strip()
            if title and content:
                laws.append({"title": title, "content": content})
                continue
        # 如果整行只有标题（如《中华人民共和国民法典》），作为标题，内容留空
        if line:
            laws.append({"title": line, "content": ""})
    # 合并连续相同标题的内容（若存在）
    merged: List[Dict[str, str]] = []
    last_title = None
    for item in laws:
        if merged and item["title"] == last_title and item["content"]:
            merged[-1]["content"] += ("\n" + item["content"]) if merged[-1]["content"] else item["content"]
        else:
            merged.append(item)
            last_title = item["title"]
    return merged


def parse_evidence(lines: List[str]) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    eid = 1
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        line = line.lstrip("• ").strip()
        if not line or line.startswith("证据数据"):
            continue
        items.append({"id": eid, "title": line, "type": "document", "content": line})
        eid += 1
    return items


def ingest() -> Dict[str, str]:
    _ensure_dirs()
    outputs: Dict[str, str] = {}
    if os.path.exists(RAW_CASE):
        case = parse_case_background(_read_lines(RAW_CASE))
        with open(OUT_CASE, "w", encoding="utf-8") as f:
            json.dump(case, f, ensure_ascii=False, indent=2)
        outputs["case"] = OUT_CASE
    
    # 优先尝试从Laws Excel转换，如果失败则使用laws_raw.txt
    try:
        from utils.laws_excel_converter import convert_laws_excel_to_json
        convert_laws_excel_to_json()
        if os.path.exists(OUT_LAWS):
            outputs["laws"] = OUT_LAWS
            print("✅ 使用Excel法条数据")
    except Exception as e:
        print(f"⚠️  Excel法条转换失败，尝试使用laws_raw.txt: {e}")
        if os.path.exists(RAW_LAWS):
            laws = parse_laws(_read_lines(RAW_LAWS))
            with open(OUT_LAWS, "w", encoding="utf-8") as f:
                json.dump(laws, f, ensure_ascii=False, indent=2)
            outputs["laws"] = OUT_LAWS
    
    if os.path.exists(RAW_EVID):
        evid = parse_evidence(_read_lines(RAW_EVID))
        with open(OUT_EVID, "w", encoding="utf-8") as f:
            json.dump(evid, f, ensure_ascii=False, indent=2)
        outputs["evidence"] = OUT_EVID
    
    # 转换类案数据
    from utils.cases_converter import convert_cases_excel_to_json
    try:
        convert_cases_excel_to_json()
        cases_path = os.path.join(PROCESSED_DIR, "cases.json")
        if os.path.exists(cases_path):
            outputs["cases"] = cases_path
    except Exception as e:
        print(f"警告：类案数据转换失败: {e}")
    
    return outputs


if __name__ == "__main__":
    ingested = ingest()
    print(json.dumps(ingested, ensure_ascii=False, indent=2))
