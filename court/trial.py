"""庭审流程控制"""
import os
import re
import sys
from io import StringIO
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Set
from agents.plaintiff_lawyer import PlaintiffLawyer
from agents.defendant_lawyer import DefendantLawyer
from agents.judge import Judge
from rag.retriever import LawRetriever
import json

# 导入自定义 LLM 客户端
from config.custom_llm import create_plaintiff_llm, create_defendant_llm


# Add imports if needed
from utils.prompt_loader import load_prompts  # Assume this exists or add
from utils.data_loader import load_docx, load_text_file  # Assume
from utils.evidence_parser import (
    parse_evidence_docx,
    format_evidence_markdown,
    format_evidence_group_markdown,
    normalize_presented_by,
)


class Trial:
    """庭审流程控制器"""

    SIMILARITY_THRESHOLD = 0.65
    MAX_REGENERATE_ATTEMPTS = 3
    
    def __init__(self, law_retriever: LawRetriever, case_facts_path: str, evidence_path: str, file_saver=None, 
                 plaintiff_model: Optional[str] = None, plaintiff_api_key: Optional[str] = None, plaintiff_base_url: Optional[str] = None,
                 defendant_model: Optional[str] = None, defendant_api_key: Optional[str] = None, defendant_base_url: Optional[str] = None,
                 judge_model: Optional[str] = None, judge_api_key: Optional[str] = None, judge_base_url: Optional[str] = None,
                 defendant_custom_llm: Optional[any] = None,  # 支持传入自定义被告 LLM
                 message_callback: Optional[callable] = None,
                 run_until_stage: int = 5):
        self.law_retriever = law_retriever
        self.file_saver = file_saver  # 文件保存器
        self.message_callback = message_callback  # 消息回调函数，用于实时推送消息
        
        # 获取 prompt 文件路径（使用相对路径）
        import os
        base_dir = os.path.dirname(os.path.dirname(__file__))
        prompt_path = os.path.join(base_dir, "data", "prompt1107.json")
        self.prompts = load_prompts(prompt_path)  # Load new prompts first
        
        # 保存模型名称用于记录
        self.plaintiff_model_name = plaintiff_model or "默认模型"
        self.defendant_model_name = defendant_model or "默认模型"
        self.judge_model_name = judge_model or "默认模型"
        
        # 创建自定义的 LLM 客户端用于原告律师和被告律师
        plaintiff_custom_llm = create_plaintiff_llm()
        defendant_custom_llm = create_defendant_llm()
        
        self.plaintiff_lawyer = PlaintiffLawyer(law_retriever, self.prompts, 
                                                 custom_llm=plaintiff_custom_llm)
        self.defendant_lawyer = DefendantLawyer(law_retriever, self.prompts,
                                                 custom_llm=defendant_custom_llm)
        self.judge = Judge(law_retriever, self.prompts,
                           model=judge_model, api_key=judge_api_key, base_url=judge_base_url)
        
        # 检查并加载案件事实
        if not os.path.exists(case_facts_path):
            raise FileNotFoundError(f"案件事实文件不存在: {case_facts_path}")
        self.case_facts = load_docx(case_facts_path)
        
        # 从JSON文件加载证据数据
        from utils.evidence_parser import load_evidence_list
        self.evidence_list = load_evidence_list(evidence_path)
        
        # 从证据列表生成文本内容
        evidence_lines = []
        for ev in self.evidence_list:
            ev_id = ev.get('id', '')
            ev_name = ev.get('name', '')
            ev_source = ev.get('source', '')
            ev_content = ev.get('content', '')
            evidence_lines.append(f"{ev_id}. {ev_name}（提供方：{ev_source}）\n{ev_content}")
        self.evidence = '\n\n'.join(evidence_lines)
        
        evidence_catalog_path = '/Users/wuyuru/Desktop/工作/大模型博弈/agentcourt/data/evidence_raw.txt'
        self.evidence_catalog = load_text_file(evidence_catalog_path)
        if self.evidence_catalog:
            self.evidence_full = (
                f"{self.evidence}\n\n=== 证据清单（源自 @evidence_raw.txt）===\n{self.evidence_catalog}"
            )
        else:
            self.evidence_full = self.evidence
        
        # 打印加载的证据数量用于调试
        print(f"✓ 初始化时加载了 {len(self.evidence_list)} 条证据")

        # 记录已出示的证据组数量，便于生成递增的证据组编号
        self.plaintiff_group_index = 0
        self.defendant_group_index = 0

        # 使用新生成的模板文件（1205版本）
        base_dir = os.path.dirname(os.path.dirname(__file__))
        self.plaintiff_template_path = os.path.join(base_dir, "data", "起诉状模板-1205.md")
        self.defendant_template_path = os.path.join(base_dir, "data", "民事答辩状模板-1205.md")
        self.judgment_template_path = os.path.join(base_dir, "data", "民事判决书模板-1205.md")
        self.plaintiff_template = self._load_template(self.plaintiff_template_path)
        self.defendant_template = self._load_template(self.defendant_template_path)
        self.judgment_template = load_text_file(self.judgment_template_path)
        
        self.case_background = ""
        self.plaintiff_claim = ""
        self.plaintiff_claim_markdown = ""
        self.plaintiff_complaint = ""
        self.defendant_response = ""
        self.dispute_points = ""
        self.dispute_point_list = []
        self.debate_history = []  # 辩论历史
        self.trial_history = []  # 完整庭审历史
        # 注意：不要重置 self.evidence_list，它已经在上面加载了
        self.evidence_investigation_history = []  # 证据调查历史
    
    # 辅助方法
    def _format_claim_markdown(self, claim_text: str) -> str:
        lines = ["# 原告诉求"]
        if not claim_text:
            lines.append("（暂无内容）")
            return "\n\n".join(lines)

        try:
            data = json.loads(claim_text)
        except json.JSONDecodeError:
            data = None

        if isinstance(data, dict):
            document_type = data.get("document_type")
            if document_type:
                lines.append(f"## 文书类型\n{document_type}")

            case_type = data.get("case_type_analysis")
            if case_type:
                lines.append(f"## 案件类型分析\n{case_type}")

            claims = data.get("claims")
            if isinstance(claims, list) and claims:
                lines.append("## 诉讼请求")
                for idx, item in enumerate(claims, 1):
                    lines.append(f"{idx}. {item}")

            facts = data.get("facts_and_reasons")
            if facts:
                lines.append(f"## 事实与理由\n{facts}")
        else:
            lines.append("## 正文")
            lines.append(claim_text.strip())

        return "\n\n".join(lines)

    @staticmethod
    def _remove_evidence_form(text: str) -> str:
        """删除举证陈述中的证据形式说明和书状格式内容"""
        if not text:
            return text
        
        lines = text.split('\n')
        filtered_lines = []
        skip_section = False
        
        for i, line in enumerate(lines):
            line_stripped = line.strip()
            
            # 跳过包含"形式："的行（可能包含各种形式说明，如"形式：书证（复印件）"、"形式：书证"等）
            if line_stripped.startswith('形式：') or '形式：' in line:
                continue
            
            # 删除书状格式的开头部分
            if ('尊敬的审判长' in line_stripped or '尊敬的审判员' in line_stripped or
                '作为本案' in line_stripped and '代理人' in line_stripped and '现依法向法庭出示证据' in line_stripped):
                skip_section = True
                continue
            
            # 删除"出示证据清单"相关行
            if '出示证据清单' in line_stripped or line_stripped.startswith('出示证据清单'):
                continue
            
            # 如果正在跳过书状格式部分，检查是否遇到实际证据内容
            if skip_section:
                # 如果遇到证据编号、证据组、或实际证据内容，结束跳过
                if (line_stripped.startswith('证据') and ('：' in line_stripped or ':' in line_stripped) or
                    '证据组' in line_stripped or '出示证据：证明目的：' in line_stripped):
                    skip_section = False
                    filtered_lines.append(line)
                    continue
                else:
                    # 继续跳过
                    continue
            
            # 删除书状格式的结尾部分
            if ('以上证据原件均已备齐' in line_stripped or
                '恳请法庭依法予以采信' in line_stripped or
                '请求法庭对该组证据予以采信' in line_stripped or
                line_stripped.startswith('代理人：') or
                '执业律师事务所' in line_stripped or
                (line_stripped.startswith('日期：') and len(line_stripped) < 30) or
                line_stripped == '（签名）'):
                continue
            
            filtered_lines.append(line)
        
        return '\n'.join(filtered_lines)
    
    @staticmethod
    def _remove_future_evidence_notice(text: str) -> str:
        """删除举证陈述中的后续举证预告相关内容"""
        if not text:
            return text
        
        lines = text.split('\n')
        filtered_lines = []
        skip_section = False
        
        for i, line in enumerate(lines):
            # 检测"后续举证预告"的开始（包括各种形式的证据预告）
            if ('后续举证预告' in line or '后续举证' in line or 
                '下一步拟出示' in line or '下一步拟' in line or
                '证据预告' in line or '预告' in line and '证据' in line or
                '将在下一阶段申请' in line or '申请法院依职权调取' in line or
                '下一组拟出示' in line or '下一步' in line and '出示' in line):
                skip_section = True
                continue
            
            # 如果正在跳过部分
            if skip_section:
                line_stripped = line.strip()
                # 检查是否遇到总结性词语或分隔线，表示后续举证预告部分结束
                if (line_stripped.startswith('---') or 
                    line_stripped.startswith('综上') or 
                    line_stripped.startswith('请求') or 
                    line_stripped.startswith('现申请') or
                    line_stripped.startswith('（代理人') or
                    line_stripped.startswith('原告') and '委托' in line_stripped or
                    line_stripped.startswith('被告') and '委托' in line_stripped):
                    # 如果是分隔线，检查下一行
                    if line_stripped.startswith('---'):
                        if i + 1 < len(lines):
                            next_line = lines[i + 1].strip()
                            # 如果下一行是总结性词语，结束跳过并保留分隔线
                            if next_line.startswith('综上') or next_line.startswith('请求') or next_line.startswith('现申请'):
                                skip_section = False
                                filtered_lines.append(line)  # 保留分隔线
                                continue
                    else:
                        # 遇到总结性词语，结束跳过并保留这一行
                        skip_section = False
                        filtered_lines.append(line)
                        continue
                else:
                    # 继续跳过
                    continue
            
            filtered_lines.append(line)
        
        return '\n'.join(filtered_lines)
    
    @staticmethod
    def _remove_noise_numbers(text: str) -> str:
        """移除模型偶发输出的纯数字行，避免污染记录"""
        if not text:
            return text
        cleaned_lines = []
        for line in text.split('\n'):
            stripped = line.strip()
            # 纯数字行（如截断的身份证号、日期碎片）直接丢弃
            if re.fullmatch(r"\d+", stripped):
                continue
            cleaned_lines.append(line)
        return '\n'.join(cleaned_lines)
    
    @staticmethod
    def _remove_system_process_logs(text: str) -> str:
        """删除系统流程日志（如'正在决定是否对质证意见进行回应...'等）"""
        if not text:
            return text
        
        import re
        lines = text.split('\n')
        filtered_lines = []
        
        # 定义需要过滤的系统流程日志模式（使用更宽泛的匹配）
        system_log_patterns = [
            r'【.*?】正在决定是否对质证意见进行回应',
            r'【.*?】决定对质证意见进行回应',
            r'【.*?】决定不对质证意见进行回应',
            r'【.*?】正在回应质证意见',
            r'【法官】正在监控发言质量',
            r'【.*?】正在决定是否进行质证',
            r'【.*?】正在决定是否.*?\.\.\.',
            r'【.*?】正在.*?\.\.\.',  # 匹配所有"正在......"格式的日志
        ]
        
        for line in lines:
            line_stripped = line.strip()
            should_skip = False
            for pattern in system_log_patterns:
                # 使用search而不是match，因为可能前面有空格或其他字符
                if re.search(pattern, line_stripped):
                    should_skip = True
                    break
            if not should_skip:
                filtered_lines.append(line)
        
        return '\n'.join(filtered_lines)
    
    @staticmethod
    def _remove_emojis(text: str) -> str:
        """删除文本中的表情符号和特殊符号"""
        if not text:
            return text
        
        import re
        # 删除常见的表情符号和特殊符号
        # 包括：✓、✗、✅、❌、⚠、😀-🙏、以及其他Unicode表情符号范围
        emoji_pattern = re.compile(
            "["
            "\U0001F600-\U0001F64F"  # 表情符号
            "\U0001F300-\U0001F5FF"  # 符号和象形文字
            "\U0001F680-\U0001F6FF"  # 交通和地图符号
            "\U0001F1E0-\U0001F1FF"  # 旗帜
            "\U00002702-\U000027B0"  # 装饰符号
            "\U000024C2-\U0001F251"  # 封闭字符
            "\u2600-\u26FF"  # 杂项符号
            "\u2700-\u27BF"  # 装饰符号
            "\uFE00-\uFE0F"  # 变体选择器
            "\u203C\u2049\u2122\u2139\u2194-\u2199\u21A9\u21AA\u231A\u231B\u2328\u23CF\u23E9-\u23F3\u23F8-\u23FA\u24C2\u25AA\u25AB\u25B6\u25C0\u25FB-\u25FE\u2600-\u2604\u260E\u2611\u2614\u2615\u2618\u261D\u2620\u2622\u2623\u2626\u262A\u262E\u262F\u2638-\u263A\u2640\u2642\u2648-\u2653\u2660\u2663\u2665\u2666\u2668\u267B\u267F\u2692-\u2697\u2699\u269B\u269C\u26A0\u26A1\u26AA\u26AB\u26B0\u26B1\u26BD\u26BE\u26C4\u26C5\u26C8\u26CE\u26CF\u26D1\u26D3\u26D4\u26E9\u26EA\u26F0-\u26F5\u26F7-\u26FA\u26FD\u2702\u2705\u2708-\u270D\u270F\u2712\u2714\u2716\u271D\u2721\u2728\u2733\u2734\u2744\u2747\u274C\u274E\u2753-\u2755\u2757\u2763\u2764\u2795-\u2797\u27A1\u27B0\u27BF\u2934\u2935\u2B05-\u2B07\u2B1B\u2B1C\u2B50\u2B55\u3030\u303D\u3297\u3299\u00A9\u00AE\u203C\u2049\u2122\u2139\u2194-\u2199\u21A9\u21AA\u231A\u231B\u2328\u23CF\u23E9-\u23F3\u23F8-\u23FA\u24C2\u25AA\u25AB\u25B6\u25C0\u25FB-\u25FE\u2600-\u2604\u260E\u2611\u2614\u2615\u2618\u261D\u2620\u2622\u2623\u2626\u262A\u262E\u262F\u2638-\u263A\u2640\u2642\u2648-\u2653\u2660\u2663\u2665\u2666\u2668\u267B\u267F\u2692-\u2697\u2699\u269B\u269C\u26A0\u26A1\u26AA\u26AB\u26B0\u26B1\u26BD\u26BE\u26C4\u26C5\u26C8\u26CE\u26CF\u26D1\u26D3\u26D4\u26E9\u26EA\u26F0-\u26F5\u26F7-\u26FA\u26FD\u2702\u2705\u2708-\u270D\u270F\u2712\u2714\u2716\u271D\u2721\u2728\u2733\u2734\u2744\u2747\u274C\u274E\u2753-\u2755\u2757\u2763\u2764\u2795-\u2797\u27A1\u27B0\u27BF\u2934\u2935\u2B05-\u2B07\u2B1B\u2B1C\u2B50\u2B55\u3030\u303D\u3297\u3299"
            "✓✗✅❌⚠"
            "]+",
            flags=re.UNICODE
        )
        return emoji_pattern.sub('', text)
    
    @staticmethod
    def _remove_already_presented_evidence(text: str, current_evidence_ids: List[int], presented_evidence_ids: List[int]) -> str:
        """
        从举证陈述中移除已出示证据的信息，只保留当前要出示的证据信息
        
        Args:
            text: 举证陈述文本
            current_evidence_ids: 当前要出示的证据ID列表
            presented_evidence_ids: 已出示的证据ID列表
        
        Returns:
            清理后的文本，只包含当前要出示的证据信息
        """
        if not text:
            return text
        
        import re
        
        # 找出需要移除的证据ID（已出示但不在当前要出示的列表中）
        evidence_ids_to_remove = [eid for eid in presented_evidence_ids if eid not in current_evidence_ids]
        
        if not evidence_ids_to_remove:
            # 没有需要移除的证据，直接返回
            return text
        
        lines = text.split('\n')
        filtered_lines = []
        skip_section = False
        current_evidence_id = None
        
        for i, line in enumerate(lines):
            line_stripped = line.strip()
            
            # 检查是否是证据编号行（如"证据1："、"证据2："等）
            for eid in evidence_ids_to_remove:
                if line_stripped.startswith(f'证据{eid}') and (':' in line_stripped or '：' in line_stripped):
                    # 找到要移除的证据，开始跳过这个证据的所有内容
                    skip_section = True
                    current_evidence_id = eid
                    break
            
            # 如果正在跳过某个证据的内容
            if skip_section:
                # 检查是否遇到下一个证据（当前要出示的证据或其他要移除的证据）
                found_next_evidence = False
                for eid in current_evidence_ids:
                    if line_stripped.startswith(f'证据{eid}') and (':' in line_stripped or '：' in line_stripped):
                        # 遇到当前要出示的证据，停止跳过
                        skip_section = False
                        current_evidence_id = None
                        filtered_lines.append(line)
                        found_next_evidence = True
                        break
                
                if found_next_evidence:
                    continue
                
                # 检查是否遇到其他要移除的证据
                for eid in evidence_ids_to_remove:
                    if eid != current_evidence_id and line_stripped.startswith(f'证据{eid}') and (':' in line_stripped or '：' in line_stripped):
                        # 切换到另一个要移除的证据
                        current_evidence_id = eid
                        continue
                
                # 检查是否遇到证据组行（可能包含多个证据）
                if '证据组' in line_stripped:
                    # 检查证据组中是否包含要移除的证据
                    has_removed_evidence = False
                    for eid in evidence_ids_to_remove:
                        if f'证据{eid}' in line_stripped:
                            has_removed_evidence = True
                            break
                    
                    if has_removed_evidence:
                        # 如果证据组中包含要移除的证据，需要修改证据组行
                        # 只保留当前要出示的证据
                        evidence_labels = []
                        for eid in current_evidence_ids:
                            if f'证据{eid}' in line_stripped:
                                evidence_labels.append(f'证据{eid}')
                        
                        if evidence_labels:
                            # 替换证据组行，只保留当前要出示的证据
                            new_line = line
                            for eid in evidence_ids_to_remove:
                                # 移除要删除的证据标签（更精确的匹配）
                                # 匹配"证据X、"、"证据X，"、"证据X"（在行尾或后面跟其他证据）
                                new_line = re.sub(rf'证据{eid}[、，,]', '', new_line)
                                new_line = re.sub(rf'[、，,]证据{eid}(?=[、，,]|$)', '', new_line)
                                new_line = re.sub(rf'^证据{eid}[、，,]', '', new_line)
                                new_line = re.sub(rf'证据{eid}$', '', new_line)
                            # 清理多余的顿号和逗号
                            new_line = re.sub(r'[、，,]{2,}', '、', new_line)
                            new_line = re.sub(r'^[、，,]+', '', new_line)
                            new_line = re.sub(r'[、，,]+$', '', new_line)
                            # 如果证据组行变成空或只有"证据组X："，跳过这一行
                            if new_line.strip() and not re.match(r'^证据组[一二三四五六七八九十]+[：:]?\s*$', new_line.strip()):
                                filtered_lines.append(new_line)
                            skip_section = False
                            current_evidence_id = None
                        else:
                            # 如果证据组中所有证据都要移除，跳过这一行
                            skip_section = False
                            current_evidence_id = None
                    else:
                        # 证据组中不包含要移除的证据，保留这一行
                        skip_section = False
                        current_evidence_id = None
                        filtered_lines.append(line)
                    continue
                
                # 继续跳过当前证据的内容
                continue
            
            # 保留当前行
            filtered_lines.append(line)
        
        result = '\n'.join(filtered_lines)
        # 清理多余的空白行
        result = re.sub(r'\n{3,}', '\n\n', result)
        return result.strip()
    
    def _extract_first_evidence_group_ids(self, text: str) -> List[int]:
        """
        从包含多组证据的文本中，提取第一组证据的所有ID
        
        Args:
            text: 可能包含多组证据的文本
            
        Returns:
            第一组证据的ID列表
        """
        if not text:
            return []
        
        import re
        
        # 查找第一个"证据组"行或第一个包含多个证据ID的行
        lines = text.split('\n')
        for line in lines:
            line_stripped = line.strip()
            
            # 检查是否是证据组行（包含"证据组"关键字）
            if "证据组" in line_stripped:
                # 提取这一行中的所有证据ID
                evidence_pattern = r'证据(\d+)'
                matches = re.findall(evidence_pattern, line_stripped)
                evidence_ids = []
                for match in matches:
                    try:
                        evidence_ids.append(int(match))
                    except ValueError:
                        pass
                if evidence_ids:
                    return evidence_ids
            
            # 如果没有"证据组"关键字，检查是否包含多个证据ID（用顿号、逗号等分隔）
            # 例如："证据1、证据2、证据3"
            if "证据" in line_stripped and ("、" in line_stripped or "，" in line_stripped or "," in line_stripped):
                evidence_pattern = r'证据(\d+)'
                matches = re.findall(evidence_pattern, line_stripped)
                evidence_ids = []
                for match in matches:
                    try:
                        evidence_ids.append(int(match))
                    except ValueError:
                        pass
                if len(evidence_ids) > 1:  # 如果找到多个证据ID，说明是一组证据
                    return evidence_ids
        
        # 如果没有找到证据组，尝试查找第一个单独的证据ID
        for line in lines:
            line_stripped = line.strip()
            if "证据" in line_stripped:
                evidence_pattern = r'证据(\d+)'
                matches = re.findall(evidence_pattern, line_stripped)
                if matches:
                    try:
                        return [int(matches[0])]  # 返回第一个找到的证据ID
                    except ValueError:
                        pass
        
        return []
    
    def _extract_single_evidence_group(self, text: str, evidence_ids: List[int]) -> str:
        """
        从包含多组证据的文本中，只提取与当前evidence_ids匹配的那一组证据
        
        Args:
            text: 可能包含多组证据的文本
            evidence_ids: 当前要出示的证据ID列表
            
        Returns:
            只包含当前证据组的文本
        """
        if not text or not evidence_ids:
            return text
        
        import re
        
        # 如果文本中没有"证据组"关键字，检查是否包含多个证据组的内容
        # 如果包含多个"出示证据："，说明可能包含多组证据
        if "证据组" not in text:
            # 检查是否包含多个"出示证据："标记
            if text.count("出示证据") > 1:
                # 包含多个证据组，需要提取第一个
                lines = text.split('\n')
                extracted_lines = []
                found_first_group = False
                for i, line in enumerate(lines):
                    if "出示证据" in line.strip() and not found_first_group:
                        found_first_group = True
                        extracted_lines.append(line)
                    elif found_first_group:
                        # 检查是否遇到下一个"出示证据"（表示第一组结束）
                        if "出示证据" in line.strip() and i > 0:
                            break
                        extracted_lines.append(line)
                if extracted_lines:
                    result = '\n'.join(extracted_lines)
                    result = re.sub(r'\n{3,}', '\n\n', result)
                    return result.strip()
            return text
        
        lines = text.split('\n')
        extracted_lines = []
        in_target_group = False
        found_target_group = False
        
        # 将evidence_ids转换为集合以便快速查找
        target_ids_set = set(evidence_ids)
        
        for i, line in enumerate(lines):
            line_stripped = line.strip()
            
            # 检查是否是证据组行
            if "证据组" in line_stripped:
                # 提取这一行中的所有证据ID
                evidence_ids_in_line = []
                for eid in evidence_ids:
                    if f"证据{eid}" in line_stripped:
                        evidence_ids_in_line.append(eid)
                
                # 检查这一行是否包含所有目标证据ID，且不包含其他证据ID
                line_evidence_ids = set()
                # 提取这一行中的所有证据ID（使用正则表达式）
                import re
                evidence_pattern = r'证据(\d+)'
                matches = re.findall(evidence_pattern, line_stripped)
                for match in matches:
                    try:
                        line_evidence_ids.add(int(match))
                    except ValueError:
                        pass
                
                # 检查这一行是否完全匹配目标证据ID集合
                if line_evidence_ids == target_ids_set:
                    # 找到目标证据组
                    in_target_group = True
                    found_target_group = True
                    extracted_lines.append(line)
                    continue
                else:
                    # 不是目标证据组
                    if found_target_group:
                        # 已经找到并提取完目标组，可以停止
                        break
                    in_target_group = False
                    continue
            
            # 如果在目标组中，继续提取
            if in_target_group:
                extracted_lines.append(line)
                # 检查是否遇到下一个证据组（表示当前组结束）
                if i + 1 < len(lines):
                    next_line = lines[i + 1].strip()
                    if "证据组" in next_line or (next_line.startswith("出示证据") and i > 0):
                        # 遇到下一个证据组或新的出示证据，停止提取
                        break
        
        # 如果没有找到目标组，尝试查找包含所有目标证据ID的段落
        if not found_target_group:
            # 重新扫描，查找包含所有目标证据ID的连续段落
            for i, line in enumerate(lines):
                line_stripped = line.strip()
                # 检查这一行是否包含所有目标证据ID
                contains_all = True
                for eid in evidence_ids:
                    if f"证据{eid}" not in line_stripped:
                        contains_all = False
                        break
                
                if contains_all:
                    # 找到包含所有目标证据的行，提取从这一行到下一个"证据组"或"出示证据"之间的内容
                    extracted_lines.append(line)
                    for j in range(i + 1, len(lines)):
                        next_line = lines[j].strip()
                        if "证据组" in next_line or (next_line.startswith("出示证据") and j > i + 1):
                            break
                        extracted_lines.append(lines[j])
                    break
        
        # 如果还是没有找到，返回包含第一个目标证据ID的段落
        if not extracted_lines:
            for i, line in enumerate(lines):
                if f"证据{evidence_ids[0]}" in line:
                    extracted_lines.append(line)
                    # 提取后续行直到遇到下一个证据组或出示证据
                    for j in range(i + 1, len(lines)):
                        next_line = lines[j].strip()
                        if "证据组" in next_line or (next_line.startswith("出示证据") and j > i + 1):
                            break
                        extracted_lines.append(lines[j])
                    break
        
        result = '\n'.join(extracted_lines) if extracted_lines else text
        # 清理多余的空白行
        result = re.sub(r'\n{3,}', '\n\n', result)
        return result.strip()
    
    def _format_cross_examination_opinion(self, cross_exam_result: Dict, evidence_ids: List[int]) -> str:
        """
        格式化质证意见，按照新的格式输出：合法性->真实性->关联性->证明力，不包含综合质证意见

        Args:
            cross_exam_result: 质证结果字典
            evidence_ids: 被质证的证据ID列表

        Returns:
            格式化后的质证意见文本
        """
        lines = []

        # 提取各个部分
        authenticity = cross_exam_result.get('authenticity', '')
        legality = cross_exam_result.get('legality', '')
        relevance = cross_exam_result.get('relevance', '')
        probative_value = cross_exam_result.get('probative_value', '')
        cross_examination_opinion = cross_exam_result.get('cross_examination_opinion', '')

        # 如果已经有完整的格式化文本，直接使用
        if cross_examination_opinion and ('真实性' in cross_examination_opinion or '合法性' in cross_examination_opinion):
            return cross_examination_opinion

        # 按照新的格式构建：合法性->真实性->关联性->证明力
        # 合法性
        if legality:
            lines.append(f"合法性：{legality}")
        else:
            lines.append("合法性：认可")

        # 真实性
        if authenticity:
            lines.append(f"真实性：{authenticity}")
        else:
            lines.append("真实性：认可")

        # 关联性
        if relevance:
            lines.append(f"关联性：{relevance}")
        else:
            lines.append("关联性：认可")

        # 证明力
        if probative_value:
            lines.append(f"证明力：{probative_value}")
        else:
            lines.append("证明力：认可")

        return "\n".join(lines)
    
    @staticmethod
    def _remove_json_blocks(text: str) -> str:
        """删除文本中的JSON格式块（以{开头，以}结尾的完整JSON对象）"""
        if not text:
            return text
        
        import re
        import json
        
        # 按行处理，识别并移除JSON块
        lines = text.split('\n')
        result_lines = []
        in_json_block = False
        json_lines = []
        brace_count = 0
        
        for line in lines:
            stripped = line.strip()
            
            # 检查是否是JSON块的开始（以{开头，且不在JSON块中）
            if stripped.startswith('{') and not in_json_block:
                in_json_block = True
                json_lines = [line]
                # 计算这一行的大括号平衡
                brace_count = line.count('{') - line.count('}')
                
                # 如果这一行就完成了JSON块（闭合了所有大括号）
                if brace_count == 0:
                    # 尝试解析这一行是否为有效JSON
                    try:
                        json.loads(stripped)
                        # 是有效JSON，跳过这一行
                        in_json_block = False
                        json_lines = []
                        continue
                    except (json.JSONDecodeError, ValueError):
                        # 不是有效JSON，保留这一行
                        result_lines.append(line)
                        in_json_block = False
                        json_lines = []
                continue
            
            if in_json_block:
                json_lines.append(line)
                # 累计大括号数量（使用原始行，保留所有字符）
                brace_count += line.count('{') - line.count('}')
                
                # 如果大括号已经平衡，说明JSON块结束
                if brace_count == 0:
                    # 尝试解析是否为有效JSON
                    json_text = '\n'.join(json_lines).strip()
                    try:
                        json.loads(json_text)
                        # 是有效JSON，跳过这些行
                        in_json_block = False
                        json_lines = []
                        continue
                    except (json.JSONDecodeError, ValueError):
                        # 不是有效JSON，保留这些行
                        result_lines.extend(json_lines)
                        in_json_block = False
                        json_lines = []
                continue
            
            # 不在JSON块中，保留这一行
            result_lines.append(line)
        
        # 如果最后还在JSON块中，保留剩余的行（可能是未完成的JSON）
        if in_json_block and json_lines:
            result_lines.extend(json_lines)
        
        result = '\n'.join(result_lines)
        
        # 清理多余的空行（JSON块移除后可能留下的空行）
        result = re.sub(r'\n{3,}', '\n\n', result)
        
        return result
    
    @staticmethod
    def _remove_empty_role_lines(text: str) -> str:
        """移除内容为'无'的角色行（如'法定代表人：无'、'委托代理人：无'等）
        
        根据法律文书规范，如果没有对应角色，应该直接不填写该行，而不是写'无'
        """
        if not text:
            return text
        
        import re
        
        lines = text.split('\n')
        result_lines = []
        
        # 匹配需要过滤的模式：XXX：无 或 XXX：无。
        # 包括：法定代表人、委托代理人、法定代理人、第三人等
        empty_role_pattern = re.compile(
            r'^\s*(法定代表人|委托代理人|法定代理人|第三人)\s*[：:]\s*(无|无。|不详|不适用|N/A|-)\s*\.?\s*$'
        )
        
        for line in lines:
            # 如果这一行匹配"XXX：无"模式，跳过它
            if empty_role_pattern.match(line.strip()):
                continue
            result_lines.append(line)
        
        result = '\n'.join(result_lines)
        
        # 清理可能留下的多余空行
        result = re.sub(r'\n{3,}', '\n\n', result)
        
        return result

    def _build_presentation_text(
        self,
        role: str,
        presentation_content: str,
        presentation_result: Dict,
        evidence_ids: List[int],
        group_index: Optional[int] = None,
    ) -> str:
        """统一生成简洁举证文本：只保留出示证据+证明目的，不展开摘要/细目。"""
        # 无论模型返回什么内容，都统一为固定格式，避免逐条内容摘要
        purpose = presentation_result.get("purpose", "")
        if not purpose or purpose == "待说明" or purpose.strip() == "":
            purpose = "该组证据用于证明案件相关事实"

        lines = [f"【{role}】出示证据", ""]

        # 如果有group_index，说明需要按组格式显示（即使单条证据）
        if group_index is not None:
            evidence_labels = "、".join([f"证据{eid}" for eid in evidence_ids])
            group_label = f"证据组{self._to_chinese_numeral(group_index)}：{evidence_labels}"
            lines.append(group_label)
        elif len(evidence_ids) > 1:
            # 多证据但没有group_index的情况（不应该发生，但作为兜底）
            evidence_labels = "、".join([f"证据{eid}" for eid in evidence_ids])
            lines.append(f"证据组：{evidence_labels}")
        else:
            # 单条证据且不需要组格式
            eid = evidence_ids[0]
            evidence_name = next(
                (ev.get("name", f"证据{eid}") for ev in self.evidence_list if ev.get("id") == eid),
                f"证据{eid}",
            )
            lines.append(f"证据{eid}：{evidence_name}")

        lines.append("")
        lines.append(f"证明目的：{purpose}")

        return "\n".join(lines)

    def _get_evidence_content_summary(self, evidence_id: int) -> str:
        """获取证据内容摘要，用于兜底生成举证陈述"""
        ev = next((e for e in self.evidence_list if e.get("id") == evidence_id), None)
        if not ev:
            return ""
        summary = ev.get("summary") or ev.get("content") or ev.get("name") or ""
        return str(summary).strip()

    @staticmethod
    def _shorten_acknowledge(text: str) -> str:
        """
        将"认可该证据的真实性"之类的表述简化为"认可"，
        仅在文本以"认可"开头且未出现"不认可"时生效。
        """
        if not text:
            return text
        stripped = text.strip()
        if stripped.startswith("不认可"):
            return stripped
        if stripped.startswith("认可"):
            return "认可"
        return stripped
    
    @staticmethod
    @staticmethod
    def _to_chinese_numeral(number: int) -> str:
        """将 0-10 的整数转换为中文数字，超出范围时返回原数字字符串"""
        mapping = {
            0: "零",
            1: "一",
            2: "二",
            3: "三",
            4: "四",
            5: "五",
            6: "六",
            7: "七",
            8: "八",
            9: "九",
            10: "十",
        }
        if isinstance(number, int) and number in mapping:
            return mapping[number]
        return str(number)

    def _format_round_markdown(
        self,
        point_index: int,
        focus_point: str,
        focus_round_num: int,
        global_round_num: int,
        record: Dict,
    ) -> str:
        focus_header = f"争论焦点{point_index}"
        lines = [focus_header]
        if focus_point:
            lines.append("焦点内容：")
            lines.append(f"{focus_point.strip()}")
        lines.append("")
        round_index_cn = self._to_chinese_numeral(focus_round_num)
        round_title = f"第{round_index_cn}轮辩论："
        lines.append(round_title)
        lines.append("")

        lines.append("【原告律师】")
        lines.append(record.get("plaintiff") or "（本轮原告未发言）")
        lines.append("")

        lines.append("【被告律师】")
        lines.append(record.get("defendant") or "（本轮被告未发言）")

        judge_notes = record.get("judge") or []
        if judge_notes:
            lines.append("")
            lines.append("【法官观点】")
            for note in judge_notes:
                lines.append(f"- {note}")

        system_notes = record.get("system") or []
        if system_notes:
            lines.append("")
            lines.append("【系统提示】")
            for note in system_notes:
                lines.append(f"- {note}")

        return "\n".join(lines)

    def _format_focus_summary_markdown(self, point_index: int, focus_point: str, focus_history: List[Dict], focus_end_reason: str) -> str:
        round_numbers = {
            entry.get("round")
            for entry in focus_history
            if entry.get("role") not in ("法官", "系统") and isinstance(entry.get("round"), int)
        }
        lines = [
            f"争论焦点 {point_index}",
            f"- 总轮次：{len(round_numbers)}",
            f"- 结束原因：{focus_end_reason}",
        ]
        if focus_point:
            lines.append(f"- 焦点内容：{focus_point.strip()}")
        lines.append("")
        lines.append("发言记录：")
        for entry in focus_history:
            role = entry.get("role", "未知")
            round_num = entry.get("round", "-")
            content = entry.get("content", "")
            round_label = (
                f"第{self._to_chinese_numeral(round_num)}轮"
                if isinstance(round_num, int)
                else f"第{round_num}轮"
            )
            lines.append(f"{round_label} - {role}")
            lines.append(content if content else "（无内容）")
        return "\n\n".join(lines)

    def _format_simple_markdown(self, title: str, body: str) -> str:
        content = body.strip() if body else ""
        if not content:
            content = "（暂无内容）"
        return f"# {title}\n{content}"

    def _format_dispute_points_markdown(self, dispute_text: str) -> str:
        lines = ["# 争议焦点"]
        if not dispute_text:
            lines.append("（暂无内容）")
            return "\n\n".join(lines)
        try:
            data = json.loads(dispute_text)
        except json.JSONDecodeError:
            data = None

        if isinstance(data, dict):
            disputes = data.get("dispute") or data.get("points") or data
            if isinstance(disputes, dict):
                for key, value in disputes.items():
                    lines.append(f"## {key}")
                    lines.append(str(value))
            elif isinstance(disputes, list):
                for idx, value in enumerate(disputes, 1):
                    lines.append(f"## 焦点 {idx}")
                    lines.append(str(value))
            else:
                lines.append(str(disputes))
        elif isinstance(data, list):
            for idx, item in enumerate(data, 1):
                lines.append(f"## 焦点 {idx}")
                lines.append(str(item))
        else:
            lines.append(dispute_text.strip())

        return "\n\n".join(lines)

    def _format_dispute_points_markdown_with_reasons(self, dispute_text: str) -> str:
        """格式化争议焦点为Markdown（包含理由的完整版本）"""
        if not dispute_text:
            return "# 争议焦点\n\n（暂无内容）"
        
        # 如果已经是包含理由的格式化文本，直接返回
        if "##" in dispute_text and ("**生成理由：**" in dispute_text or "生成理由" in dispute_text):
            return dispute_text
        
        # 如果是以"# 争议焦点"开头的Markdown，直接返回
        if dispute_text.strip().startswith("#"):
            return dispute_text
        
        # 否则包装为Markdown格式
        return f"# 争议焦点\n\n{dispute_text}"

    def _format_history_markdown(self, title: str, history: List[Dict]) -> str:
        lines = [f"# {title}"]
        if not history:
            lines.append("（暂无记录）")
            return "\n\n".join(lines)

        entry_idx = 0
        skipped_count = 0

        action_map = {
            "present": "举证",
            "decide_cross_examination": "决定是否质证",
            "cross_examine": "质证",
            "no_cross_examination": "不进行质证",
            "response_to_cross_exam": "对质证意见表态",
            "inquire": "询问",
            "admissibility_judgment": "证据采纳判断"
        }

        for entry in history:
            role = entry.get("role", "未知角色")
            action = entry.get("action", "")
            content = entry.get("content", "")
            evidence_ids = entry.get("evidence_ids", [])

            # 跳过原告诉求记录
            if role == "原告律师" and content and ("原告诉求" in content or content.startswith("原告诉求：")):
                skipped_count += 1
                continue

            # 跳过法官"无需介入"的记录，只保留法官实际介入的发言
            if role == "法官" and content and (content.startswith("无需介入") or content.startswith("无需介入：")):
                skipped_count += 1
                continue

            entry_idx += 1

            if action:
                action_cn = action_map.get(action, action)
                lines.append(f"## 第{entry_idx}条 - {role} - {action_cn}")
            else:
                lines.append(f"## 第{entry_idx}条 - {role}")

            # 清理content中的JSON格式块
            cleaned_content = self._remove_json_blocks(content)
            # 移除"XXX：无"这种无效的角色行
            cleaned_content = self._remove_empty_role_lines(cleaned_content)
            # 直接使用cleaned_content，保持原有的证据组格式
            lines.append(cleaned_content)

            # 注意：不再添加额外的证据组格式，因为content中已经包含了完整的证据组格式
            # 这样可以确保保存的完整庭审历史与终端显示一致

        if skipped_count > 0:
            lines.append(f"\n\n<!-- 已跳过 {skipped_count} 条记录（包括原告诉求记录和法官无需介入的记录） -->")

        result = "\n\n".join(lines)
        if len(result) < 100 and len(history) > 0:
            print(f"⚠️ 警告：格式化后的历史记录可能不完整！原始记录数: {len(history)}, 格式化后长度: {len(result)} 字符")

        return result

    def _format_judgment_markdown(self, judgment_text: str) -> str:
        if not judgment_text:
            return "# 判决书\n（暂无内容）"

        def render(node, level: int = 1):
            if isinstance(node, dict):
                for key, value in node.items():
                    header = "#" * min(level + 1, 6)
                    lines.append(f"{header} {key}")
                    render(value, level + 1)
            elif isinstance(node, list):
                if all(not isinstance(item, (dict, list)) for item in node):
                    for item in node:
                        lines.append(f"- {item}")
                else:
                    for idx, item in enumerate(node, 1):
                        header = "#" * min(level + 1, 6)
                        lines.append(f"{header} 项目 {idx}")
                        render(item, level + 1)
            else:
                lines.append(str(node))

        try:
            data = json.loads(judgment_text)
            lines = ["# 判决书"]
            render(data)
            return "\n\n".join(lines)
        except json.JSONDecodeError:
            stripped = judgment_text.strip()
            if stripped.startswith("#"):
                return stripped
            return f"# 判决书\n{stripped or '（暂无内容）'}"
    def stage1_viewpoint_formation(self) -> Dict:
        """
        阶段1：观点形成
        Args:
            case_background: 案件背景
        Returns:
            包含原告诉求、被告答辩、争议焦点的字典
        """
        print("=" * 80)
        
        # 输出模型配置信息
        print(f"\n🤖 模型配置：")
        print(f"  原告律师：{self.plaintiff_model_name}")
        print(f"  被告律师：{self.defendant_model_name}")
        print(f"  法官：{self.judge_model_name}")
        print()
        
        self.case_background = self.case_facts
        
        # 在trial_history开始处添加模型配置信息
        model_config_info = f"""模型配置：
- 原告律师：{self.plaintiff_model_name}
- 被告律师：{self.defendant_model_name}
- 法官：{self.judge_model_name}"""
        
        # 如果有消息回调，推送模型配置信息
        if self.message_callback:
            self.message_callback({
                "role": "系统",
                "content": model_config_info,
                "stage": "观点形成",
                "action": "model_config"
            })
        
        # 1. 原告直接生成《民事起诉状》（其中已包含诉讼请求）
        print("\n【原告律师】正在生成《民事起诉状》（含诉讼请求）...")
        plaintiff_result = self.plaintiff_lawyer.form_claim(
            self.case_facts,
            self.evidence_full
        )
        if isinstance(plaintiff_result, dict):
            self.plaintiff_complaint = plaintiff_result.get("complaint", "")
            # 诉讼请求直接以起诉状承载，不再单独输出
            self.plaintiff_claim = self.plaintiff_complaint
            self.plaintiff_claim_markdown = self.plaintiff_complaint
        else:
            # 如果模型未返回结构化结果，兜底为字符串形式的起诉状
            self.plaintiff_complaint = str(plaintiff_result)
            self.plaintiff_claim = self.plaintiff_complaint
            self.plaintiff_claim_markdown = self.plaintiff_complaint

        if self.plaintiff_complaint:
            print(f"\n《民事起诉状》：\n{self.plaintiff_complaint}\n")
            # 实时推送起诉状
            if self.message_callback:
                self.message_callback({
                    "role": "原告律师",
                    "content": self.plaintiff_complaint,
                    "stage": "观点形成",
                    "action": "form_complaint",
                    "document_type": "民事起诉状"
                })
        
        # 2. 被告形成答辩
        print("\n【被告律师】正在形成被告答辩...")
        self.defendant_response = self.defendant_lawyer.form_response(
            self.case_facts,
            self.evidence_full
        )
        print(f"\n《被告答辩》：\n{self.defendant_response}\n")
        
        # 实时推送被告答辩
        if self.message_callback:
            self.message_callback({
                "role": "被告律师",
                "content": self.defendant_response,
                "stage": "观点形成",
                "action": "form_response",
                "document_type": "被告答辩状"
            })
        
        # 保存文件
        if self.file_saver:
            stage = "stage1_viewpoint_formation"

            # Stage1: 保存起诉状、答辩状(md格式)和模型配置(txt)
            self.file_saver.save_text(stage, "", "模型配置.txt", model_config_info, as_markdown=False)
            
            # 保存书状直接到stage文件夹
            if self.plaintiff_complaint:
                self.file_saver.save_text(stage, "", "民事起诉状.md", self.plaintiff_complaint, as_markdown=True)
            self.file_saver.save_text(stage, "", "被告答辩状.md", self.defendant_response, as_markdown=True)
        
        # 记录到庭审历史（不单独记录原诉状，因为起诉状中已包含诉讼请求）
        # 处理被告答辩，如果是JSON格式则转换为Markdown格式
        defendant_response_formatted = self.defendant_response
        if isinstance(defendant_response_formatted, str) and defendant_response_formatted.strip().startswith("{"):
            from utils.clean_markdown import convert_json_to_markdown
            defendant_response_formatted = convert_json_to_markdown(defendant_response_formatted, "被告答辩状")
        
        self.trial_history.extend([
            {"role": "系统", "content": model_config_info},
            {"role": "系统", "content": f"案件背景：{self.case_background}"},
            {"role": "原告律师", "content": f"民事起诉状：{self.plaintiff_complaint or '（未生成）'}"},
            {"role": "被告律师", "content": f"被告答辩：{defendant_response_formatted}"}
        ])
        
        return {
            "plaintiff_claim": self.plaintiff_claim,
            "plaintiff_claim_markdown": self.plaintiff_claim_markdown,
            "plaintiff_complaint": self.plaintiff_complaint,
            "defendant_response": self.defendant_response,
            "dispute_points": None  # 争议焦点将在证据调查后生成
        }

    def _load_template(self, path: str) -> str:
        raw = load_text_file(path)
        if not raw:
            return ""
        marker = "=================================================="
        if marker in raw:
            raw = raw[raw.index(marker):]
        return raw.strip()

    @staticmethod
    def _remove_after_colon(text: str) -> str:
        """去掉文本中冒号后的内容"""
        if not text:
            return text
        # 处理中文冒号和英文冒号
        for colon in ['：', ':']:
            if colon in text:
                parts = text.split(colon, 1)
                text = parts[0].strip()
                break
        return text

    @staticmethod
    def _dedup_evidence_group(evidence_group: List[Dict]) -> List[Dict]:
        """确保同一组内的证据ID不重复"""
        seen_ids = set()
        unique_group = []
        for ev in evidence_group:
            eid = ev.get("id")
            if eid in seen_ids:
                continue
            seen_ids.add(eid)
            unique_group.append(ev)
        return unique_group

    @staticmethod
    def _dedup_group_list(evidence_groups: List[List[Dict]]) -> List[List[Dict]]:
        """确保不同组之间的证据ID也不重复，保留首次出现的证据"""
        seen_ids = set()
        deduped_groups = []
        for group in evidence_groups:
            clean_group = []
            for ev in group:
                eid = ev.get("id")
                if eid in seen_ids:
                    continue
                seen_ids.add(eid)
                clean_group.append(ev)
            if clean_group:
                deduped_groups.append(clean_group)
        return deduped_groups

    def _parse_dispute_points(self, dispute_points_raw: str):
        """
        尝试解析争议焦点文本，支持 JSON、Markdown 有序列表等格式。
        会自动去掉每个争议焦点中冒号后的内容。
        """
        if not dispute_points_raw:
            return ["未识别的争议焦点"]

        points: List[str] = []
        import re

        # 首先尝试提取代码块中的JSON（处理 ```json ... ``` 格式）
        json_text = dispute_points_raw
        code_block_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', dispute_points_raw, re.DOTALL)
        if code_block_match:
            json_text = code_block_match.group(1).strip()
        
        # 如果还是包含代码块标记，尝试提取第一个 { 到最后一个 } 之间的内容
        if '```' in json_text or json_text.startswith('json'):
            brace_start = json_text.find('{')
            brace_end = json_text.rfind('}')
            if brace_start != -1 and brace_end != -1 and brace_end > brace_start:
                json_text = json_text[brace_start:brace_end+1]

        # 优先尝试 JSON
        try:
            parsed = json.loads(json_text)
            if isinstance(parsed, dict):
                if "dispute_points" in parsed and isinstance(parsed["dispute_points"], list):
                    # 处理新格式：{"dispute_points": [{"point": "...", "reason": "..."}, ...]}
                    points = [item.get("point", "") if isinstance(item, dict) else str(item) 
                             for item in parsed["dispute_points"]]
                elif "dispute" in parsed and isinstance(parsed["dispute"], dict):
                    points = [parsed["dispute"][key] for key in sorted(parsed["dispute"].keys())]
                elif "points" in parsed and isinstance(parsed["points"], list):
                    points = parsed["points"]
                else:
                    points = [str(v) for v in parsed.values() if isinstance(v, str)]
            elif isinstance(parsed, list):
                points = [str(item) if not isinstance(item, dict) else item.get("point", "") 
                         for item in parsed]
        except (json.JSONDecodeError, TypeError):
            points = []

        # 清理争议焦点，去掉冒号后的内容
        cleaned = [self._remove_after_colon(p) for p in points if isinstance(p, str) and p.strip()]
        if cleaned:
            return cleaned

        # 尝试从 Markdown 文本中解析
        import re
        markdown_points: List[str] = []
        current_lines: List[str] = []
        lines = dispute_points_raw.splitlines()
        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                if current_lines:
                    current_lines.append("")  # 保留段落分隔
                continue
            if line.startswith("#"):
                # 跳过标题
                continue

            normalized = line.replace("\u3000", " ").strip()
            is_numbered = False
            content = normalized

            number_match = re.match(r"^(\d+)[\.\u3002、\)]\s*(.*)$", normalized)
            if number_match:
                content = number_match.group(2).strip() or number_match.group(1).strip()
                is_numbered = True
            else:
                bullet_match = re.match(r"^[-\*\u2022]\s+(.*)$", normalized)
                if bullet_match:
                    content = bullet_match.group(1).strip()
                    is_numbered = True

            if is_numbered:
                if current_lines:
                    markdown_points.append("\n".join(line for line in current_lines if line is not None).strip())
                    current_lines = []
                current_lines.append(content)
            else:
                current_lines.append(content)

        if current_lines:
            markdown_points.append("\n".join(line for line in current_lines if line is not None).strip())

        # 清理争议焦点，去掉冒号后的内容
        markdown_cleaned = [self._remove_after_colon(p) for p in markdown_points if p]
        if markdown_cleaned:
            return markdown_cleaned

        # 最后也处理原始文本
        cleaned_raw = self._remove_after_colon(dispute_points_raw.strip()) if dispute_points_raw.strip() else "未识别的争议焦点"
        return [cleaned_raw]
    
    
    def _format_evidence_investigation_markdown(self, evidence_investigation_history: List[Dict], admissibility_table_md: str = "") -> str:
        """格式化证据调查记录为 Markdown，并在末尾追加证据采纳表"""
        lines = ["# 证据调查记录", ""]

        if not evidence_investigation_history:
            lines.append("（暂无记录）")
            if admissibility_table_md:
                lines.append("")
                lines.append(admissibility_table_md)
            return "\n".join(lines)

        current_round = None
        for entry in evidence_investigation_history:
            action = entry.get("action", "")
            if action in ["decide_organize_debate", "additional_debate", "evidence_overall_debate", "request_permission", "decide_permission", "decide_whether_to_respond"]:
                continue

            round_num = entry.get("round", 0)
            if round_num != current_round:
                current_round = round_num
                lines.append(f"## 第{round_num}轮")
                lines.append("")

            role = entry.get("role", "未知")
            content = entry.get("content", "")
            evidence_ids = entry.get("evidence_ids", [])

            action_map = {
                "present": "举证",
                "decide_cross_examination": "决定是否质证",
                "cross_examine": "质证",
                "no_cross_examination": "不进行质证",
                "decide_whether_to_respond": "决定是否回应",
                "request_permission": "请求回应许可",
                "decide_permission": "决定是否同意回应",
                "response_to_cross_exam": "对质证意见表态",
                "inquire": "询问",
                "decide_organize_debate": "判断是否需要组织补充辩论",
                "additional_debate": "补充辩论",
                "organize_discussion": "组织讨论",
                "evidence_overall_debate": "证据整体辩论",
                "admissibility_judgment": "证据采纳判断"
            }
            action_cn = action_map.get(action, action)

            lines.append(f"### 【{role}】{action_cn}")
            if evidence_ids:
                evidence_id_str = ', '.join(map(str, evidence_ids))
                lines.append(f"**证据编号**: {evidence_id_str}")
                lines.append("")
            if content:
                lines.append(content)
            lines.append("")

        if admissibility_table_md:
            lines.append("")
            lines.append(admissibility_table_md)

        return "\n".join(lines)


    def _format_admissibility_table(self, admissibility_result: Dict) -> str:
        """格式化证据采纳表格为 Markdown"""
        lines = ["# 证据采纳判断", ""]

        table = admissibility_result.get("admissibility_table", [])
        if not table:
            lines.append("（暂无证据采纳记录）")
            return "\n".join(lines)

        def _eid_key(item):
            eid = str(item.get("evidence_id", "")).strip()
            try:
                return (0, int(eid))
            except (TypeError, ValueError):
                return (1, eid)

        table = sorted(table, key=_eid_key)
        lines.append("## 证据采纳情况总表")
        lines.append("")
        lines.append("| 证据编号 | 名称 | 举证方 | 是否采纳 | 采纳或者不采纳的理由 | 证明事实 |")
        lines.append("|:--------|:-----|:------|:--------|:---------------------|:--------|")

        for item in table:
            evidence_id = str(item.get("evidence_id", "")).strip()
            evidence_name = str(item.get("evidence_name", "")).strip()
            presented_by = str(item.get("presented_by", "")).strip()
            adopted = "✓ 采纳" if item.get("adopted", False) else "✗ 不采纳"
            reason = str(item.get("reason", "") or "").strip()
            proven_fact = str(item.get("proven_fact", "") or "").strip()
            reason = reason.replace("\n", " ").replace("\r", " ").replace("|", "\\|").replace("\t", " ")
            proven_fact = proven_fact.replace("\n", " ").replace("\r", " ").replace("|", "\\|").replace("\t", " ")
            reason = " ".join(reason.split())
            proven_fact = " ".join(proven_fact.split())
            lines.append(f"| {evidence_id} | {evidence_name} | {presented_by} | {adopted} | {reason} | {proven_fact} |")

        lines.append("")
        summary = admissibility_result.get("summary", "")
        if summary:
            lines.append("## 证据采纳情况总结")
            lines.append("")
            lines.append(summary)
            lines.append("")

        return "\n".join(lines)

    def _generate_adopted_evidence_catalog(self) -> str:
        """
        生成只包含已采纳证据的catalog（用于辩论阶段）
        Returns:
            已采纳证据的文本描述
        """
        if not hasattr(self, 'adopted_evidence_list') or not self.adopted_evidence_list:
            return "暂无已采纳证据"
        
        lines = []
        lines.append("已采纳证据列表（辩论阶段可引用）")
        lines.append("="*60)
        lines.append("")
        lines.append("重要提示：以下是法官在证据调查阶段已经采纳的证据。")
        lines.append("在辩论阶段，双方律师只能引用以下已采纳的证据，不得引用未被采纳的证据。")
        lines.append("")
        
        for idx, evidence_item in enumerate(self.adopted_evidence_list, 1):
            evidence_id = evidence_item.get("evidence_id", "")
            evidence_name = evidence_item.get("evidence_name", "")
            presented_by = evidence_item.get("presented_by", "")
            proven_fact = evidence_item.get("proven_fact", "")
            
            # 从原始证据列表中找到完整的证据信息
            full_evidence = next((e for e in self.evidence_list if str(e.get('id')) == str(evidence_id)), None)
            
            lines.append(f"{idx}. 证据{evidence_id}: {evidence_name}")
            if presented_by:
                presenter_cn = "原告" if presented_by == "plaintiff" else "被告" if presented_by == "defendant" else presented_by
                lines.append(f"   举证方：{presenter_cn}")
            if full_evidence:
                content = full_evidence.get("content", "")
                if content:
                    lines.append(f"   证据内容：{content}")
            if proven_fact:
                lines.append(f"   证明事实：{proven_fact}")
            lines.append("")
        
        lines.append("─"*60)
        lines.append(f"总计：{len(self.adopted_evidence_list)}份已采纳证据")
        lines.append("")
        
        return "\n".join(lines)



    def stage2_evidence_investigation(self):
        """
        阶段2：证据调查阶段 (精简版核心逻辑)
        - 仅允许原告出示原告证据， 被告出示被告证据（依据 presented_by/source）
        - 组内、组间证据ID去重
        - 保存证据调查记录与证据采纳表
        """

        def _format_cross_exam_result(result: Dict) -> str:
            """格式化质证结果，优先使用原始文本"""
            import re
            
            # 如果有原始质证意见文本，直接使用
            raw_opinion = result.get("cross_examination_opinion", "")
            if raw_opinion and ('合法性' in raw_opinion or '真实性' in raw_opinion or '关联性' in raw_opinion or '证明力' in raw_opinion):
                # 清理开头的"针对证据X的质证意见："，避免与外层重复
                cleaned = raw_opinion.strip()
                # 移除开头的"针对证据...质证意见："
                cleaned = re.sub(r'^\s*针对证据.*?质证意见[：:]*\s*', '', cleaned, flags=re.MULTILINE)
                # 移除开头的"质证意见："
                cleaned = re.sub(r'^\s*质证意见[：:]*\s*', '', cleaned)
                return cleaned.strip()
            
            # 否则从字段中构建
            parts = []
            for key, label in [
                ("legality", "合法性"),
                ("authenticity", "真实性"),
                ("relevance", "关联性"),
                ("probative_value", "证明力"),
            ]:
                raw = (result.get(key, "") or "").strip()
                if not raw:
                    parts.append(f"{label}：认可")
                    continue
                
                # 先检查是否明确不认可
                if "不认可" in raw or "否认" in raw or "不承认" in raw:
                    if raw.startswith("不认可"):
                        parts.append(f"{label}：{raw}")
                    else:
                        parts.append(f"{label}：不认可。{raw}")
                elif "认可" in raw or "承认" in raw:
                    parts.append(f"{label}：认可")
                else:
                    # 既没有认可也没有不认可，默认视为不认可
                    parts.append(f"{label}：不认可。{raw}")
            return "\n".join(parts)
        
        def _check_has_objection(cross_result: Dict, formatted_text: str) -> bool:
            """检查质证意见是否有异议（真实性/关联性/证明力之一不认可）"""
            # 先检查原始文本
            raw_opinion = cross_result.get("cross_examination_opinion", "")
            check_text = raw_opinion if raw_opinion else formatted_text
            
            # 关键词检查：只要包含这些关键词，就认为有异议
            objection_keywords = [
                '不认可', '否认', '不承认', '存疑', '异议', '质疑',
                '证明力弱', '证明力不足', '证明力有限', '证明力较弱',
                '不具有', '不能证明', '无法证明', '不足以',
                '不直接', '缺乏', '不充分', '存在问题', '有疑点'
            ]
            
            for keyword in objection_keywords:
                if keyword in check_text:
                    return True
            
            return False

        # 1. 初始化
        self.evidence_investigation_history = []
        presented_evidence_ids: Set[int] = set()
        round_num = 0

        # 2. 分类证据（优先 presented_by，其次 source）
        plaintiff_evidence: List[Dict] = []
        defendant_evidence: List[Dict] = []
        for ev in self.evidence_list:
            presented_by = ev.get("presented_by", "")
            provider = ev.get("source", "")
            if not presented_by and provider:
                normalized = normalize_presented_by(provider)
                if normalized:
                    ev["presented_by"] = normalized
                    presented_by = normalized
            if presented_by == "plaintiff":
                plaintiff_evidence.append(ev)
            elif presented_by == "defendant":
                defendant_evidence.append(ev)

        print(f"【系统提示】证据分类：原告证据 {len(plaintiff_evidence)} 条，被告证据 {len(defendant_evidence)} 条")

        # 3. 双方按顺序出示
        def _present_side(side_evidence: List[Dict], presenter, responder, presenter_role: str, responder_role: str):
            nonlocal round_num
            groups = self._dedup_group_list(
                presenter.group_evidence(side_evidence, self.case_facts, self.evidence_full, self.dispute_points)
            )
            for idx, group in enumerate(groups):
                remaining = [e for e in group if e.get("id") not in presented_evidence_ids]
                remaining = self._dedup_evidence_group(remaining)
                if not remaining:
                    continue
                evidence_ids = [e.get("id") for e in remaining]
                round_num += 1
                group_num = Trial._to_chinese_numeral(idx + 1)
                print(f"\n【{presenter_role}】正在出示证据组{group_num}...")

                pres = presenter.present_evidence(
                    remaining,
                    self.case_facts,
                    self.evidence_full,
                    self.dispute_points,
                    list(presented_evidence_ids),
                    must_group=True,
                )
                purpose = pres.get("purpose", "该组证据用于证明案件相关事实")
                
                # 清理purpose字段，移除可能包含的质证意见内容
                import re
                cross_exam_keywords = r'(针对证据|质证意见|合法性[：:]|真实性[：:]|关联性[：:]|证明力[：:])'
                cross_exam_match = re.search(cross_exam_keywords, purpose)
                if cross_exam_match:
                    purpose = purpose[:cross_exam_match.start()].strip().rstrip('\n。.，,')
                lines = [f"证据组{group_num}："]
                lines += [f"证据{e.get('id')}: {e.get('name', '未命名证据')}" for e in remaining]  # type: ignore
                lines.append("")
                lines.append(f"证明目的：{purpose}")
                full_text = f"【{presenter_role}】\n" + "\n".join(lines)
                print(full_text)

                self.evidence_investigation_history.append({
                    "round": round_num,
                    "role": presenter_role,
                    "action": "present",
                    "evidence_ids": evidence_ids,
                    "content": full_text,
                    "result": pres,
                })
                presented_evidence_ids.update(evidence_ids)

                # 直接调用质证方法，不再单独调用决策方法（避免浪费LLM调用）
                cross = responder.cross_examine_evidence(
                    evidence_ids,
                    remaining,
                    self.case_facts,
                    self.evidence_full,
                    self.dispute_points,
                )
                formatted = _format_cross_exam_result(cross)
                
                # 使用新的检查函数判断是否有异议
                has_objection = _check_has_objection(cross, formatted)
                
                # 检查质证结果是否有异议
                if not has_objection or cross.get("error"):
                    # 质证意见全部为认可，视为不进行质证
                    print(f"\n【{responder_role}】\n是否质证：否（三性一力全部认可）\n质证意见：\n{formatted}\n")
                    self.evidence_investigation_history.append({
                        "round": round_num,
                        "role": responder_role,
                        "action": "no_cross_examination",
                        "evidence_ids": evidence_ids,
                        "content": f"是否质证：否\n质证意见：\n{formatted}",
                        "result": cross,
                    })
                    # 跳过后续的回应流程
                    continue

                # 有异议，进行质证
                print(f"\n【{responder_role}】\n是否质证：是\n质证意见：\n{formatted}\n")
                self.evidence_investigation_history.append({
                    "round": round_num,
                    "role": responder_role,
                    "action": "cross_examine",
                    "evidence_ids": evidence_ids,
                    "content": f"是否质证：是\n质证意见：\n{formatted}",
                    "result": cross,
                })
                full_cross_exam_text = f"质证意见：\n{formatted}"
                
                # 质证后，出示证据的一方决定是否回应
                respond_decision = presenter.decide_whether_to_respond(
                    evidence_ids,
                    remaining,
                    full_cross_exam_text,
                    self.case_facts,
                    self.evidence_full,
                    self.dispute_points,
                )
                will_respond = respond_decision.get("will_respond", True)
                
                if will_respond:
                    print(f"\n【{presenter_role}】\n是否回应：是\n")
                    response_result = presenter.response_to_cross_examination(
                        evidence_ids,
                        remaining,
                        full_cross_exam_text,
                        self.case_facts,
                        self.evidence_full,
                        self.dispute_points,
                    )
                    response_content = response_result.get("回应内容", "") or response_result.get("response", "") or response_result.get("理由", "")
                    
                    # 如果回应内容为空，重试最多3次
                    retry_count = 0
                    max_retries = 3
                    while not response_content and retry_count < max_retries:
                        retry_count += 1
                        print(f"【警告】回应内容为空，正在重试第{retry_count}次...")
                        response_result = presenter.response_to_cross_examination(
                            evidence_ids,
                            remaining,
                            full_cross_exam_text,
                            self.case_facts,
                            self.evidence_full,
                            self.dispute_points,
                        )
                        response_content = response_result.get("回应内容", "") or response_result.get("response", "") or response_result.get("理由", "")
                    
                    # 如果重试后仍为空，生成默认回应
                    if not response_content:
                        print(f"【警告】重试{max_retries}次后回应内容仍为空，生成默认回应")
                        print(f"LLM返回结果: {response_result}")
                        response_content = "对于质证方提出的意见，我方坚持证据的真实性、合法性和关联性，证据能够证明我方主张的事实。"
                    
                    # 法官监控发言质量
                    monitor_result = self.judge.monitor_speech_quality(
                        presenter_role,
                        response_content,
                        evidence_ids,
                        remaining,
                        self.case_facts,
                        self.evidence_full,
                        self.dispute_points,
                        self.evidence_investigation_history[-5:],
                    )
                    should_interrupt = monitor_result.get("should_interrupt", False)
                    
                    if should_interrupt:
                        interruption_content = monitor_result.get("interruption_content", "发言不当")
                        interruption_reason = monitor_result.get("reason", "违反法庭纪律或逻辑不清")
                        print(f"【法官】制止：{interruption_content}\n理由：{interruption_reason}\n")
                        self.evidence_investigation_history.append({
                            "round": round_num,
                            "role": "法官",
                            "action": "interrupt",
                            "evidence_ids": evidence_ids,
                            "content": f"制止：{interruption_content}\n理由：{interruption_reason}",
                            "result": monitor_result,
                        })
                        response_record_content = f"回应内容：{response_content[:100]}...\n（被法官制止：{interruption_content}）"
                    else:
                        print(f"回应内容：\n{response_content}\n")
                        response_record_content = f"回应内容：\n{response_content}"
                    
                    self.evidence_investigation_history.append({
                        "round": round_num,
                        "role": presenter_role,
                        "action": "response_to_cross_exam",
                        "evidence_ids": evidence_ids,
                        "content": f"是否回应：是\n{response_record_content}",
                        "result": response_result,
                    })
                    presenter_response_text = response_record_content
                else:
                    reason_not_respond = respond_decision.get("reason", "")
                    not_respond_text = "是否回应：否"
                    if reason_not_respond:
                        not_respond_text += f"\n理由：{reason_not_respond}"
                    print(f"\n【{presenter_role}】\n{not_respond_text}\n")
                    self.evidence_investigation_history.append({
                        "round": round_num,
                        "role": presenter_role,
                        "action": "response_to_cross_exam",
                        "evidence_ids": evidence_ids,
                        "content": not_respond_text,
                        "result": None,
                    })
                    presenter_response_text = not_respond_text

                # 回应后，质证方可选择再回应一次或明确不回应
                follow_decision = responder.decide_whether_to_respond(
                    evidence_ids,
                    remaining,
                    presenter_response_text,
                    self.case_facts,
                    self.evidence_full,
                    self.dispute_points,
                )
                follow_respond = follow_decision.get("will_respond", False)
                if follow_respond:
                    print(f"\n【{responder_role}】\n是否回应：是\n")
                    follow_result = responder.response_to_cross_examination(
                        evidence_ids,
                        remaining,
                        presenter_response_text,
                        self.case_facts,
                        self.evidence_full,
                        self.dispute_points,
                    )
                    follow_content = follow_result.get("回应内容", "") or follow_result.get("response", "") or follow_result.get("理由", "")
                    
                    # 如果回应内容为空，重试最多3次
                    retry_count = 0
                    max_retries = 3
                    while not follow_content and retry_count < max_retries:
                        retry_count += 1
                        print(f"【警告】回应内容为空，正在重试第{retry_count}次...")
                        follow_result = responder.response_to_cross_examination(
                            evidence_ids,
                            remaining,
                            presenter_response_text,
                            self.case_facts,
                            self.evidence_full,
                            self.dispute_points,
                        )
                        follow_content = follow_result.get("回应内容", "") or follow_result.get("response", "") or follow_result.get("理由", "")
                    
                    # 如果重试后仍为空，生成默认回应
                    if not follow_content:
                        print(f"【警告】重试{max_retries}次后回应内容仍为空，生成默认回应")
                        print(f"LLM返回结果: {follow_result}")
                        follow_content = "针对对方的回应，我方维持此前的质证意见，请法庭依法审查该证据的证明力。"
                    
                    # Print the follow-up response content
                    print(f"回应内容：\n{follow_content}\n")
                    
                    # Format the content for history record
                    follow_record_content = f"回应内容：\n{follow_content}"
                    self.evidence_investigation_history.append({
                        "round": round_num,
                        "role": responder_role,
                        "action": "response_to_cross_exam",
                        "evidence_ids": evidence_ids,
                        "content": f"是否回应：是\n{follow_record_content}",
                        "result": follow_result,
                    })
                else:
                    follow_reason = follow_decision.get("reason", "")
                    follow_not = "是否回应：否" + (f"\n理由：{follow_reason}" if follow_reason else "")
                    print(f"\n【{responder_role}】\n{follow_not}\n")
                    self.evidence_investigation_history.append({
                        "round": round_num,
                        "role": responder_role,
                        "action": "response_to_cross_exam",
                        "evidence_ids": evidence_ids,
                        "content": follow_not,
                        "result": None,
                    })

                # 质证/回应后，法官可视情况介入追问
                judge_decision = self.judge.decide_whether_to_inquire(
                    evidence_ids,
                    remaining,
                    self.case_facts,
                    self.evidence_full,
                    self.dispute_points,
                    self.evidence_investigation_history,
                )
                if judge_decision.get("should_inquire", False):
                    inquiry = self.judge.inquire_evidence(
                        evidence_ids,
                        remaining,
                        self.case_facts,
                        self.evidence_full,
                        self.dispute_points,
                        self.evidence_investigation_history,
                    )
                    inquiry_text = inquiry.get("inquiry", "") or "法官询问：请进一步说明。"
                    print(f"\n【法官】询问：\n{inquiry_text}\n")
                    self.evidence_investigation_history.append({
                        "round": round_num,
                        "role": "法官",
                        "action": "inquire",
                        "evidence_ids": evidence_ids,
                        "content": inquiry_text,
                        "result": inquiry,
                    })

        _present_side(plaintiff_evidence, self.plaintiff_lawyer, self.defendant_lawyer, "原告律师", "被告律师")
        _present_side(defendant_evidence, self.defendant_lawyer, self.plaintiff_lawyer, "被告律师", "原告律师")

        # 4. 法官采纳判断
        print("\n" + "-" * 40)
        print("法官综合判断证据采纳")
        print("-" * 40)
        admissibility_result = self.judge.evaluate_evidence_admissibility(
            self.evidence_investigation_history,
            self.evidence_list,
            self.case_facts,
            self.evidence_full,
            self.dispute_points,
        )
        admissibility_table_md = self._format_admissibility_table(admissibility_result)
        print(admissibility_table_md)

        self.evidence_investigation_history.append({
            "round": round_num + 1,
            "role": "法官",
            "action": "admissibility_judgment",
            "evidence_ids": list(presented_evidence_ids),
            "content": admissibility_table_md,
            "result": admissibility_result,
        })

        # 5. 更新总庭审历史
        for entry in self.evidence_investigation_history:
            if entry["action"] in ["present", "cross_examine", "no_cross_examination", "response_to_cross_exam", "admissibility_judgment"]:
                self.trial_history.append({
                    "role": entry["role"],
                    "action": entry["action"],
                    "content": entry["content"],
                    "evidence_ids": entry.get("evidence_ids", []),
                })

        # 6. 保存文件
        if self.file_saver:
            stage = "stage2_evidence_investigation"
            # Stage2: 都用txt格式，但证据采纳表格使用md格式
            evidence_history_txt = self._format_evidence_investigation_markdown(
                self.evidence_investigation_history, admissibility_table_md
            )
            self.file_saver.save_text(stage, "", "证据调查记录.txt", evidence_history_txt, as_markdown=False)
            self.file_saver.save_text(stage, "", "证据采纳表格.md", admissibility_table_md, as_markdown=True)

        # 保存已采纳的证据列表，用于辩论阶段
        self.adopted_evidence_list = admissibility_result.get("adopted_evidence_list", [])
        
        return {
            "evidence_investigation_history": self.evidence_investigation_history,
            "presented_evidence_ids": list(presented_evidence_ids),
            "admissibility_result": admissibility_result,
        }
    def stage3_debate(self, max_rounds: int = 15, min_rounds: int = 2) -> List[Dict]:
        """
        阶段3：辩论阶段
        
        Args:
            max_rounds: 最大辩论轮数
            min_rounds: 每个争议焦点至少完成的轮数
        Returns:
            辩论历史记录
        """
        
        # ========== 生成争议焦点（在辩论阶段开始时） ==========
        print("\n" + "-" * 80)
        print("生成争议焦点")
        print("-" * 80)
        
        print("\n【法官】正在基于起诉状、答辩状和证据调查情况形成争议焦点...")
        
        # 整理证据调查历史摘要
        evidence_investigation_summary = ""
        if self.evidence_investigation_history:
            summary_parts = []
            for entry in self.evidence_investigation_history:
                role = entry.get("role", "")
                action = entry.get("action", "")
                content = entry.get("content", "")[:200]  # 截取前200字符
                summary_parts.append(f"{role} - {action}: {content}...")
            evidence_investigation_summary = "\n".join(summary_parts[-20:])  # 取最后20条
        
        dispute_input_claim = self.plaintiff_complaint or self.plaintiff_claim_markdown
        self.dispute_points = self.judge.form_dispute_points(
            self.case_facts,
            self.evidence_full,
            dispute_input_claim,
            self.defendant_response,
            evidence_investigation_summary
        )
        # 解析争议焦点，提取仅包含焦点本身的列表
        self.dispute_point_list = self._parse_dispute_points(self.dispute_points)
        
        # 获取包含理由的完整版本（从judge history中提取）
        dispute_points_with_reasons = ""
        for entry in reversed(self.judge.history[-5:]):
            content = entry.get("content", "")
            if "争议焦点（含理由）" in content:
                dispute_points_with_reasons = content.replace("争议焦点（含理由）：\n", "").strip()
                break
        
        # 如果没有找到含理由的版本，使用简化版本
        if not dispute_points_with_reasons:
            dispute_points_with_reasons = self.dispute_points
        
        print(f"\n《争议焦点》：\n{dispute_points_with_reasons}\n")
        
        # 实时推送争议焦点
        if self.message_callback:
            self.message_callback({
                "role": "法官",
                "content": dispute_points_with_reasons,
                "stage": "辩论阶段",
                "action": "form_dispute_points",
                "document_type": "争议焦点"
            })
        
        # 打印仅包含焦点本身的列表（用于确认）
        print("【争议焦点列表（用于辩论）】：")
        for idx, point in enumerate(self.dispute_point_list, 1):
            print(f"{idx}. {point}")
        print()
        
        self.plaintiff_lawyer.set_dispute_points(self.dispute_point_list)
        self.defendant_lawyer.set_dispute_points(self.dispute_point_list)
        self.judge.set_dispute_points(self.dispute_point_list)
        
        # 生成只包含已采纳证据的catalog（用于辩论阶段）
        adopted_evidence_catalog = self._generate_adopted_evidence_catalog()
        
        # 保存争议焦点（保存包含理由的完整版本）
        # Stage3: 不再按争议焦点和轮次划分，只保存一个完整的辩论记录
        
        # 记录当前阶段开始时的历史长度，用于后续只保存本阶段的历史
        plaintiff_history_start = len(self.plaintiff_lawyer.history)
        defendant_history_start = len(self.defendant_lawyer.history)
        judge_history_start = len(self.judge.history)
        
        self.debate_history = []
        
        # 此时争议焦点已经生成并设置完成，可以使用
        dispute_points_to_handle = self.dispute_point_list or [self.dispute_points] if self.dispute_points else []
        all_disputes_text = "\n".join(dispute_points_to_handle) if dispute_points_to_handle else ""
        completed_focuses: List[str] = []

        total_focus = len(dispute_points_to_handle)
        focus_index = 0
        end_stage_requested = False
        global_round_counter = 0
        
        # 在开始辩论前，先列举所有争议焦点
        print("\n" + "=" * 80)
        print("【争议焦点列表】")
        print("=" * 80)
        all_focuses_message = "本次庭审的争议焦点如下：\n"
        for idx, point in enumerate(dispute_points_to_handle, 1):
            focus_line = f"{idx}. {point}"
            print(focus_line)
            all_focuses_message += focus_line + "\n"
        print("=" * 80)
        print(f"\n共{total_focus}个争议焦点，将依次进行辩论。\n")
        all_focuses_message += f"\n共{total_focus}个争议焦点，将依次进行辩论。"
        
        # 记录到庭审历史
        self.trial_history.append({"role": "法官", "content": all_focuses_message})

        while focus_index < total_focus:
            focus_point = dispute_points_to_handle[focus_index]
            point_index = focus_index + 1
            
            # 在每个焦点开始时才宣布该焦点
            # 添加开始辩论的提示，包含焦点具体内容
            debate_start_message = f"现在开始争议焦点{point_index}的辩论。\n争议焦点{point_index}：{focus_point}\n双方请围绕该焦点发表意见。"
            print("\n" + "-" * 80)
            print(f"现在开始争议焦点{point_index}的辩论")
            print(f"争议焦点 {point_index}/{total_focus}：{focus_point}")
            print("双方请围绕该焦点发表意见。")
            print("-" * 80)
            
            # 记录到辩论历史（而不是trial_history），这样会按正确顺序出现
            self.debate_history.append({
                "dispute_index": point_index,
                "dispute_focus": focus_point,
                "round": 0,  # 焦点开始宣布不属于任何轮次
                "role": "法官",
                "content": debate_start_message
            })

            focus_start_index = len(self.debate_history)
            focus_end_reason = ""
            # 移除系统提示，只保留法官的提示，避免冗余
            pending_instructions = {"plaintiff": "", "defendant": ""}
            next_round_first = "plaintiff"
            last_argument = {"plaintiff": "", "defendant": ""}
            next_focus_override = None
            hallucination_guard = (
                "【法条与类案合规提示】辩论阶段应围绕法律适用、法条引用、类案参考等进行，不涉及证据的举证和质证（证据已在证据调查阶段完成）；"
                "可以引用已通过质证的证据来支持法律论证，但不应再次对证据的三性一力进行讨论；"
                "仅可引用系统检索返回的法条和类案，引用法律时必须写明准确法典名称与条款号，并确保与当前争议直接相关；"
                "不得杜撰法律条文、虚构类案或夸大事实，若无法确定适用性，请如实说明而非强行引用。"
            )

            # 初始化法官决策记录
            self._last_judge_decision = None
            
            for round_num in range(1, max_rounds + 1):
                round_cn = self._to_chinese_numeral(round_num)
                print(f"\n争论焦点{point_index}: {focus_point}")
                print(f"第{round_cn}轮辩论：\n")
                global_round_counter += 1

                round_record = {
                    "focus": focus_point,
                    "plaintiff": "",
                    "defendant": "",
                    "judge": [],
                    "system": [],
                    "global_round": global_round_counter,
                }

                round_saved = False

                # 检查法官是否指定了特定发言人（从上一轮的 decision 中获取）
                # 但在第一轮时，每个焦点都必须由原告首先发言，不受法官决策影响
                specified_speaker = None
                if round_num > 1 and hasattr(self, '_last_judge_decision') and self._last_judge_decision:
                    specified_speaker = self._last_judge_decision.get("next_speaker", "").strip()
                
                if round_num == 1:
                    # 第一轮：每个焦点开始时都必须由原告首先发言
                    speaker_order = [
                        "plaintiff",
                        "defendant"
                    ]
                    next_round_first = "plaintiff"  # 确保下一轮也由原告开始（如果需要）
                elif specified_speaker and specified_speaker in ["plaintiff", "defendant"]:
                    # 法官指定了特定发言人，只让那个人发言
                    speaker_order = [specified_speaker]
                else:
                    # 正常轮换发言
                    speaker_order = [
                        next_round_first,
                        "defendant" if next_round_first == "plaintiff" else "plaintiff"
                    ]
                round_repetition_flags = {"plaintiff": False, "defendant": False}

                for speaker in speaker_order:
                    role_name = "原告律师" if speaker == "plaintiff" else "被告律师"
                    opponent = "defendant" if speaker == "plaintiff" else "plaintiff"
                    
                    # 检查法官指令：如果法官明确禁止该方发言，跳过
                    instruction = pending_instructions[speaker]
                    if instruction:
                        instruction_lower = instruction.lower()
                        # 检查是否明确禁止发言（必须是直接的禁止发言指令，不是引导性指令）
                        # 只有当指令中明确包含"禁止发言"、"不得发言"、"暂停发言"、"不要发言"等连续词组时才视为禁止
                        is_ban_speech = any(ban_phrase in instruction_lower for ban_phrase in [
                            "禁止发言", "不得发言", "暂停发言", "不要发言",
                            "禁止你发言", "不允许发言", "不许发言",
                            "禁止其发言", "停止发言"
                        ])
                        if is_ban_speech:
                            print(f"\n【法官指令】：{role_name}被禁止发言。\n")
                            self.debate_history.append({
                                "dispute_index": point_index,
                                "dispute_focus": focus_point,
                                "round": round_num,
                                "role": "系统",
                                "content": f"法官指令：{role_name}被禁止发言，跳过本轮发言。"
                            })
                            pending_instructions[speaker] = ""
                            continue
                    
                    print(f"【{role_name}】发言中...")

                    focus_history_so_far = self.debate_history[focus_start_index:]
                    history_snapshot = (self.trial_history + focus_history_so_far)[-20:]
                    own_entries = [entry for entry in focus_history_so_far if entry["role"] == role_name]
                    opponent_entries = [
                        entry for entry in focus_history_so_far
                        if entry["role"] == ("被告律师" if speaker == "plaintiff" else "原告律师")
                    ]
                    own_recent = [entry["content"] for entry in own_entries[-2:]]
                    opponent_recent = [entry["content"] for entry in opponent_entries[-2:]]
                    focus_snippets = [
                        f"第{entry.get('round', '-')}轮{entry['role']}：{entry['content']}"
                        for entry in focus_history_so_far[-4:]
                    ]

                    pending_instructions[speaker] = ""
                    regenerate_notice = hallucination_guard
                    duplicate_flag = False
                    similarity_scores: List[float] = []

                    debate_kwargs = {
                        "judge_instruction": instruction,
                        "self_history": own_recent,
                        "opponent_history": opponent_recent,
                        "focus_history": focus_snippets,
                        "completed_focuses": completed_focuses,
                        "total_focuses": dispute_points_to_handle,
                        "evidence_catalog": adopted_evidence_catalog,
                    }

                    for attempt in range(self.MAX_REGENERATE_ATTEMPTS):
                        debate_kwargs["regenerate_notice"] = regenerate_notice

                        if speaker == "plaintiff":
                            argument = self.plaintiff_lawyer.debate(
                                all_disputes_text,
                                focus_point,
                                last_argument[opponent],
                                round_num,
                                self.case_facts,
                                self.evidence_full,
                                history_snapshot,
                                **debate_kwargs
                            )
                        else:
                            argument = self.defendant_lawyer.debate(
                                all_disputes_text,
                                focus_point,
                                last_argument[opponent],
                                round_num,
                                self.case_facts,
                                self.evidence_full,
                                history_snapshot,
                                **debate_kwargs
                            )

                        normalized_argument = argument.strip()
                        similarity_scores = []
                        if normalized_argument and own_recent:
                            for prev in own_recent:
                                prev_clean = prev.strip()
                                if prev_clean:
                                    similarity_scores.append(
                                        SequenceMatcher(None, normalized_argument, prev_clean).ratio()
                                    )
                        exceeds_threshold = similarity_scores and max(similarity_scores) >= self.SIMILARITY_THRESHOLD

                        if exceeds_threshold and attempt < self.MAX_REGENERATE_ATTEMPTS - 1:
                            regenerate_notice = (
                                f"{hallucination_guard}\n"
                                "系统检测到当前草稿与既往发言的语义重复度超过65%。"
                                "请重新组织论证结构，补充全新证据或法律条文，并保持固定输出格式。"
                            )
                            continue

                        duplicate_flag = bool(exceeds_threshold)
                        break

                    if duplicate_flag:
                        round_repetition_flags[speaker] = True
                        warning = (
                            f"系统提示：{role_name}在第{round_num}轮的发言与既往内容高度相似（相似度≥65%），"
                            "请下一轮必须提供全新观点、证据或法律依据。"
                        )
                        print(f"\n【系统提示】：{warning}\n")
                        # 不再将系统提示添加到debate_history，避免“系统”角色出现在历史记录中
                        round_record["system"].append(warning)
                        extra_instruction = (
                            "系统要求：下轮发言必须引入新的论据、证据或法条，避免任何重复。"
                        )
                        existing_instruction = pending_instructions.get(speaker, "")
                        if existing_instruction:
                            pending_instructions[speaker] = f"{existing_instruction}\n{extra_instruction}"
                        else:
                            pending_instructions[speaker] = extra_instruction

                    last_argument[speaker] = argument

                    print(f"\n{role_name}：{argument}\n")
                    self.debate_history.append({
                        "dispute_index": point_index,
                        "dispute_focus": focus_point,
                        "round": round_num,
                        "role": role_name,
                        "content": argument
                    })
                    
                    # 实时推送辩论内容
                    if self.message_callback:
                        self.message_callback({
                            "role": role_name,
                            "content": argument,
                            "stage": "辩论阶段",
                            "action": "debate",
                            "round": round_num,
                            "dispute_focus": focus_point
                        })

                    if speaker == "plaintiff":
                        round_record["plaintiff"] = argument
                    else:
                        round_record["defendant"] = argument

                # 法官检查并决定是否介入
                print("【法官】正在检查是否需要介入...")
                history_snapshot = (self.trial_history + self.debate_history)[-20:]
                focus_history_snippets = [
                    f"{entry['role']}第{entry.get('round', '-')}轮：{entry['content']}"
                    for entry in self.debate_history[focus_start_index:][-6:]
                ]
                repetition_alert_round = all(round_repetition_flags.values()) and any(round_repetition_flags.values())
                decision = self.judge.check_and_intervene(
                    last_argument["plaintiff"],
                    last_argument["defendant"],
                    focus_point,
                    self.case_facts,
                    self.evidence_full,
                    history_snapshot,
                    completed_focuses,
                    dispute_points_to_handle,
                    focus_history_snippets,
                    repetition_alert_round
                )
                # 在第一轮时，移除法官指令中指定发言人的部分，因为第一轮必须由原告开始
                if round_num == 1:
                    # 清除plaintiff_instruction和defendant_instruction中关于"请...发言"的内容
                    if decision.get("plaintiff_instruction", ""):
                        # 移除"请原告律师就争议焦点...发表辩论意见"等指定发言的指令
                        plaintiff_instruction = decision["plaintiff_instruction"]
                        if "请" in plaintiff_instruction and ("发言" in plaintiff_instruction or "发表" in plaintiff_instruction):
                            decision["plaintiff_instruction"] = ""  # 清空指定发言的指令
                    if decision.get("defendant_instruction", ""):
                        # 移除"请被告律师就争议焦点...发表辩论意见"等指定发言的指令
                        defendant_instruction = decision["defendant_instruction"]
                        if "请" in defendant_instruction and ("发言" in defendant_instruction or "发表" in defendant_instruction):
                            decision["defendant_instruction"] = ""  # 清空指定发言的指令
                    # 在第一轮时，不应该有next_speaker
                    if decision.get("next_speaker"):
                        decision["next_speaker"] = ""
                
                # 保存法官决策，供下一轮使用
                self._last_judge_decision = decision

                if round_num < min_rounds:
                    if (
                        not decision.get("continue_focus", True)
                        or decision.get("next_focus_index", 0)
                        or decision.get("end_stage", False)
                    ):
                        enforcement_msg = (
                            f"系统提示：根据规则，每个争议焦点至少进行 {min_rounds} 轮辩论。"
                            "本轮暂不允许结束或切换焦点，请继续围绕当前焦点深入辩论。"
                        )
                        print(f"\n【系统强制】：{enforcement_msg}\n")
                        # 不再将系统强制消息添加到debate_history，避免“系统”角色出现
                        round_record["system"].append(enforcement_msg)
                        decision["continue_focus"] = True
                        decision["next_focus_index"] = 0
                        decision["end_stage"] = False
                        next_focus_override = None

                # 如果法官介入且允许结束当前焦点，则直接结束焦点，避免重复"系统提示"和"焦点结束"二次输出
                if decision["needs_intervention"] and decision.get("continue_focus") is False:
                    instruction_lines = []
                    if decision["broadcast_instruction"]:
                        broadcast_text = decision["broadcast_instruction"]
                        # 移除"请[下一方]发言"这样的内容，因为下一个焦点会自动由原告开始
                        import re
                        broadcast_text = re.sub(r'请[原告被告][律师]*发言[。，,.]?', '', broadcast_text)
                        broadcast_text = re.sub(r'请[原告被告][律师]*首先[发言]*[。，,.]?', '', broadcast_text)
                        if broadcast_text.strip():
                            instruction_lines.append(broadcast_text)
                    # 在焦点结束时，不输出指定发言的指令（给原告/给被告），因为下一个焦点会自动由原告开始
                    # 但如果有其他非发言的指令，可以保留
                    if decision["plaintiff_instruction"] and "发言" not in decision["plaintiff_instruction"] and "发表" not in decision["plaintiff_instruction"]:
                        instruction_lines.append(f"给原告：{decision['plaintiff_instruction']}")
                    if decision["defendant_instruction"] and "发言" not in decision["defendant_instruction"] and "发表" not in decision["defendant_instruction"]:
                        instruction_lines.append(f"给被告：{decision['defendant_instruction']}")
                    instruction_text = "\n".join(instruction_lines).strip() or "本焦点讨论已充分，现宣布结束。"

                    # 直接记录焦点结束（不再分开记录介入和结束，避免重复）
                    print(f"\n【法官】宣布争议焦点 {point_index} 辩论结束：{instruction_text}\n")
                    self.debate_history.append({
                        "dispute_index": point_index,
                        "dispute_focus": focus_point,
                        "round": round_num,
                        "role": "法官",
                        "content": f"焦点结束：{instruction_text}"
                    })
                    round_record["judge"].append(instruction_text)

                    focus_end_reason = focus_end_reason
                    end_focus = True
                    end_stage_requested = decision.get("end_stage", False)
                    next_focus_override = decision.get("next_focus_index", 0) or None
                    break

                if decision["needs_intervention"]:
                    instruction_lines = []
                    if decision["broadcast_instruction"]:
                        instruction_lines.append(decision["broadcast_instruction"])
                    # 在第一轮时，不输出指定发言的指令（给原告/给被告），因为第一轮必须由原告开始
                    if round_num > 1:
                        if decision["plaintiff_instruction"]:
                            instruction_lines.append(f"给原告：{decision['plaintiff_instruction']}")
                        if decision["defendant_instruction"]:
                            instruction_lines.append(f"给被告：{decision['defendant_instruction']}")
                    # 第一轮时，如果plaintiff_instruction或defendant_instruction包含非发言指令的内容，可以保留（但这通常不会发生，因为已经被清空了）
                    instruction_text = "\n".join(instruction_lines).strip()
                    # 如果没有明确指令，使用 reason 作为默认内容，确保具体性
                    if not instruction_text:
                        reason = decision.get("reason", "").strip()
                        if reason:
                            instruction_text = f"法官介入：{reason}。请双方严格遵循上述要求。"
                        else:
                            instruction_text = "法官认为需要介入，请双方注意，并按指令执行。"
                    # 如果指令存在但不完整，补充 reason 内容
                    elif decision.get("reason", "").strip() and len(instruction_text) < 50:
                        reason = decision.get("reason", "").strip()
                        instruction_text = f"{instruction_text}\n\n具体说明：{reason}"

                    print(f"\n【法官介入】：{instruction_text}\n")
                    self.debate_history.append({
                        "dispute_index": point_index,
                        "dispute_focus": focus_point,
                        "round": round_num,
                        "role": "法官",
                        "content": f"法官介入：{instruction_text}"
                    })
                    round_record["judge"].append(instruction_text)
                    
                    # 仅保留直接指令
                    pending_instructions["plaintiff"] = "\n".join(filter(None, [decision["broadcast_instruction"], decision["plaintiff_instruction"]]))
                    pending_instructions["defendant"] = "\n".join(filter(None, [decision["broadcast_instruction"], decision["defendant_instruction"]]))

                    if decision["next_speaker"]:
                        next_round_first = decision["next_speaker"]
                else:
                    reason = decision.get("reason", "法官认为本轮辩论无需介入。")
                    print(f"\n【法官】无需介入：{reason}\n")
                    self.debate_history.append({
                        "dispute_index": point_index,
                        "dispute_focus": focus_point,
                        "round": round_num,
                        "role": "法官",
                        "content": f"无需介入：{reason}"
                    })
                    round_record["judge"].append(reason)
                    
                if not decision.get("continue_focus", True):
                    focus_end_reason = decision.get("reason", "法官认定当前焦点讨论充分，可结束。")
                    print(f"\n【法官】宣布争议焦点 {point_index} 辩论结束，理由：{focus_end_reason}\n")
                    self.debate_history.append({
                        "dispute_index": point_index,
                        "dispute_focus": focus_point,
                        "round": round_num,
                        "role": "法官",
                        "content": f"焦点结束：{focus_end_reason}"
                    })
                    round_record["judge"].append(focus_end_reason)
                    break

                if decision.get("next_focus_index", 0):
                    target = decision.get("next_focus_index", 0)
                    focus_end_reason = decision.get("reason", f"法官指示转入争议焦点 {target}。")
                    target = max(1, min(target, total_focus))
                    # 确保不能跳过中间的焦点，只能按顺序进行
                    # 如果指定的焦点编号小于等于当前焦点，或者大于下一个焦点，则忽略，按顺序进行
                    if target <= point_index:
                        print(f"\n【系统警告】法官指定的焦点编号 {target} 小于等于当前焦点 {point_index}，将按顺序进入下一个焦点。\n")
                        next_focus_override = None  # 不使用覆盖，按顺序进行
                    elif target > point_index + 1:
                        print(f"\n【系统警告】法官指定的焦点编号 {target} 跳过了中间焦点，将按顺序进入下一个焦点 {point_index + 1}。\n")
                        next_focus_override = None  # 不使用覆盖，按顺序进行
                    else:
                        # 只有当指定的焦点是下一个焦点时，才允许切换
                        next_focus_override = target - 1
                        print(f"\n【法官】指示切换到争议焦点 {target}。\n")
                        self.debate_history.append({
                            "dispute_index": point_index,
                            "dispute_focus": focus_point,
                            "round": round_num,
                            "role": "法官",
                            "content": f"切换至焦点 {target}：{focus_end_reason}"
                        })
                        round_record["judge"].append(focus_end_reason)
                        break

                if decision.get("end_stage", False):
                    focus_end_reason = decision.get("reason", "法官指示结束辩论阶段。")
                    end_stage_requested = True
                    print(f"\n【法官】指示结束辩论阶段：{focus_end_reason}\n")
                    self.debate_history.append({
                        "dispute_index": point_index,
                        "dispute_focus": focus_point,
                        "round": round_num,
                        "role": "法官",
                        "content": f"结束辩论阶段：{focus_end_reason}"
                    })
                    round_record["judge"].append(focus_end_reason)
                    break

                if round_num >= max_rounds:
                    focus_end_reason = f"已达到最大辩论轮数 {max_rounds}。"
                    print(f"\n争议焦点 {point_index} 已达到最大辩论轮数 ({max_rounds})，准备进入下一焦点。\n")
                    self.debate_history.append({
                        "dispute_index": point_index,
                        "dispute_focus": focus_point,
                        "round": round_num,
                        "role": "系统",
                        "content": focus_end_reason
                    })
                    round_record["system"].append(focus_end_reason)
                    break

            focus_history = self.debate_history[focus_start_index:]
            if not focus_end_reason:
                focus_end_reason = "讨论已达到阶段性目标，进入下一争议焦点。"
            if focus_point not in completed_focuses:
                completed_focuses.append(focus_point)

            if end_stage_requested:
                break

            # 更新焦点索引，确保按顺序进行，不跳过任何焦点
            if next_focus_override is not None and next_focus_override != focus_index:
                # 如果next_focus_override是下一个焦点，允许切换
                if next_focus_override == focus_index + 1:
                    focus_index = next_focus_override
                else:
                    # 如果跳过了中间焦点，按顺序进行并发出警告
                    print(f"\n【系统警告】检测到焦点索引可能跳过，当前焦点索引：{focus_index}，指定索引：{next_focus_override}，将按顺序进入下一个焦点 {focus_index + 1}。\n")
                    focus_index = focus_index + 1
            else:
                # 正常按顺序进入下一个焦点
                focus_index = focus_index + 1
            
            # 最终验证：确保焦点索引不会超出范围或回退
            if focus_index < 0 or focus_index >= total_focus:
                print(f"\n【系统错误】焦点索引 {focus_index} 超出范围 [0, {total_focus})，将结束辩论阶段。\n")
                break
            if focus_index <= point_index - 1:
                print(f"\n【系统错误】焦点索引 {focus_index} 小于等于已完成的焦点 {point_index - 1}，将按顺序进入下一个焦点 {point_index}。\n")
                focus_index = point_index

        if end_stage_requested:
            print("\n法官指示提前结束辩论阶段，立即进入总结陈词。\n")
            # Stage3: 只保存一个完整辩论记录txt
            if self.file_saver:
                stage = "stage3_debate"
                debate_history_txt = self._format_history_markdown("辩论历史", self.debate_history)
                self.file_saver.save_text(stage, "", "完整辩论记录.txt", debate_history_txt, as_markdown=False)
            self.trial_history.extend(self.debate_history)
            return self.debate_history
 
        # Stage3: 只保存一个完整辩论记录txt
        if self.file_saver:
            stage = "stage3_debate"
            debate_history_txt = self._format_history_markdown("辩论历史", self.debate_history)
            self.file_saver.save_text(stage, "", "完整辩论记录.txt", debate_history_txt, as_markdown=False)
        
        # 记录到庭审历史
        self.trial_history.extend(self.debate_history)
        
        return self.debate_history
    
    def stage4_closing_statements(self) -> Dict:
        """
        阶段4：总结陈词阶段
        Returns:
            包含双方总结陈词的字典
        """
        
        # 记录当前阶段开始时的历史长度，用于后续只保存本阶段的历史
        plaintiff_history_start = len(self.plaintiff_lawyer.history)
        defendant_history_start = len(self.defendant_lawyer.history)
        
        # 原告总结陈词
        print("\n【原告律师】正在准备总结陈词...")
        plaintiff_closing = self.plaintiff_lawyer.closing_statement(
            self.case_background,
            self.dispute_points,
            self.case_facts,
            self.evidence_full,
            self.trial_history
        )
        print(f"\n《原告总结陈词》：\n{plaintiff_closing}\n")
        
        # 实时推送原告总结陈词
        if self.message_callback:
            self.message_callback({
                "role": "原告律师",
                "content": plaintiff_closing,
                "stage": "总结陈词",
                "action": "closing_statement",
                "document_type": "原告总结陈词"
            })
        
        # 被告总结陈词
        print("\n【被告律师】正在准备总结陈词...")
        defendant_closing = self.defendant_lawyer.closing_statement(
            self.case_background,
            self.dispute_points,
            self.case_facts,
            self.evidence_full,
            self.trial_history
        )
        print(f"\n《被告总结陈词》：\n{defendant_closing}\n")
        
        # 实时推送被告总结陈词
        if self.message_callback:
            self.message_callback({
                "role": "被告律师",
                "content": defendant_closing,
                "stage": "总结陈词",
                "action": "closing_statement",
                "document_type": "被告总结陈词"
            })
        
        # 保存文件
        if self.file_saver:
            stage = "stage4_closing_statements"
            # Stage4: 保存双方的总结陈诏txt
            self.file_saver.save_text(stage, "", "原告总结陈词.txt", plaintiff_closing, as_markdown=False)
            self.file_saver.save_text(stage, "", "被告总结陈词.txt", defendant_closing, as_markdown=False)
        
        # 记录到庭审历史
        self.trial_history.extend([
            {"role": "原告律师", "content": f"总结陈词：{plaintiff_closing}"},
            {"role": "被告律师", "content": f"总结陈词：{defendant_closing}"}
        ])
        
        return {
            "plaintiff_closing": plaintiff_closing,
            "defendant_closing": defendant_closing
        }
    
    def stage5_judgment(self) -> str:
        """
        阶段5：判决阶段
        Returns:
            判决书
        """
        
        print("\n【法官】正在审理案件，准备判决...")
        judgment = self.judge.make_judgment(
            self.case_background,
            self.dispute_points,
            self.trial_history,
            self.case_facts,
            self.evidence_full
        )
        
        print("\n" + "=" * 80)
        print("《判决书》")
        print("=" * 80)
        print(f"\n{judgment}\n")
        
        # 实时推送判决书
        if self.message_callback:
            self.message_callback({
                "role": "法官",
                "content": judgment,
                "stage": "判决阶段",
                "action": "make_judgment",
                "document_type": "民事判决书"
            })
        
        self.trial_history.append({
            "role": "法官",
            "content": f"判决书：{judgment}"
        })
        
        # 保存文件
        if self.file_saver:
            stage = "stage5_judgment"
            # Stage5: 保存判决书md和完整庭审历史txt
            self.file_saver.save_text(stage, "", "民事判决书.md", judgment, as_markdown=True)
            
            print(f"📊 准备保存完整庭审历史，共 {len(self.trial_history)} 条记录")
            history_txt = self._format_history_markdown("完整庭审历史", self.trial_history)
            print(f"📊 格式化后的完整庭审历史长度: {len(history_txt)} 字符")
            self.file_saver.save_text(stage, "", "完整庭审历史.txt", history_txt, as_markdown=False)

        return judgment
    
    def run_full_trial(self, max_debate_rounds: int = 15) -> Dict:
        """
        运行完整庭审流程
        Args:
            max_debate_rounds: 最大辩论轮数
        Returns:
            完整的庭审结果
        """
        print("\n" + "=" * 80)
        print("📋 阶段1：观点形成")
        print("=" * 80)
        # 添加阶段标题到历史记录
        self.trial_history.append({
            "role": "系统",
            "content": "\n" + "=" * 80 + "\n📋 阶段1：观点形成\n" + "=" * 80
        })
        # 阶段1：观点形成
        stage1_result = self.stage1_viewpoint_formation()
        print(f"✅ 阶段1完成，历史记录数: {len(self.trial_history)}")
        
        print("\n" + "=" * 80)
        print("📋 阶段2：证据调查")
        print("=" * 80)
        # 添加阶段标题到历史记录
        self.trial_history.append({
            "role": "系统",
            "content": "\n" + "=" * 80 + "\n📋 阶段2：证据调查\n" + "=" * 80
        })
        # 阶段2：证据调查
        stage2_result = self.stage2_evidence_investigation()
        print(f"✅ 阶段2完成，历史记录数: {len(self.trial_history)}")
        
        print("\n" + "=" * 80)
        print(f"📋 阶段3：辩论（最大轮数: {max_debate_rounds}）")
        print("=" * 80)
        # 添加阶段标题到历史记录
        self.trial_history.append({
            "role": "系统",
            "content": "\n" + "=" * 80 + f"\n📋 阶段3：辩论（最大轮数: {max_debate_rounds}）\n" + "=" * 80
        })
        # 阶段3：辩论
        min_rounds_per_focus = min(max_debate_rounds, 2) if max_debate_rounds > 0 else 1
        stage3_result = self.stage3_debate(max_debate_rounds, min_rounds=min_rounds_per_focus)
        print(f"✅ 阶段3完成，历史记录数: {len(self.trial_history)}")
        
        print("\n" + "=" * 80)
        print("📋 阶段4：总结陈词")
        print("=" * 80)
        # 添加阶段标题到历史记录
        self.trial_history.append({
            "role": "系统",
            "content": "\n" + "=" * 80 + "\n📋 阶段4：总结陈词\n" + "=" * 80
        })
        # 阶段4：总结陈词
        stage4_result = self.stage4_closing_statements()
        print(f"✅ 阶段4完成，历史记录数: {len(self.trial_history)}")
        
        print("\n" + "=" * 80)
        print("📋 阶段5：判决")
        print("=" * 80)
        # 添加阶段标题到历史记录
        self.trial_history.append({
            "role": "系统",
            "content": "\n" + "=" * 80 + "\n📋 阶段5：判决\n" + "=" * 80
        })
        # 阶段5：判决
        judgment = self.stage5_judgment()
        print(f"✅ 阶段5完成，历史记录数: {len(self.trial_history)}")
        
        # 阶段6：最佳辩手评选（已禁用）
        
        stage6_result = None
        print("\n⚠️ 评分阶段已跳过（按用户要求暂时禁用）")
        
        # try:
        #     # 调用法官的新评分方法（过程评估 + 结果评估）
        #     print("⚡ 正在进行过程评估和结果评估...")
        #     evaluation_result = self.judge.evaluate_best_debater_v2(
        #         trial_history=self.trial_history,
        #         plaintiff_name="原告律师",
        #         defendant_name="被告律师",
        #         case_facts=self.case_facts,
        #         evidence=self.evidence_full,
        #         dispute_points=self.dispute_points or ""
        #     )
        #     
        #     # 准备模型名称字典
        #     model_names = {
        #         'plaintiff': self.plaintiff_model_name,
        #         'defendant': self.defendant_model_name,
        #         'judge': self.judge_model_name
        #     }
        #     
        #     # 将模型配置添加到评分数据中
        #     evaluation_result['模型配置'] = model_names
        #     
        #     # Stage6: 保存CSV格式的评分详情和最佳辩手txt
        #     if self.file_saver:
        #         from utils.csv_writer import write_evaluation_to_csv_v2
        #         import os
        #         
        #         stage = "stage6_best_debater_evaluation"
        #         
        #         # 保存CSV评分详情（使用新的写入函数）
        #         csv_file = os.path.join(self.file_saver.get_session_dir(), stage, "评分详情.csv")
        #         write_evaluation_to_csv_v2(csv_file, evaluation_result, model_names)
        #         
        #         # 提取最佳辩手
        #         best_debater = evaluation_result.get('最佳辩手', '未评选')
        #         
        #         # 基于评分细节生成评选理由
        #         print("⚡ 正在基于评分细节生成评选理由...")
        #         selection_reason = self.judge.generate_selection_reason_v2(evaluation_result)
        #         
        #         # 获取综合得分
        #         综合得分 = evaluation_result.get('综合得分', {})
        #         原告综合 = 综合得分.get('原告律师', {})
        #         被告综合 = 综合得分.get('被告律师', {})
        #         
        #         # 生成最佳辩手内容
        #         best_debater_content = f"""最佳辩手评选
# 
# ### 原告律师
# - 过程评估：{原告综合.get('过程评估得分', 0)}分
# - 结果评估：{原告综合.get('结果评估得分', 0)}分
# - 综合得分：{原告综合.get('综合得分', 0):.2f}分
# 
# ### 被告律师
# - 过程评估：{被告综合.get('过程评估得分', 0)}分
# - 结果评估：{被告综合.get('结果评估得分', 0)}分
# - 综合得分：{被告综合.get('综合得分', 0):.2f}分
# 
# ### 最佳辩手：{best_debater}
# 
# ### 评选理由：
# {selection_reason}
# """
        #         
        #         best_debater_file = os.path.join(self.file_saver.get_session_dir(), stage, "最佳辩手.txt")
        #         os.makedirs(os.path.dirname(best_debater_file), exist_ok=True)
        #         with open(best_debater_file, 'w', encoding='utf-8') as f:
        #             f.write(best_debater_content)
        #         
        #         print(f"✅ 最佳辩手记录已保存：{best_debater_file}")
        #     else:
        #         # 如果没有file_saver，也要赋值
        #         best_debater = evaluation_result.get('最佳辩手', '未评选')
        #     
        #     print(f"\n🏆 最佳辩手：{best_debater}")
        #     print(f"✅ 评分详情已保存为 CSV 格式")
        #     
        #     stage6_result = {
        #         'evaluation': evaluation_result,
        #         'best_debater': best_debater,
        #         'model_names': model_names
        #     }
        #     
        # except Exception as e:
        #     import traceback
        #     print(f"⚠️ 评分过程出错：{e}")
        #     print(traceback.format_exc())
        
        print("\n" + "=" * 80)
        print(f"🎉 完整庭审流程结束，共生成 {len(self.trial_history)} 条历史记录")
        print("=" * 80 + "\n")
        
        result = {
            "stage1": stage1_result,
            "stage2": stage2_result,
            "stage3": stage3_result,
            "stage4": stage4_result,
            "stage5": {"judgment": judgment},
            "full_history": self.trial_history
        }
        
        if stage6_result:
            result["stage6"] = stage6_result
        
        return result

