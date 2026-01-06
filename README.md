# 多智能体模拟法庭系统

一个基于大语言模型的多智能体模拟法庭项目，包含原告律师、被告律师和法官三个角色，模拟完整的庭审流程。

## 项目结构

```
agentcourt/
├── agents/              # 智能体模块
│   ├── base_agent.py    # 基础智能体类
│   ├── plaintiff_lawyer.py  # 原告律师
│   ├── defendant_lawyer.py  # 被告律师
│   └── judge.py         # 法官
├── court/               # 法庭流程控制
│   └── trial.py        # 庭审主流程
├── rag/                 # RAG系统
│   ├── vector_store.py  # 向量存储
│   └── retriever.py     # 检索器
├── config/              # 配置模块
│   └── settings.py      # 配置文件
├── data/                # 数据目录
│   └── laws/           # 法条数据
├── main.py             # 主程序入口
├── requirements.txt    # 依赖包
└── README.md          # 项目说明
```

## 功能特性

### 四个庭审阶段

1. **观点形成阶段**
   - 系统输入案件背景数据
   - 原告律师形成《原告诉求》
   - 被告律师形成《被告答辩》
   - 法官形成争议焦点

2. **辩论阶段**
   - 原告和被告围绕争议焦点进行多轮辩论
   - 法官实时监督，在以下情况介入：
     - 偏离辩论主题
     - 逻辑不清晰
     - 引用错误
     - 需要澄清事实

3. **总结陈词阶段**
   - 原告律师总结立场和对方不合理之处
   - 被告律师总结立场和对方不合理之处

4. **判决阶段**
   - 法官根据案件材料、庭审记录和法律法规生成判决书

### RAG系统

- 每个智能体可以调用RAG系统检索相关法条
- 使用FAISS向量数据库存储和检索法条
- 支持添加自定义法条数据

## 安装步骤

1. **克隆项目**
```bash
cd /Users/wuyuru/Desktop/工作/大模型博弈/agentcourt
```

2. **创建虚拟环境（推荐）**
```bash
python -m venv venv
source venv/bin/activate  # macOS/Linux
# 或
venv\Scripts\activate  # Windows
```

3. **安装依赖**
```bash
pip install -r requirements.txt
```

4. **配置环境变量**
```bash
cp .env.example .env
# 编辑 .env 文件，填入你的 API Key
```

`.env` 文件示例：
```
OPENAI_API_KEY=your_api_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL_NAME=gpt-4
EMBEDDING_MODEL=text-embedding-ada-002
MAX_DEBATE_ROUNDS=6
TOP_K_LAWS=5
```

## 使用方法

### 运行示例

直接运行主程序：
```bash
python main.py
```

### 自定义使用

```python
from rag.vector_store import LawVectorStore
from rag.retriever import LawRetriever
from court.trial import Trial

# 初始化RAG系统
vector_store = LawVectorStore()
vector_store.load_or_create_store()
# 添加法条（可选）
# vector_store.add_laws(your_laws_list)
# vector_store.save()

law_retriever = LawRetriever(vector_store)

# 创建庭审实例
trial = Trial(law_retriever)

# 定义案件背景
case_background = """
你的案件背景描述...
"""

# 运行完整庭审流程
result = trial.run_full_trial(case_background, max_debate_rounds=6)

# 获取结果
print(result["stage1"])  # 观点形成结果
print(result["stage2"])  # 辩论历史
print(result["stage3"])  # 总结陈词
print(result["stage4"])  # 判决书
```

## 添加法条数据

### 方法1：代码中添加

```python
laws = [
    {
        "title": "法条标题",
        "content": "法条内容"
    },
    # ... 更多法条
]

vector_store.add_laws(laws)
vector_store.save()
```

### 方法2：修改 main.py

在 `main.py` 的 `load_sample_laws()` 函数中添加你的法条数据。

## 配置说明

主要配置项在 `config/settings.py` 中：

- `MODEL_NAME`: 使用的LLM模型名称
- `EMBEDDING_MODEL`: 嵌入模型名称
- `MAX_DEBATE_ROUNDS`: 最大辩论轮数
- `TOP_K_LAWS`: 检索相关法条数量
- `VECTOR_STORE_PATH`: 向量存储路径

## 项目特点

1. **模块化设计**：清晰的模块划分，易于扩展和维护
2. **RAG集成**：每个智能体都可以检索相关法条支持论点
3. **完整的庭审流程**：模拟真实的法庭审判流程
4. **智能监督**：法官可以在辩论过程中主动介入
5. **历史记录**：完整记录整个庭审过程

## 扩展开发

### 添加新的智能体

1. 继承 `BaseAgent` 类
2. 实现 `process()` 方法
3. 在 `Trial` 类中集成

### 自定义庭审流程

修改 `court/trial.py` 中的各个阶段方法。

### 优化RAG检索

- 调整 `chunk_size` 和 `chunk_overlap`
- 修改 `TOP_K_LAWS` 参数
- 使用不同的嵌入模型

## 注意事项

1. 需要有效的 OpenAI API Key（或兼容的 API）
2. 首次运行会创建向量存储，可能需要一些时间
3. 法条数据需要是结构化的 JSON 格式
4. 建议在虚拟环境中运行

## 依赖包

主要依赖：
- `langchain`: LLM应用框架
- `langchain-openai`: OpenAI集成
- `langchain-community`: 社区集成
- `faiss-cpu`: 向量数据库
- `python-dotenv`: 环境变量管理

完整依赖列表见 `requirements.txt`。

## 许可证

本项目仅供学习和研究使用。

## 更新日志

### v1.0.0
- 初始版本
- 实现三个智能体（原告律师、被告律师、法官）
- 实现完整的四个庭审阶段
- 集成RAG系统

