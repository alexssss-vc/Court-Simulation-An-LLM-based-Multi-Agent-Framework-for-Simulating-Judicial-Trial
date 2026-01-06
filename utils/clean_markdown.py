"""清理Markdown文档中的HTML标签和颜色代码"""
import re
from typing import Optional


def clean_html_tags(text: str) -> str:
    """移除所有HTML标签，保留纯文本"""
    # 移除所有HTML标签
    text = re.sub(r'<[^>]+>', '', text)
    return text


def clean_color_codes(text: str) -> str:
    """移除ANSI颜色代码"""
    # 移除ANSI转义序列
    ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
    text = ansi_escape.sub('', text)
    return text


def clean_markdown(text: str) -> str:
    """清理Markdown文档：移除HTML标签、颜色代码，规范化格式"""
    if not text:
        return ""
    
    # 1. 移除HTML标签
    text = clean_html_tags(text)
    
    # 2. 移除ANSI颜色代码
    text = clean_color_codes(text)
    
    # 3. 清理多余的空行（保留段落间的单空行）
    text = re.sub(r'\n{3,}', '\n\n', text)
    
    # 4. 清理行首行尾空白
    lines = [line.rstrip() for line in text.split('\n')]
    text = '\n'.join(lines)
    
    # 5. 确保文件末尾有换行
    if text and not text.endswith('\n'):
        text += '\n'
    
    return text.strip()


def convert_json_to_markdown(json_text: str, title: str = "文档") -> str:
    """将JSON格式的文档转换为Markdown格式"""
    import json
    
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError:
        # 如果不是有效JSON，直接返回清理后的文本
        return clean_markdown(json_text)
    
    lines = [f"# {title}", ""]
    
    if isinstance(data, dict):
        # 处理答辩状格式
        if "response_to_anticipated_claims" in data:
            lines.append("## 对原告诉求的回应")
            lines.append("")
            responses = data.get("response_to_anticipated_claims", {})
            if isinstance(responses, dict):
                for idx, (key, value) in enumerate(sorted(responses.items()), 1):
                    lines.append(f"{idx}. {value}")
                    lines.append("")
            
            if "facts_and_reasons" in data:
                lines.append("## 事实与理由")
                lines.append("")
                lines.append(data["facts_and_reasons"])
                lines.append("")
        else:
            # 处理其他格式
            for key, value in data.items():
                if key == "document_type":
                    continue  # 跳过文档类型
                
                # 转换键名为中文
                key_map = {
                    "response_to_anticipated_claims": "对原告诉求的回应",
                    "claim_1_response": "对第1项诉求的回应",
                    "claim_2_response": "对第2项诉求的回应",
                    "claim_3_response": "对第3项诉求的回应",
                    "claim_4_response": "对第4项诉求的回应",
                    "claim_5_response": "对第5项诉求的回应",
                    "facts_and_reasons": "事实与理由",
                    "claims": "诉讼请求",
                    "case_type_analysis": "案件类型分析",
                }
                
                section_title = key_map.get(key, key)
                lines.append(f"## {section_title}")
                lines.append("")
                
                if isinstance(value, dict):
                    for sub_key, sub_value in value.items():
                        sub_title = key_map.get(sub_key, sub_key)
                        lines.append(f"### {sub_title}")
                        lines.append("")
                        lines.append(str(sub_value))
                        lines.append("")
                elif isinstance(value, list):
                    for idx, item in enumerate(value, 1):
                        lines.append(f"{idx}. {item}")
                    lines.append("")
                else:
                    lines.append(str(value))
                    lines.append("")
    
    return clean_markdown('\n'.join(lines))


if __name__ == "__main__":
    # 测试
    test_html = '<span style="color: blue; font-weight: bold;">**标题**</span>内容'
    print("原始:", test_html)
    print("清理后:", clean_markdown(test_html))

