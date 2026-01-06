"""角色模型配置文件"""
import os
from dotenv import load_dotenv

load_dotenv()

# 从环境变量读取API配置
API_KEY = os.getenv("CUSTOM_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
API_BASE_URL = (
    os.getenv("CUSTOM_API_BASE_URL")
    or os.getenv("OPENAI_BASE_URL")
    or os.getenv("OPENAI_API_BASE_URL")
    or ""
)
DEFAULT_MODEL = (
    os.getenv("CUSTOM_API_MODEL")
    or os.getenv("MODEL_NAME")
    or os.getenv("OPENAI_API_MODEL")
    or "gpt-4"
)

# 默认模型配置
DEFAULT_MODEL_CONFIG = {
    'model': DEFAULT_MODEL,
    'api_key': API_KEY,
    'base_url': API_BASE_URL
}

# 角色特定模型配置
ROLE_MODEL_MAP = {
    '法官': {
        'model': os.getenv("JUDGE_MODEL") or DEFAULT_MODEL,
        'api_key': API_KEY,
        'base_url': API_BASE_URL
    },
    '原告律师': {
        'model': os.getenv("PLAINTIFF_LAYER_MODEL") or DEFAULT_MODEL,
        'api_key': API_KEY,
        'base_url': API_BASE_URL
    },
    '被告律师': {
        'model': os.getenv("DEFENDANT_LAYER_MODEL") or DEFAULT_MODEL,
        'api_key': API_KEY,
        'base_url': API_BASE_URL
    },
    '陪审员': DEFAULT_MODEL_CONFIG,
    '证人': DEFAULT_MODEL_CONFIG,
    '书记员': DEFAULT_MODEL_CONFIG,
}

def get_role_config(role: str) -> dict:
    """根据角色获取模型配置"""
    return ROLE_MODEL_MAP.get(role, DEFAULT_MODEL_CONFIG)