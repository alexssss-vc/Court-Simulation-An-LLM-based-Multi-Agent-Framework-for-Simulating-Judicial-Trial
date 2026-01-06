"""主程序入口"""
import os
from rag.vector_store import LawVectorStore
from rag.retriever import LawRetriever
from court.trial import Trial
from config.settings import MAX_DEBATE_ROUNDS
from utils.data_ingest import ingest
from utils.data_loader import load_laws
from utils.file_saver import FileSaver


class NoOpRetriever:
    """禁用RAG时的占位检索器"""

    def retrieve_laws(self, query: str, k: int = 5) -> str:
        return "未启用法条检索功能。"


def load_project_laws() -> list:
    """优先从 data/processed/laws.json 加载法条，否则返回空"""
    laws = load_laws()
    return laws or []


def initialize_rag_system():
    """初始化RAG系统"""
    print("正在初始化RAG系统...")
    vector_store = LawVectorStore()
    vector_store.load_or_create_store()
    # 导入法律数据到向量库
    laws = load_project_laws()
    if laws:
        try:
            vector_store.add_laws(laws)
            vector_store.save()
            print("法条已成功添加到向量存储。")
        except Exception as e:
            print(f"⚠️ 警告：添加法条到向量存储失败: {e}")
            print("系统将继续运行，但将无法使用RAG检索功能。")
            # 仍然创建retriever，但向量存储为空
    else:
        print("未找到法条数据，跳过向量存储创建。")

    retriever = LawRetriever(vector_store)
    print("RAG系统初始化完成。\n")
    return retriever


def main():
    """主函数"""
    print("=" * 80)
    print("多智能体模拟法庭系统")
    print("=" * 80)
    print()
    
    # 解析原始数据到 JSON
    ingest()

    disable_rag = os.getenv("DISABLE_RAG", "false").lower() == "true"
    if disable_rag:
        print("RAG 功能已禁用，将跳过向量检索。\n")
        law_retriever = NoOpRetriever()
    else:
        law_retriever = initialize_rag_system()
    
    # 创建文件保存器
    file_saver = FileSaver(output_base_dir="outputs")
    
    # 文件路径 - case2数据
    case_facts_path = "data/case2/案情数据.docx"
    evidence_path = "data/case2_证据材料.json"  # case2证据文件
    
    # 从环境变量和 role_models 读取模型配置
    from config.role_models import get_role_config
    
    plaintiff_config = get_role_config('原告律师')
    defendant_config = get_role_config('被告律师')
    judge_config = get_role_config('法官')
    
    print(f"\n🤖 模型配置：")
    print(f"  原告律师：{plaintiff_config['model']}")
    print(f"  被告律师：{defendant_config['model']}")
    print(f"  法官：{judge_config['model']}")
    
    # Create Trial instance with model configurations
    trial = Trial(
        law_retriever, 
        case_facts_path, 
        evidence_path, 
        file_saver=file_saver,
        plaintiff_model=plaintiff_config['model'],
        plaintiff_api_key=plaintiff_config['api_key'],
        plaintiff_base_url=plaintiff_config['base_url'],
        defendant_model=defendant_config['model'],
        defendant_api_key=defendant_config['api_key'],
        defendant_base_url=defendant_config['base_url'],
        judge_model=judge_config['model'],
        judge_api_key=judge_config['api_key'],
        judge_base_url=judge_config['base_url']
    )
    
    # Run full trial without case_background
    result = trial.run_full_trial(max_debate_rounds=MAX_DEBATE_ROUNDS)
    
    print("\n" + "=" * 80)
    print("庭审结束")
    print("=" * 80)
    print(f"\n所有输出文件已保存到：{file_saver.get_session_dir()}\n")


if __name__ == "__main__":
    main()

