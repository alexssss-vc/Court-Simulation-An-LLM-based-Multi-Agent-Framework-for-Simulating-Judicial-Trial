"""项目配置文件"""
import os
from dotenv import load_dotenv

load_dotenv()

# 通用 LLM/API 配置（优先使用 CUSTOM_* 命名的环境变量）
API_KEY = os.getenv("CUSTOM_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
API_BASE_URL = (
    os.getenv("CUSTOM_API_BASE_URL")
    or os.getenv("OPENAI_BASE_URL")
    or os.getenv("OPENAI_API_BASE_URL")
    or ""
)
LLM_MODEL = (
    os.getenv("CUSTOM_API_MODEL")
    or os.getenv("MODEL_NAME")
    or os.getenv("OPENAI_API_MODEL")
    or "gpt-4"
)

# 对外暴露统一命名
CUSTOM_API_KEY = API_KEY
CUSTOM_API_BASE_URL = API_BASE_URL
CUSTOM_API_MODEL = LLM_MODEL

# 兼容旧常量名称（逐步淘汰）
OPENAI_API_KEY = API_KEY
OPENAI_BASE_URL = API_BASE_URL
MODEL_NAME = LLM_MODEL

# RAG 配置
VECTOR_STORE_PATH = os.getenv("VECTOR_STORE_PATH", "./faiss_index")
EMBEDDING_MODEL = (
    os.getenv("CUSTOM_EMBEDDING_MODEL")
    or os.getenv("EMBEDDING_MODEL")
    or os.getenv("OPENAI_API_EMBEDDING_MODEL")
    or "text-embedding-v2"
)
TOP_K_LAWS = int(os.getenv("TOP_K_LAWS", "5"))  # 检索相关法条数量

# 辩论配置
MAX_DEBATE_ROUNDS = int(os.getenv("MAX_DEBATE_ROUNDS", "15"))  # 最大辩论轮数

# API 请求频率控制（秒）—— 用于简单限流，默认不限制
API_MIN_REQUEST_INTERVAL = float(os.getenv("API_MIN_REQUEST_INTERVAL", os.getenv("API_MIN_REQUEST_INTERVAL_SECONDS", "0")))
API_RETRY_ATTEMPTS = int(os.getenv("API_RETRY_ATTEMPTS", "5"))  # 增加到5次重试
API_RETRY_BACKOFF_SECONDS = float(os.getenv("API_RETRY_BACKOFF_SECONDS", "2.0"))  # 增加初始等待时间到2秒
API_RETRY_MAX_WAIT = float(os.getenv("API_RETRY_MAX_WAIT", "60"))  # 最大等待时间60秒
API_REQUEST_TIMEOUT = float(os.getenv("API_REQUEST_TIMEOUT", "120"))  # 增加超时时间到120秒

