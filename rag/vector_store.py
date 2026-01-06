"""向量存储模块"""
import os
import pickle
from typing import List, Dict
from langchain_community.vectorstores import FAISS
try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ImportError:
    # 兼容旧版本
    from langchain.text_splitter import RecursiveCharacterTextSplitter
try:
    from langchain.schema import Document
except ImportError:
    # 兼容新版本
    from langchain_core.documents import Document
from config.settings import (
    VECTOR_STORE_PATH,
    EMBEDDING_MODEL,
    TOP_K_LAWS,
    API_KEY,
    API_BASE_URL,
)


def _get_embeddings():
    """获取embedding模型，优先使用DashScope API"""
    use_dashscope_env = os.getenv("USE_DASHSCOPE_EMBEDDING", "true").lower() == "true"
    if use_dashscope_env:
        try:
            from rag.dashscope_embeddings import DashScopeEmbeddings
            model_name = os.getenv("EMBEDDING_MODEL", "text-embedding-v2")
            print(f"使用DashScope API embedding模型: {model_name}")
            return DashScopeEmbeddings(model=model_name)
        except Exception as e:
            print(f"⚠️ 警告: DashScope embedding初始化失败: {e}，将尝试使用OpenAI兼容API")

    # 使用OpenAI兼容API embedding
    try:
        from langchain_openai import OpenAIEmbeddings
        embedding_kwargs = {
            "model": EMBEDDING_MODEL,
        }
        if API_KEY:
            embedding_kwargs["api_key"] = API_KEY
        if API_BASE_URL:
            embedding_kwargs["base_url"] = API_BASE_URL

        print(f"使用OpenAI兼容API embedding模型: {EMBEDDING_MODEL}")
        return OpenAIEmbeddings(**embedding_kwargs)
    except Exception as e:
        raise RuntimeError(
            "无法初始化任何可用的Embedding模型，请检查API配置或设置USE_DASHSCOPE_EMBEDDING=false后重试。"
        ) from e


class LawVectorStore:
    """法条向量存储"""
    
    def __init__(self):
        self.embeddings = _get_embeddings()
        self.vector_store = None
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=50
        )
    
    def load_or_create_store(self):
        """加载或创建向量存储"""
        if os.path.exists(VECTOR_STORE_PATH) and os.path.isdir(VECTOR_STORE_PATH):
            try:
                self.vector_store = FAISS.load_local(
                    VECTOR_STORE_PATH,
                    self.embeddings,
                    allow_dangerous_deserialization=True
                )
                print(f"已加载向量存储从 {VECTOR_STORE_PATH}")
                return
            except Exception as e:
                print(f"加载向量存储失败: {e}，将创建新的存储")
        
        # 创建新的向量存储
        self.vector_store = None
        print("创建新的向量存储")
    
    def add_laws(self, laws: List[Dict[str, str]], max_retries=3):
        """
        添加法条到向量存储
        Args:
            laws: 法条列表，每个法条包含 'title' 和 'content'
            max_retries: 最大重试次数
        """
        documents = []
        for law in laws:
            title = law.get('title', '')
            content = law.get('content', '')
            # 将标题和内容组合
            text = f"【{title}】\n{content}"
            documents.append(Document(page_content=text, metadata={'title': title}))
        
        # 分割文档
        split_docs = self.text_splitter.split_documents(documents)
        
        # 重试机制
        for attempt in range(max_retries):
            try:
                if self.vector_store is None:
                    self.vector_store = FAISS.from_documents(split_docs, self.embeddings)
                else:
                    self.vector_store.add_documents(split_docs)
                print(f"已添加 {len(laws)} 条法条到向量存储")
                return
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"添加法条失败 (尝试 {attempt + 1}/{max_retries})，正在重试...")
                    import time
                    time.sleep(2 ** attempt)  # 指数退避
                else:
                    print(f"❌ 添加法条失败: {e}")
                    print("提示：这可能是网络连接问题或API配置问题")
                    raise
    
    def search(self, query: str, k: int = TOP_K_LAWS) -> List[Dict]:
        """
        搜索相关法条
        Args:
            query: 查询文本
            k: 返回的文档数量
        Returns:
            相关法条列表
        """
        if self.vector_store is None:
            return []
        
        results = self.vector_store.similarity_search_with_score(query, k=k)
        
        laws = []
        for doc, score in results:
            laws.append({
                'content': doc.page_content,
                'score': float(score),
                'title': doc.metadata.get('title', '')
            })
        
        return laws
    
    def save(self):
        """保存向量存储到磁盘"""
        if self.vector_store is not None:
            os.makedirs(VECTOR_STORE_PATH, exist_ok=True)
            self.vector_store.save_local(VECTOR_STORE_PATH)
            print(f"向量存储已保存到 {VECTOR_STORE_PATH}")

