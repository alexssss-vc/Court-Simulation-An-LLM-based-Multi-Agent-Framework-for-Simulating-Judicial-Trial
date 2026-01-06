"""Prompt 加载工具 - 从 prompt_raw.json 读取"""
import json
import os
from typing import Dict, Optional

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
PROMPTS_FILE = os.path.join(BASE_DIR, "data", "prompt_raw.json")

# 缓存加载的 prompts
_prompts_cache: Optional[Dict] = None

# 角色名称映射
ROLE_MAPPING = {
    "plaintiff_lawyer": "原告律师",
    "defendant_lawyer": "被告律师",
    "judge": "法官"
}

# 阶段名称映射
STAGE_MAPPING = {
    "form_claim": ("观点形成", "原告律师"),
    "form_response": ("观点形成", "被告律师"),
    "form_dispute_points": ("观点形成", "法官"),
    "debate": {
        "原告律师": ("辩论阶段", "原告律师"),
        "被告律师": ("辩论阶段", "被告律师"),
        "法官": ("辩论阶段", "法官")
    },
    "check_and_intervene": ("辩论阶段", "法官"),
    "closing_statement": {
        "原告律师": ("总结陈词", "原告律师"),
        "被告律师": ("总结陈词", "被告律师")
    },
    "make_judgment": ("判决阶段", "法官")
}


def _load_prompts_file() -> Dict:
    """加载 prompt_raw.json 文件（带缓存）"""
    global _prompts_cache
    if _prompts_cache is None:
        if not os.path.exists(PROMPTS_FILE):
            raise FileNotFoundError(f"Prompt file not found: {PROMPTS_FILE}")
        with open(PROMPTS_FILE, "r", encoding="utf-8") as f:
            _prompts_cache = json.load(f)
    return _prompts_cache


def _find_index_by_stage_and_role(stage_name: str, role_name: str) -> Optional[str]:
    """根据阶段和角色找到对应的索引
    Args:
        stage_name: 阶段名，如 "观点形成"、"辩论阶段"、"总结陈词"
        role_name: 角色名，如 "原告律师"、"被告律师"、"法官"
    Returns:
        索引字符串（如 "0", "1"），如果找不到返回 None
    """
    prompts = _load_prompts_file()
    stages = prompts.get("庭审阶段", {})
    roles = prompts.get("角色", {})
    
    for idx in stages.keys():
        if stages.get(idx) == stage_name and roles.get(idx) == role_name:
            return idx
    return None


def get_role_description(role: str) -> str:
    """获取角色的基础描述（只在初始化时调用一次）
    Args:
        role: 角色名，取值：plaintiff_lawyer/defendant_lawyer/judge
    Returns:
        角色描述字符串
    """
    prompts = _load_prompts_file()
    role_name = ROLE_MAPPING.get(role)
    if not role_name:
        raise ValueError(f"Unknown role: {role}")
    
    # 找到该角色第一次出现的索引（通常是在观点形成阶段）
    idx = _find_index_by_stage_and_role("观点形成", role_name)
    if idx is None:
        # 如果观点形成阶段没有，找第一个出现的
        roles = prompts.get("角色", {})
        for i, r in roles.items():
            if r == role_name:
                idx = i
                break
    
    if idx is None:
        raise ValueError(f"Role '{role_name}' not found in prompts")
    
    role_settings = prompts.get("角色设定", {})
    return role_settings.get(idx, "")


def get_stage_prompt(role: str, stage: str, field: str = "任务") -> str:
    """获取特定阶段的任务或输出格式
    Args:
        role: 角色名，取值：plaintiff_lawyer/defendant_lawyer/judge
        stage: 阶段名，如 form_claim, debate, closing_statement 等
        field: 字段名，"任务" 或 "输出格式要求"
    Returns:
        提示词字符串
    """
    prompts = _load_prompts_file()
    role_name = ROLE_MAPPING.get(role)
    if not role_name:
        raise ValueError(f"Unknown role: {role}")
    
    # 确定阶段和角色的映射
    stage_mapping = STAGE_MAPPING.get(stage)
    if isinstance(stage_mapping, dict):
        stage_name, role_name = stage_mapping.get(role_name, (None, None))
    elif isinstance(stage_mapping, tuple):
        stage_name, role_name = stage_mapping
    else:
        raise ValueError(f"Unknown stage: {stage}")
    
    if not stage_name:
        raise ValueError(f"Stage '{stage}' not found for role '{role_name}'")
    
    # 找到对应的索引
    idx = _find_index_by_stage_and_role(stage_name, role_name)
    if idx is None:
        raise ValueError(f"Prompt not found for stage '{stage_name}' and role '{role_name}'")
    
    # 根据字段名获取对应的数据
    field_mapping = {
        "任务": "任务",
        "task": "任务",
        "输出格式要求": "输出格式要求",
        "output_format": "输出格式要求",
        "角色设定": "角色设定",
        "role_description": "角色设定"
    }
    
    actual_field = field_mapping.get(field, field)
    data_dict = prompts.get(actual_field, {})
    result = data_dict.get(idx, "")
    
    # 如果是角色设定字段，可能没有，则尝试从角色设定中获取
    if not result and field in ["角色设定", "role_description"]:
        role_settings = prompts.get("角色设定", {})
        result = role_settings.get(idx, "")
    
    return result or ""


def get_full_system_prompt(role: str, stage: str) -> str:
    """获取完整的系统提示词（角色描述 + 任务）
    Args:
        role: 角色名
        stage: 阶段名
    Returns:
        完整的系统提示词
    """
    # 获取角色设定
    role_desc = get_stage_prompt(role, stage, "角色设定")
    if not role_desc:
        # 如果该阶段没有独立的角色设定，使用基础角色描述
        role_desc = get_role_description(role)
    
    # 获取任务
    task = get_stage_prompt(role, stage, "任务")
    
    parts = [role_desc]
    if task:
        parts.append(task)
    
    return "\n\n".join(filter(None, parts))


def load_prompts(path: str) -> dict:
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)
