import json
import sys
from pathlib import Path
from docx import Document


def json_history_to_docx(json_path: str, docx_path: str = None):
    json_file = Path(json_path)
    if not json_file.exists():
        raise FileNotFoundError(f"JSON file not found: {json_path}")

    with open(json_file, 'r', encoding='utf-8') as f:
        history = json.load(f)

    if not isinstance(history, list):
        raise ValueError("History JSON should be a list of dialogue turns")

    if docx_path is None:
        docx_path = json_file.with_suffix('.docx')

    doc = Document()
    doc.add_heading('完整庭审历史', level=1)

    for entry in history:
        role = entry.get('role', '未知角色')
        content = entry.get('content', '')
        doc.add_paragraph(f"【{role}】", style='Heading 3')
        doc.add_paragraph(content)
        doc.add_paragraph('')

    doc.save(docx_path)
    print(f"导出完成：{docx_path}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python utils/json_to_docx.py <history_json_path> [output_docx_path]")
        sys.exit(1)

    json_input = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None

    json_history_to_docx(json_input, output_path)
