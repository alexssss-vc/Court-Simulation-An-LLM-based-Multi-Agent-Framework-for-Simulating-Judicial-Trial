"""证据数据解析工具"""
import json
import os
import pandas as pd
from typing import List, Dict
from utils.data_loader import load_docx, load_text_file


def normalize_presented_by(provider: str) -> str:
    """
    将证据提供方标准化为统一的英文枚举值
    Returns:
        'plaintiff' | 'defendant' | 'third_party' | 'court' | ''
    """
    if not provider:
        return ""
    provider = str(provider).strip()
    mapping = {
        "原告": "plaintiff",
        "原告方": "plaintiff",
        "被告": "defendant",
        "被告方": "defendant",
        "第三人": "third_party",
        "第三方": "third_party",
        "法庭": "court",
        "法院": "court",
    }
    return mapping.get(provider, "")


def parse_evidence_json(json_path: str) -> List[Dict]:
    """
    从JSON文件解析证据数据（优先使用）
    Args:
        json_path: JSON文件路径
    Returns:
        证据列表,每个证据包含: id, name, source, content, presented_by等字段
    """
    if not os.path.exists(json_path):
        return []
    
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        evidence_list = []
        for item in data:
            evidence_num = item.get("编号", 0)
            provider = item.get("提供方", "")
            evidence_name = item.get("证据", "")
            content = item.get("内容描述", "")
            
            # 将"原告"转换为"plaintiff"，"被告"转换为"defendant"，"第三人"转换为"third_party"
            presented_by = normalize_presented_by(provider)
            
            evidence = {
                "id": evidence_num,  # 使用原始编号
                "name": evidence_name,
                "source": provider,  # 证据来源
                "content": content,
                "purpose": "",  # 证明目的,由举证方说明
                "presented_by": presented_by,  # 举证方
                "presentation_order": 0,
            }
            evidence_list.append(evidence)
        
        return evidence_list
    except Exception as e:
        print(f"警告：解析JSON证据文件失败: {e}")
        return []


def parse_evidence_excel(excel_path: str) -> List[Dict]:
    """
    从Excel文件解析证据数据
    Args:
        excel_path: Excel文件路径
    Returns:
        证据列表
    """
    if not os.path.exists(excel_path):
        return []
    
    try:
        df = pd.read_excel(excel_path)
        evidence_list = []
        
        for _, row in df.iterrows():
            evidence_num = row.get("编号", 0)
            provider = str(row.get("提供方", "")).strip()
            evidence_name = str(row.get("证据", "")).strip()
            content = str(row.get("内容描述", "")).strip()
            
            # 将"原告"转换为"plaintiff"，"被告"转换为"defendant"，"第三人"转换为"third_party"
            presented_by = normalize_presented_by(provider)
            
            evidence = {
                "id": int(evidence_num) if evidence_num else 0,
                "name": evidence_name,
                "source": provider,
                "content": content,
                "purpose": "",
                "presented_by": presented_by,
                "presentation_order": 0,
            }
            evidence_list.append(evidence)
        
        return evidence_list
    except Exception as e:
        print(f"警告：解析Excel证据文件失败: {e}")
        return []


def parse_evidence_docx(docx_path: str) -> List[Dict]:
    """
    解析证据docx文件,转换为结构化格式（备用方法）
    Returns:
        证据列表,每个证据包含: id, name, source, content, purpose等字段
    """
    raw_text = load_docx(docx_path)
    lines = [line.strip() for line in raw_text.split('\n') if line.strip()]
    
    evidence_list = []
    evidence_id = 1
    current_evidence = None
    current_content = []
    
    # 用于匹配证据编号的正则表达式
    import re
    evidence_pattern = re.compile(r'^(\d+)\.\s*(.+)$')
    
    for line in lines:
        # 跳过标题行
        if line == "对抗证据数据" or line == "证据数据" or line.startswith("对抗证据数据") or line.startswith("证据数据"):
            continue
        
        # 检查是否是新的证据编号行
        match = evidence_pattern.match(line)
        if match:
            # 如果之前有证据，先保存
            if current_evidence:
                current_evidence["content"] = "\n".join(current_content).strip()
                evidence_list.append(current_evidence)
            
            # 开始新证据，使用原始文件中的编号
            evidence_num = int(match.group(1))  # 原始文件中的编号（1-18等）
            evidence_name = match.group(2).strip()
            current_evidence = {
                "id": evidence_num,  # 使用原始编号，而不是重新分配
                "name": evidence_name,  # 证据名称
                "source": "",  # 证据来源,需要从内容中提取或由AI判断
                "content": "",  # 证据内容描述
                "purpose": "",  # 证明目的,需要由举证方说明
                "presented_by": "",  # 举证方: 不预设，由AI根据证据内容和案件情况判断
                "presentation_order": 0,  # 出示顺序
            }
            current_content = []
        else:
            # 这是证据内容的一部分
            if current_evidence:
                current_content.append(line)
    
    # 保存最后一个证据
    if current_evidence:
        current_evidence["content"] = "\n".join(current_content).strip()
        evidence_list.append(current_evidence)
    
    # 如果上面的解析没有找到任何证据（格式不同），使用原来的简单解析
    if not evidence_list:
        for line in lines:
            # 跳过标题行
            if line == "对抗证据数据" or line == "证据数据" or line.startswith("对抗证据数据") or line.startswith("证据数据"):
                continue
            
            # 解析证据信息
            evidence = {
                "id": evidence_id,
                "name": line,  # 证据名称
                "source": "",  # 证据来源,需要从内容中提取或由AI判断
                "content": line,  # 证据内容描述
                "purpose": "",  # 证明目的,需要由举证方说明
                "presented_by": "",  # 举证方: plaintiff, defendant, third_party
                "presentation_order": 0,  # 出示顺序
            }
            
            evidence_list.append(evidence)
            evidence_id += 1
    
    return evidence_list


def load_evidence_list(evidence_path: str) -> List[Dict]:
    """
    从JSON文件加载证据列表
    Args:
        evidence_path: JSON文件路径
    Returns:
        证据列表
    """
    evidence_list = parse_evidence_json(evidence_path)
    print(f"✓ 已从JSON文件加载 {len(evidence_list)} 条证据")
    return evidence_list


def save_evidence_json(evidence_list: List[Dict], output_path: str):
    """保存证据列表为JSON格式"""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(evidence_list, f, ensure_ascii=False, indent=2)


def load_evidence_json(json_path: str) -> List[Dict]:
    """从JSON文件加载证据列表"""
    if not os.path.exists(json_path):
        return []
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def format_evidence_markdown(evidence: Dict) -> str:
    """将单个证据格式化为Markdown"""
    lines = [
        f"## 证据{evidence.get('id', '?')}: {evidence.get('name', '未知证据')}",
        "",
        f"**证据来源**: {evidence.get('source', '待补充')}",
        f"**举证方**: {evidence.get('presented_by', '待确定')}",
        f"**证明目的**: {evidence.get('purpose', '待说明')}",
        "",
        f"**证据内容**: {evidence.get('content', '')}",
    ]
    return "\n".join(lines)


def format_evidence_group_markdown(evidence_group: List[Dict], group_name: str = "") -> str:
    """将证据组格式化为Markdown"""
    lines = [f"# 证据组: {group_name or '未命名组'}", ""]
    
    for evidence in evidence_group:
        lines.append(format_evidence_markdown(evidence))
        lines.append("")
    
    return "\n".join(lines)
