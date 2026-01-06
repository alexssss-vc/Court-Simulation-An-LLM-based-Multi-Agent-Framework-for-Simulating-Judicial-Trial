"""文件保存工具模块"""
import os
import json
import re
from datetime import datetime
from typing import Dict, List, Optional
from utils.clean_markdown import clean_markdown, convert_json_to_markdown


class FileSaver:
    """文件保存工具类"""
    
    def __init__(self, output_base_dir: str = "outputs"):
        """
        初始化文件保存器
        Args:
            output_base_dir: 输出基础目录
        """
        self.output_base_dir = output_base_dir
        self.session_dir = None
        self._create_session_dir()
    
    def _create_session_dir(self):
        """创建会话目录（按时间戳）"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_dir = os.path.join(self.output_base_dir, f"trial_{timestamp}")
        os.makedirs(self.session_dir, exist_ok=True)
        print(f"\n输出目录已创建：{self.session_dir}\n")
    
    def save_text(
        self,
        stage: str,
        agent_name: str,
        filename: str,
        content: str,
        as_markdown: bool = False,
        highlight: bool = False,
        preserve_html_tags: bool = False,
    ):
        """
        保存文本文件（新的简化结构）
        Args:
            stage: 阶段名称（如 stage1_viewpoint_formation）
            agent_name: 智能体名称或子目录（如 plaintiff_lawyer）
            filename: 文件名（如 原告诉求.txt）
            content: 文件内容
            as_markdown: 是否作为 markdown 文件保存
            highlight: 是否对法条、证据、案例进行高亮标注
            preserve_html_tags: 是否保留HTML格式标签
        """
        # 新结构：直接按阶段建立文件夹，不再区分 md/txt
        if agent_name:
            dir_path = os.path.join(self.session_dir, stage, agent_name)
        else:
            dir_path = os.path.join(self.session_dir, stage)
        os.makedirs(dir_path, exist_ok=True)
        
        # 根据 as_markdown 决定文件后缀
        target_filename = filename
        if as_markdown and not filename.lower().endswith(".md"):
            target_filename = os.path.splitext(filename)[0] + ".md"
        elif not as_markdown and not filename.lower().endswith(".txt") and not filename.lower().endswith(".csv"):
            # 如果不是 markdown 且没有 .txt 或 .csv 后缀，添加 .txt
            target_filename = os.path.splitext(filename)[0] + ".txt"

        # 判断是否为书状文件，需要保留HTML格式标签
        is_legal_document = any(keyword in filename for keyword in ["起诉状", "答辩状", "判决书"])
        should_preserve_html = preserve_html_tags or is_legal_document

        # 清理内容：根据文件类型决定是否保留HTML格式标签
        if should_preserve_html:
            from utils.clean_markdown import clean_color_codes
            import re
            final_content = clean_color_codes(content)
            final_content = re.sub(r'\n{3,}', '\n\n', final_content)
            lines = [line.rstrip() for line in final_content.split('\n')]
            final_content = '\n'.join(lines)
            if final_content and not final_content.endswith('\n'):
                final_content += '\n'
            final_content = final_content.strip()
        else:
            final_content = clean_markdown(content)
        
        # 如果是答辩状且是JSON格式，转换为Markdown
        if "答辩" in filename and final_content.strip().startswith("{"):
            final_content = convert_json_to_markdown(final_content, "被告答辩状")

        file_path = os.path.join(dir_path, target_filename)
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(final_content)
            file_size = os.path.getsize(file_path)
            content_length = len(final_content.encode('utf-8'))
            if file_size != content_length:
                print(f"⚠️ 警告：文件大小不匹配！期望：{content_length} 字节，实际：{file_size} 字节")
            print(f"已保存：{file_path} (大小: {file_size} 字节)")
        except Exception as e:
            print(f"❌ 保存文件时出错：{file_path}")
            print(f"错误信息：{str(e)}")
            raise
    
    def save_json(self, stage: str, filename: str, data: Dict or List):
        """
        保存JSON文件
        Args:
            stage: 阶段名称
            filename: 文件名
            data: 要保存的数据
        """
        dir_path = os.path.join(self.session_dir, stage)
        os.makedirs(dir_path, exist_ok=True)
        
        file_path = os.path.join(dir_path, filename)
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        print(f"已保存：{file_path}")
    
    def save_agent_history(self, stage: str, agent_name: str, history: List[Dict]):
        """
        保存智能体对话历史
        Args:
            stage: 阶段名称
            agent_name: 智能体名称
            history: 对话历史列表
        """
        lines: List[str] = ["# 对话历史"]
        if history:
            for idx, entry in enumerate(history, 1):
                role = entry.get("role", "未知角色")
                content = entry.get("content", "")
                lines.append(f"## 第{idx}条 - {role}")
                lines.append(content if content else "（无内容）")
        else:
            lines.append("（暂无历史记录）")

        txt_content = "\n\n".join(lines)
        self.save_text(stage, agent_name, f"{agent_name}_对话历史.txt", txt_content, as_markdown=False, highlight=False)
    
    def get_session_dir(self) -> str:
        """获取当前会话目录"""
        return self.session_dir

