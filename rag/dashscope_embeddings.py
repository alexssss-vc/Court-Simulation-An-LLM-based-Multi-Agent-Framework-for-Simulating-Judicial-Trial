"""DashScope Embedding适配器"""
import os
import json
from typing import List, Optional
from langchain_core.embeddings import Embeddings
import requests
from config.settings import API_KEY


class DashScopeEmbeddings(Embeddings):
    """阿里云DashScope Embedding适配器"""
    
    def __init__(self, model: str = "text-embedding-v2"):
        self.model = model
        self.api_key = os.getenv("DASHSCOPE_API_KEY") or API_KEY
        # DashScope的embedding API端点 - task需要在URL中
        self.base_url = os.getenv(
            "DASHSCOPE_API_BASE_URL",
            "https://dashscope.aliyuncs.com/api/v1/services/embeddings/text-embedding/text-embedding",
        )
        
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """嵌入文档列表"""
        embeddings = []
        # DashScope API支持批量处理，但格式需要特殊处理
        max_length = 2048
        for text in texts:
            # 截断过长的文本
            if len(text) > max_length:
                text = text[:max_length]
            embedding = self._embed_text(text)
            embeddings.append(embedding)
        return embeddings
    
    def embed_query(self, text: str) -> List[float]:
        """嵌入查询文本"""
        # DashScope API限制输入长度为2048字符，需要截断
        max_length = 2048
        if len(text) > max_length:
            text = text[:max_length]
        return self._embed_text(text)
    
    def _embed_text(self, text: str) -> List[float]:
        """调用DashScope API获取embedding"""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # DashScope API格式 - task已在URL中，不需要在payload中
        payload = {
            "model": self.model,
            "input": {
                "texts": [text]
            }
        }
        
        try:
            response = requests.post(
                self.base_url,
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code != 200:
                error_detail = response.text[:500]
                raise Exception(f"API返回错误 {response.status_code}: {error_detail}")
            
            result = response.json()
            
            # DashScope返回格式: {"output": {"embeddings": [{"embedding": [...]}]}}
            if "output" in result and "embeddings" in result["output"]:
                embeddings = result["output"]["embeddings"]
                if embeddings and len(embeddings) > 0:
                    return embeddings[0]["embedding"]
            
            raise ValueError(f"Unexpected response format: {result}")
            
        except Exception as e:
            raise Exception(f"DashScope embedding API调用失败: {e}")

