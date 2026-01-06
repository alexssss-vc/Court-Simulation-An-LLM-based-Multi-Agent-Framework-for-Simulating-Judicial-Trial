import os
import sys

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI


load_dotenv()

API_KEY = os.getenv("CUSTOM_API_KEY") or os.getenv("OPENAI_API_KEY", "")
BASE_URL = os.getenv("CUSTOM_API_BASE_URL") or os.getenv("OPENAI_BASE_URL") or None
MODEL_NAME = os.getenv("CUSTOM_API_MODEL") or os.getenv("MODEL_NAME") or "gpt-4"


def main() -> int:
    try:
        llm = ChatOpenAI(
            model=MODEL_NAME,
            api_key=API_KEY,
            base_url=BASE_URL,
            temperature=0.0,
        )
        response = llm.invoke("请简单回复：API调用正常。")
        print("=== API 调用结果 ===")
        print(response.content)
        return 0
    except Exception as exc:
        print("=== API 调用失败 ===")
        print(repr(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
