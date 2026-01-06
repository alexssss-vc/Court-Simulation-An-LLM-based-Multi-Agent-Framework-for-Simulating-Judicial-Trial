"""RAG检索器"""
from typing import List, Dict
from rag.vector_store import LawVectorStore


class LawRetriever:
    """法条检索器"""
    
    def __init__(self, vector_store: LawVectorStore):
        self.vector_store = vector_store
    
    def retrieve_laws(self, query: str, k: int = 5) -> str:
        """
        检索相关法条并格式化为字符串
        Args:
            query: 查询文本
            k: 返回的文档数量
        Returns:
            格式化后的法条文本
        """
        laws = self.vector_store.search(query, k=k)
        
        if not laws:
            return "未找到相关法条。"
        
        result = "相关法条：\n"
        for i, law in enumerate(laws, 1):
            result += f"\n{i}. {law['content']}\n"
        
        return result

