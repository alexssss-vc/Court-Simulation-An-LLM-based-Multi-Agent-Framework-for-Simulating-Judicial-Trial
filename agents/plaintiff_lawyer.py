"""原告律师智能体"""
import os
import json
import re
from typing import Dict, List, Optional
from agents.base_agent import BaseAgent
try:
    from langchain_core.messages import SystemMessage, HumanMessage
except ImportError:
    # 兼容旧版本
    from langchain.schema import SystemMessage, HumanMessage  # type: ignore[import-not-found]

from utils.template_loader import TemplateLoader


class PlaintiffLawyer(BaseAgent):
    """原告律师"""
    
    def __init__(self, law_retriever=None, prompts: dict = {}, model: Optional[str] = None, api_key: Optional[str] = None, base_url: Optional[str] = None, custom_llm=None):
        super().__init__(
            name="原告律师",
            role="原告律师角色",  # Or load from prompts if needed
            law_retriever=law_retriever,
            prompts=prompts,
            model=model,
            api_key=api_key,
            base_url=base_url,
            custom_llm=custom_llm
        )
        self.plaintiff_claim = None  # 原告诉求
    
    def _process_html_formatting(self, text: str) -> str:
        """
        处理HTML格式标签，将<center>等转换为标准格式，并移除残留的说明性文字
        
        注意：根据新的 prompt 设计，模型应该已经在生成时理解了模板中的说明并自行处理。
        此方法仅作为兜底清理，用于移除可能残留的说明性文字（如"（以上写明..."等）。
        """
        if not text:
            return text
        
        # 将 <center> 转换为 <div style="text-align: center">
        text = re.sub(r'<center>\s*\n*', '<div style="text-align: center">\n', text)
        text = re.sub(r'\n*\s*</center>', '\n</div>', text)
        
        # 将 <div align="right"> 转换为 <div style="text-align: right">
        text = re.sub(r'<div\s+align=["\']right["\']>\s*\n*', '<div style="text-align: right">\n', text)
        
        # 移除可能残留的说明性文字（兜底清理）
        # 只删除明确的说明性文字，如"（以上写明..."、"（选择式，如需则生成）"等
        # 注意：这里只删除包含特定关键词的说明性文字，不会删除所有括号内容
        text = re.sub(r'[（(][^）)]*以上[^）)]*[）)]', '', text)
        text = re.sub(r'[（(][^）)]*选择式[^）)]*[）)]', '', text)
        text = re.sub(r'[（(][^）)]*提示[^）)]*[）)]', '', text)
        text = re.sub(r'[（(][^）)]*说明[^）)]*[）)]', '', text)
        text = re.sub(r'[（(][^）)]*填写[^）)]*[）)]', '', text)
        
        # 清理多余的空白
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        return text.strip()
    
    def _replace_xx_placeholders(self, text: str, case_facts: str) -> str:
        """替换文本中的XX占位符为完整信息"""
        if not text:
            return text
        
        # 替换身份证号中的XXXX - 删除XXXX，保留前14位（如果案件事实中没有完整身份证号）
        # 身份证号格式：18位数字，前14位通常是地区码+出生日期
        text = re.sub(r'(\d{14})XXXX', r'\10000', text)  # 用0000补齐后4位
        
        # 尝试从案件事实中提取完整身份证号
        # 查找18位数字的身份证号模式
        id_card_pattern = r'\d{17}[\dXx]'
        id_cards_in_facts = re.findall(id_card_pattern, case_facts)
        
        # 如果找到身份证号，尝试匹配并替换
        # 这里可以根据姓名等信息进行匹配，但为了简单，我们只处理明显的模式
        
        # 替换地址中的XX占位符
        # 对于地址，如果案件事实中没有具体信息，我们用合理的描述替换XX
        # 例如："莞太路XX号XX小区XX栋XX房" -> "莞太路XX小区XX栋XX房"（删除XX号，保留其他）
        # 或者更智能：根据上下文推断合理的地址
        
        # 替换地址中的XX占位符为具体描述
        # 如果地址中有多个XX，我们至少保留地址的主要部分
        # 注意：按顺序删除，先删除较长的匹配（如XX街道），再删除较短的（如XX街）
        text = re.sub(r'XX街道', '', text)  # 删除XX街道
        text = re.sub(r'XX花园', '', text)  # 删除XX花园
        text = re.sub(r'XX路', '', text)  # 删除XX路
        text = re.sub(r'XX街', '', text)  # 删除XX街
        text = re.sub(r'XX小区', '', text)  # 删除XX小区
        text = re.sub(r'XX号', '', text)  # 删除XX号
        text = re.sub(r'XX栋', '', text)  # 删除XX栋
        text = re.sub(r'XX房', '', text)  # 删除XX房
        text = re.sub(r'XX室', '', text)  # 删除XX室
        text = re.sub(r'XX幢', '', text)  # 删除XX幢
        text = re.sub(r'XX区', '', text)  # 删除XX区（如果出现在地址中）
        text = re.sub(r'XX市', '', text)  # 删除XX市（如果出现在地址中）
        text = re.sub(r'XX省', '', text)  # 删除XX省（如果出现在地址中）
        
        # 清理多余的逗号、空格和标点（但保留换行符）
        text = re.sub(r'，\s*，', '，', text)  # 删除连续的逗号
        text = re.sub(r'，\s*$', '', text)  # 删除末尾的逗号
        # 只合并连续的空格和制表符，不合并换行符
        text = re.sub(r'[ \t]+', ' ', text)  # 合并多个空格和制表符，但保留换行符
        text = re.sub(r'\s*，\s*', '，', text)  # 规范化逗号前后的空格
        
        # 清理删除XX占位符后可能产生的多余逗号和空格
        text = re.sub(r'，\s*，', '，', text)  # 再次删除连续的逗号（可能由删除XX占位符产生）
        text = re.sub(r'，\s*$', '', text)  # 再次删除末尾的逗号
        text = re.sub(r'^\s*，', '', text, flags=re.MULTILINE)  # 删除行首的逗号
        
        return text
    
    @staticmethod
    def _remove_empty_role_lines(text: str) -> str:
        """移除内容为'无'的角色行（如'法定代理人：无'、'委托代理人：无'等）"""
        if not text:
            return text
        
        import re
        lines = text.split('\n')
        result_lines = []
        
        empty_role_pattern = re.compile(
            r'^\s*(法定代表人|委托代理人|法定代理人|第三人)\s*[：:]\s*(无|无。|不详|不适用|N/A|-)\s*\.?\s*$'
        )
        
        for line in lines:
            if empty_role_pattern.match(line.strip()):
                continue
            result_lines.append(line)
        
        result = '\n'.join(result_lines)
        result = re.sub(r'\n{3,}', '\n\n', result)
        
        return result
    
    def form_claim(
        self,
        case_facts: str,
        evidence: str,
    ) -> Dict[str, str]:
        """
        生成原告诉求与完整起诉状（诉讼请求部分与原告诉求保持一致）
        """
        stage_prompt = self.prompts['原告律师']['观点形成']
        system_prompt = self.prompts['原告律师']['角色设定'] + stage_prompt['任务']
        output_format = stage_prompt['输出格式要求']
        
        # 检索相关法条
        laws = self.retrieve_laws(case_facts) or "（当前未检索到额外法律条文，可结合案卷自行引用。）"
        
        # 使用 TemplateLoader 获取完整提示，包括范例、填写说明和模板
        loader = TemplateLoader()
        integrated_prompt = loader.get_complaint_prompt()
        
        # 第一步：生成原告诉求，使用整合提示让模型学习范例
        claim_human_prompt = (
            f"{integrated_prompt}\n\n"  # Integrate full prompt with examples and instructions
            "现在，请依据以下材料生成原告诉求：\n\n"
            f"案件事实材料：\n{case_facts}\n\n"
            f"证据材料：\n{evidence}\n\n"
            f"可参考法律条文：\n{laws}\n\n"
            "请严格遵循输出格式要求，仅输出一份结构化的原告诉求：\n"
            f"{output_format}\n"
        )
        
        claim_messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=claim_human_prompt),
        ]
        claim_response = self._invoke_llm(claim_messages)
        claim_text = (claim_response.content or "").strip()
        
        claims_list = self._extract_claims(claim_text)
        claims_markdown = "\n".join(claims_list) if claims_list else claim_text
        
        # 生成原告诉求的 Markdown 格式（纯文本解析，无需JSON）
        claim_markdown_sections = ["# 原告诉求"]
        
        # 从文本中提取案件类型分析
        case_type = self._extract_section(claim_text, "案件类型分析")
        if case_type:
            claim_markdown_sections.append(f"## 案件类型分析\n{case_type}")
        
        # 添加诉讼请求
        if claims_list:
            claim_markdown_sections.append("## 诉讼请求")
            for idx, item in enumerate(claims_list, 1):
                # 移除已有的序号前缀
                clean_item = re.sub(r'^\d+\.\s*', '', item)
                claim_markdown_sections.append(f"{idx}. {clean_item}")
        
        # 从文本中提取事实与理由
        facts = self._extract_section(claim_text, "事实与理由")
        if facts:
            claim_markdown_sections.append(f"## 事实与理由\n{facts}")
        
        # 如果什么都没提取到，直接使用原文
        if len(claim_markdown_sections) == 1:
            claim_markdown_sections.append(claim_text)

        claim_markdown = "\n\n".join(claim_markdown_sections)

        # 第二步：生成完整起诉状
        template_source_text = "data/起诉状模板（详细版）.md" # This line is removed as per the new_code, as template is now integrated
        template_block = ""
        # The following block is removed as per the new_code, as template is now integrated
        # if template:
        #     template_block = (
        #         f"模板来源：{template_source_text}\n"
        #         "请严格依据下列《民事起诉状》模板的章节结构、标题格式与排版生成完整文书（Markdown格式）：\n"
        #         f"{template}\n\n"
        #         "写作要求：\n"
        #         "- 全文必须使用 Markdown 语法，保留模板中的层级标题、分隔线和列表结构；\n"
        #         "- 模板中的 `【】` 及反引号内容需替换为本案具体信息；\n"
        #         "- 『诉讼请求』章节必须逐条引用以下原告诉求，保持文字完全一致：\n"
        #         f"{claims_markdown}\n"
        #         "- 引用证据时请标明来源编号或名称，法律条文以 Markdown 列表形式呈现；\n"
        #         "- 起诉状正文不限制字数，但需保持专业、严谨、正式。\n\n"
        #     )

        # The following block is removed as per the new_code, as template is now integrated
        # complaint_instruction = (
        #     "请在生成起诉状时遵循以下附加要求：\n"
        #     "1. 起诉状的《诉讼请求》部分必须与原告诉求完全一致。\n"
        #     "2. 其余章节可以根据案情细化事实与理由，但须保留模板结构。\n"
        #     "3. 若模板中存在 `【】` 或反引号括起内容，必须替换为本案的具体信息，避免保留占位符。\n"
        #     "4. 输出格式必须为 Markdown，保留模板中的标题层级与分隔线。\n\n"
        # )

        complaint_prompt = (
            f"{integrated_prompt}\n\n"
            f"## 案件材料\n"
            f"案件事实材料：\n{case_facts}\n\n"
            f"证据材料：\n{evidence}\n\n"
            f"可参考法律条文：\n{laws}\n\n"
            f"原告诉求（请在模板的'请求事项'部分逐条填写）：\n{claims_markdown}\n\n"
            f"## 重要提醒\n"
            f"1. **你必须严格按照模板格式生成，就像在模板中填空一样**\n"
            f"2. **保留模板的所有结构、标题、段落格式，不得改变**\n"
            f"3. **将模板中的占位符（如[姓名]、[详细地址]、[身份证号]、[联系电话]等）替换为本案的具体信息**\n"
            f"4. **所有信息必须填写完整，包括身份证号、电话号码、联系方式、详细地址等，不得使用 xxx、***、XX 或任何遮盖形式，必须填写完整的真实信息。如果案件材料中没有提供具体地址，请根据案件事实合理推断并填写完整地址，绝对不要使用任何形式的XX占位符，包括但不限于：'XX路'、'XX街道'、'XX街'、'XX号'、'XX小区'、'XX栋'、'XX房'、'XX室'、'XX幢'、'XX花园'、'XX区'、'XX市'、'XX省'等。必须填写完整的、真实的地址信息**\n"
            f"5. **在模板的'请求事项'部分，逐条填写上述原告诉求**\n"
            f"6. **在模板的'事实与理由'部分，填写详细的事实和法律依据**\n"
            f"7. **关于格式要求：模板中的 `<center>` 标签表示内容需要居中显示，`<div align=\"right\">` 表示内容需要右对齐。生成时，请使用 `<div style=\"text-align: center\">` 和 `<div style=\"text-align: right\">` 来实现这些格式效果，不要保留原始的 `<center>` 标签**\n"
            f"8. **重要：模板中括号内的内容（如'（以上写明...'）是提示语，用于指导如何填写，不要将这些提示语包含在最终生成的文书中。生成时应该直接填写实际内容，而不是保留提示语**\n"
            f"9. **输出必须完全符合模板格式，不得自行改变结构**\n"
            f"10. **禁止使用任何表情符号、emoji、特殊符号（如✓、✗、✅、❌、⚠等），只使用纯文本**\n\n"
            f"现在请严格按照模板格式生成完整的《民事起诉状》。"
        )

        complaint_messages = [
            SystemMessage(content=system_prompt + "\n你已经完成原告诉求，现在继续撰写完整的民事起诉状。"),
            HumanMessage(content=complaint_prompt),
        ]
        complaint_response = self._invoke_llm(complaint_messages)
        complaint_text = (complaint_response.content or "").strip()
        
        # 后处理：将HTML标签转换为标准格式
        complaint_text = self._process_html_formatting(complaint_text)
        
        # 后处理：替换XX占位符为完整信息
        complaint_text = self._replace_xx_placeholders(complaint_text, case_facts)
        
        # 后处理：移除"法定代理人：无"、"委托代理人：无"、"法定代表人：无"、"第三人：无"等行
        complaint_text = self._remove_empty_role_lines(complaint_text)

        self.add_to_history(self.name, f"原告诉求：{claim_text}")
        self.add_to_history(self.name, f"民事起诉状：{complaint_text}")

        return {
            "claim": claim_text,
            "complaint": complaint_text,
            "claim_markdown": claim_markdown,
        }

    def _extract_claims(self, claim_text: str) -> List[str]:
        """从原告诉求文本中提取诉讼请求条目（纯文本解析）。"""
        claims: List[str] = []
        if not claim_text:
            return claims
        
        # 直接从文本中提取编号开头的行
        for line in claim_text.splitlines():
            stripped = line.strip()
            if stripped.startswith(("1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.", "9.", "10.")):
                claims.append(stripped)
            elif stripped.startswith("-") and not stripped.startswith("---"):  # 排除分隔线
                claims.append(stripped)
        return claims
    
    def _extract_section(self, text: str, section_name: str) -> Optional[str]:
        """从文本中提取指定段落的内容。"""
        if not text or not section_name:
            return None
        
        lines = text.splitlines()
        in_section = False
        section_content = []
        
        for line in lines:
            stripped = line.strip()
            # 检查是否是目标段落的开始
            if stripped.startswith(section_name) and ("：" in stripped or ":" in stripped):
                in_section = True
                # 提取冒号后的内容
                if "：" in stripped:
                    content_after_colon = stripped.split("：", 1)[1].strip()
                else:
                    content_after_colon = stripped.split(":", 1)[1].strip()
                if content_after_colon:
                    section_content.append(content_after_colon)
                continue
            
            # 检查是否进入了新的段落
            if in_section:
                # 如果遇到新的段落标题，停止提取
                if ("：" in stripped or ":" in stripped) and len(stripped.split("：")[0] if "：" in stripped else stripped.split(":")[0]) <= 10:
                    # 可能是新段落，检查是否以常见段落名开头
                    if any(stripped.startswith(s) for s in ["案件类型分析", "诉讼请求", "事实与理由"]):
                        break
                section_content.append(line)
        
        return "\n".join(section_content).strip() if section_content else None
    
    def debate(
        self,
        dispute_points: str,
        current_focus: str,
        opponent_argument: str,
        round_num: int,
        case_facts: str,
        evidence: str,
        history: List[Dict],
        judge_instruction: str = "",
        self_history: Optional[List[str]] = None,
        opponent_history: Optional[List[str]] = None,
        focus_history: Optional[List[str]] = None,
        completed_focuses: Optional[List[str]] = None,
        total_focuses: Optional[List[str]] = None,
        evidence_catalog: str = "",
        regenerate_notice: str = "",
    ) -> str:
        """
        辩论
        Args:
            dispute_points: 争议焦点
            opponent_argument: 对方的论点
            round_num: 辩论轮次
            case_facts: 案件事实
            evidence: 证据
            history: 庭审历史
            judge_instruction: 法官指令
            self_history: 我方最近发言摘要列表
            opponent_history: 对方最近发言摘要列表
            focus_history: 当前焦点的轮次历史摘要
            completed_focuses: 已经讨论完成的焦点列表
            total_focuses: 所有争议焦点列表
        Returns:
            辩论发言
        """
        stage_prompt = self.prompts['原告律师']['辩论阶段']
        system_prompt = self.prompts['原告律师']['角色设定'] + stage_prompt['任务']
        output_format = stage_prompt['输出格式要求']
        reminders: List[str] = []

        self_history = self_history or []
        opponent_history = opponent_history or []
        focus_history = focus_history or []
        completed_focuses = completed_focuses or []
        total_focuses = total_focuses or []
        judge_instruction = judge_instruction.strip()

        laws = self.retrieve_laws(f"{current_focus} {opponent_argument}")
        if not laws:
            laws = "（当前未检索到额外法律条文，可结合案卷自行引用。）"

        def _format_bullet(items: List[str], empty_hint: str) -> str:
            if not items:
                return f"- {empty_hint}"
            return "\n".join(f"- {item}" for item in items)

        def _format_history(entries: List[Dict]) -> str:
            if not isinstance(entries, list):
                return "无"
            tail = entries[-10:]
            if not tail:
                return "无"
            return "\n".join(f"- {item.get('role', '未知')}: {item.get('content', '')}" for item in tail)

        completed_text = "、".join(completed_focuses) if completed_focuses else "无"
        remaining_focuses = [
            focus for focus in total_focuses
            if focus not in completed_focuses and focus != current_focus
        ]
        remaining_text = "、".join(remaining_focuses) if remaining_focuses else "无"

        reminders_text = "\n".join(f"- {rule}" for rule in reminders) if reminders else "- 紧扣当前焦点，提供新的事实/证据/法律条文，并避免重复。"
        # 法官指令处理：如果法官禁止发言或要求特定行为，必须严格遵循
        judge_section = judge_instruction if judge_instruction else "无"
        if judge_instruction:
            judge_lower = judge_instruction.lower()
            if any(keyword in judge_lower for keyword in ["禁止发言", "不得发言", "暂停发言", "不要发言", "禁止", "不得"]):
                # 如果法官禁止发言，返回空内容
                return ""
            # 如果法官要求特定行为，在提示中强调必须遵循
            if any(keyword in judge_lower for keyword in ["必须", "应当", "需要", "要求"]):
                reminders_text = f"**⚠️ 法官指令（必须严格遵循）：{judge_instruction}**\n{reminders_text}"

        evidence_section = evidence_catalog.strip() if evidence_catalog else ""
        regenerate_notice = regenerate_notice.strip()

        prompt = (
            f"# 庭审上下文\n"
            f"- 当前争议焦点：{current_focus}\n"
            f"- 已完成焦点：{completed_text}\n"
            f"- 待处理焦点：{remaining_text}\n"
            f"- 法官最新指令：{judge_section}\n"
            f"- 对方最近要点：\n{_format_bullet(opponent_history, '尚无，需要直接开篇抢占理由。')}\n"
            f"- 我方最近观点（请勿重复）：\n{_format_bullet(self_history, '本轮需输出全新论点。')}\n\n"
            f"# 焦点历史摘要（最近几条）\n{_format_bullet(focus_history, '这是该焦点的第一轮，请主动设定辩论节奏。')}\n\n"
            f"# 可引用证据（仅限 @evidence_raw.txt 中列举）\n"
            f"{evidence_section if evidence_section else '- 若需引用证据，请从 @evidence_raw.txt 中选择，并写明名称。'}\n\n"
            f"# 可参考法律检索\n{laws}\n\n"
            f"# 历史对话（最近片段）\n{_format_history(history)}\n\n"
            f"# 系统提醒\n"
            f"{regenerate_notice if regenerate_notice else '- 无附加提醒，仍须确保输出与既往轮次差异明显。'}\n\n"
            f"# 行动守则\n{reminders_text}\n\n"
            f"# 输出格式\n{output_format}\n"
            f"请务必引用新的事实、证据或法律依据，回应对方，并在不超过1000字内完成发言。这是第 {round_num} 轮。"
        )

        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        
        response = self._invoke_llm(messages)
        argument = response.content
        
        # 尝试从JSON格式中提取"辩论内容"，如果解析失败则直接返回原内容
        argument = self._extract_debate_content(argument)
        
        self.add_to_history(self.name, f"第{round_num}轮辩论：{argument}")
        
        return argument
    
    def _extract_debate_content(self, content: str) -> str:
        """从JSON格式中提取辩论内容，如果解析失败则直接返回原内容"""
        if not content:
            return content
        
        import json
        import re
        
        content = content.strip()
        
        # 尝试解析JSON格式
        try:
            # 尝试直接解析整个内容
            data = json.loads(content)
            if isinstance(data, dict):
                # 提取"辩论内容"字段
                debate_content = data.get("辩论内容", "")
                if debate_content:
                    return debate_content.strip()
        except (json.JSONDecodeError, ValueError):
            pass
        
        # 尝试从代码块中提取JSON
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', content, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                if isinstance(data, dict):
                    debate_content = data.get("辩论内容", "")
                    if debate_content:
                        return debate_content.strip()
            except (json.JSONDecodeError, ValueError):
                pass
        
        # 如果无法解析JSON，直接返回原内容
        return content
    
    def group_evidence(
        self,
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
    ) -> List[List[Dict]]:
        """
        对证据进行分组，确保每组中的证据ID不重复
        Args:
            evidence_list: 证据列表
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
        Returns:
            分组后的证据列表，每个元素是一个证据组（证据列表）
        """
        if not evidence_list:
            return []
        
        stage_prompt = self.prompts.get('原告律师', {}).get('证据调查', {})
        system_prompt = self.prompts['原告律师']['角色设定'] + stage_prompt.get('任务', '')
        prompt_template = stage_prompt.get('group_evidence_prompt', '')
        
        # 只使用传入的证据列表，确保只对原告证据进行分组
        evidence_ids_in_list = [e.get('id') for e in evidence_list]
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')[:100]}"
            for e in evidence_list
        ])
        
        if prompt_template:
            prompt = prompt_template.format(
                case_facts=case_facts,
                evidence_full=evidence_full,
                dispute_points=dispute_points,
                evidence_text=evidence_text,
            )
        else:
            prompt = (
                f"案件事实：\n{case_facts}\n\n"
                f"争议焦点：\n{dispute_points}\n\n"
                f"**重要：以下是你需要分组的证据列表（仅包含原告方的证据）：**\n"
                f"证据列表：\n{evidence_text}\n\n"
                f"**⚠️ 关键要求：**\n"
                f"1. **你只能对上述证据列表中的证据进行分组，绝对禁止包含其他证据（如被告的证据）**\n"
                f"2. **可用的证据ID只有：{evidence_ids_in_list}，返回的分组中只能包含这些ID**\n"
                f"3. 每组中的证据ID不能重复\n"
                f"4. 每组可以包含1条或多条证据\n"
                f"5. 优先将证明同一事实或同一争议焦点的多个证据组合在一起\n"
                f"6. 返回JSON格式：{{\"groups\": [[证据ID列表1], [证据ID列表2], ...]}}\n"
            )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages, silent=True)  # 静默模式，分组过程无需输出
        
        try:
            # 提取JSON内容（处理markdown代码块格式）
            import re
            content = response.content.strip()
            # 尝试提取```json ... ```代码块中的内容
            json_match = re.search(r'```(?:json)?\s*([\s\S]*?)```', content)
            if json_match:
                content = json_match.group(1).strip()
            result = json.loads(content)
            groups = result.get('groups', [])
            
            # 验证分组结果：确保每组中的证据ID不重复，且不同组之间也没有重复的证据ID
            seen_ids = set()  # 全局已使用的证据ID集合
            valid_groups = []
            
            for group in groups:
                # 第一步：组内去重
                group = list(dict.fromkeys(group))
                
                # 第二步：过滤掉已经在其他组中使用的证据ID
                valid_group = [eid for eid in group if eid not in seen_ids]
                
                # 第三步：如果该组还有未使用的证据，添加到结果中
                if valid_group:
                    seen_ids.update(valid_group)  # 标记这些证据ID已被使用
                    valid_groups.append(valid_group)
            
            groups = valid_groups
            
            # 最终验证：确保没有重复
            all_evidence_ids = []
            for group in groups:
                all_evidence_ids.extend(group)
            
            if len(all_evidence_ids) != len(set(all_evidence_ids)):
                print("⚠️ 严重警告：去重后仍然存在重复的证据ID，将进行二次去重")
                # 二次去重：如果还有重复，强制去重
                seen_ids = set()
                final_groups = []
                for group in groups:
                    final_group = [eid for eid in group if eid not in seen_ids]
                    if final_group:
                        seen_ids.update(final_group)
                        final_groups.append(final_group)
                groups = final_groups
            
            # 将证据ID列表转换为证据对象列表
            # 首先过滤掉不在传入证据列表中的证据ID
            evidence_dict = {e.get('id'): e for e in evidence_list}
            valid_evidence_ids = set(evidence_dict.keys())
            
            grouped_evidence = []
            for group_ids in groups:
                # 过滤掉不在传入证据列表中的证据ID
                valid_group_ids = [eid for eid in group_ids if eid in valid_evidence_ids]
                if not valid_group_ids:
                    continue  # 如果该组所有证据都不在列表中，跳过该组
                group_evidence = [evidence_dict.get(eid) for eid in valid_group_ids if evidence_dict.get(eid)]
                if group_evidence:
                    grouped_evidence.append(group_evidence)
            
            return grouped_evidence
        except (json.JSONDecodeError, KeyError):
            # JSON解析失败时静默回退，将每个证据单独成组
            return [[e] for e in evidence_list]
    
    def present_evidence(
        self,
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        presented_evidence_ids: List[int] = None,
        must_group: bool = False,
    ) -> Dict:
        """
        出示证据
        Args:
            evidence_list: 可用证据列表
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
            presented_evidence_ids: 已出示的证据ID列表
        Returns:
            举证结果字典
        """
        stage_prompt = self.prompts.get('原告律师', {}).get('证据调查', {})
        system_prompt = self.prompts['原告律师']['角色设定'] + stage_prompt.get('任务', '')
        output_format = stage_prompt.get('输出格式要求', '')
        prompt_template = stage_prompt.get('present_evidence_prompt', '')
        
        presented_evidence_ids = presented_evidence_ids or []
        available_evidence = [
            e for e in evidence_list 
            if e.get('id') not in presented_evidence_ids and e.get('presented_by') == 'plaintiff'
        ]
        
        if not available_evidence:
            return {
                "evidence_ids": [],
                "evidence_names": [],
                "evidence_source": "",
                "purpose": "",
                "presentation": "原告方已出示所有证据。"
            }
        
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')}"
            for e in available_evidence[:10]  # 限制显示数量
        ])
        
        # 计算可用证据数量
        available_count = len(available_evidence)
        # must_group参数由调用方传入，表示是否必须按组出示（当证据总数>5时）
        
        if prompt_template:
            # 根据must_group生成不同的规则文本
            if must_group:
                available_ids = [e.get('id') for e in available_evidence]
                evidence_presentation_rule = f"**⚠️ 重要要求：当前可用证据数量为{available_count}条（大于5条），必须按组出示证据。**\n**⚠️ 核心原则：优先将证明同一事实或同一争议焦点的多个证据组合在一起。建议每次选择2-5条相关证据作为一组。每组可以包含1条或多条证据，但必须使用\"证据组X：\"格式。**\n**⚠️ 关键限制：每次只能出示一组证据（可以是1条或多条），绝对禁止一次性出示多组证据。你只能选择一组证据，在evidence_ids中只包含这一组的证据编号（且不能有重复），在presentation中只写这一组的举证陈述。**\n**⚠️ 绝对禁止：已出示证据ID列表 {presented_evidence_ids} 中的证据绝对不能再次选择，只能从可用证据编号 {available_ids} 中选择。**\n**⚠️ 禁止重复：每组证据中的证据ID不能重复，且不能包含已出示的证据。**"
                evidence_grouping_rule = f"1. **⚠️ 重要要求：你必须按组出示证据，优先将证明同一事实或同一争议焦点的多个证据组合在一起。每组可以包含1条或多条证据，但必须使用\"证据组X：\"格式。建议每次选择2-5条相关证据作为一组，如果某条证据与其他证据相关性不强，也可以单独作为一组出示。**\n**⚠️ 关键：每次只能选择一组证据，不能一次性选择多组证据。在evidence_ids中只包含当前这一组的证据编号，在presentation中只写当前这一组的举证陈述（包括\"出示证据：\"、\"证据组X：证据X、证据Y\"、\"证明目的：XXX\"三部分）。**\n"
                single_evidence_rule = "4. **⚠️ 即使只出示单个证据，也必须使用\"证据组X：\"格式，不能省略证据组编号。**"
            else:
                evidence_presentation_rule = f"**重要：当前可用证据数量为{available_count}条（小于等于5条）。根据案情复杂度决定出示方式：如果案情复杂，应该将证明同一事实或同一争议焦点的多个证据作为一组出示；如果案情简单，可以一条一条出示。**"
                evidence_grouping_rule = "1. **如果你将多个证据作为一组出示（如证据1、2、3），必须在evidence_ids中包含该组的所有证据编号，不得只选择其中一个。例如：如果选择证据1、2、3作为一组，则evidence_ids必须为[1, 2, 3]，不能只写[1]。**\n"
                single_evidence_rule = "4. **如果只出示单个证据，则不需要标注证据组编号，也不需要说明来源，直接说明证据名称和证明目的即可。**"
            
            prompt = prompt_template.format(
                case_facts=case_facts,
                evidence_full=evidence_full,
                dispute_points=dispute_points,
                evidence_text=evidence_text,
                presented_evidence_ids=presented_evidence_ids,
                available_count=available_count,
                must_group=must_group,
                evidence_presentation_rule=evidence_presentation_rule,
                evidence_grouping_rule=evidence_grouping_rule,
                single_evidence_rule=single_evidence_rule
            ) + f"\n{output_format}"
        else:
            # 回退到旧的硬编码方式
            if must_group:
                evidence_presentation_rule = f"**重要要求：当前可用证据数量为{available_count}条（大于5条），必须按组出示证据。**\n**核心原则：优先将证明同一事实或同一争议焦点的多个证据组合在一起。建议每次选择2-5条相关证据作为一组。每组可以包含1条或多条证据，但必须使用\"证据组X：\"格式。**"
            else:
                evidence_presentation_rule = f"**重要：当前可用证据数量为{available_count}条。根据案情复杂度决定出示方式：如果案情复杂，应该将证明同一事实或同一争议焦点的多个证据作为一组出示；如果案情简单，可以一条一条出示。**"
            
            prompt = (
                f"案件事实：\n{case_facts}\n\n"
                f"证据材料：\n{evidence_full}\n\n"
                f"争议焦点：\n{dispute_points}\n\n"
                f"可用证据列表：\n{evidence_text}\n\n"
                f"已出示证据ID：{presented_evidence_ids}\n\n"
                f"**重要：已出示证据ID列表中的证据绝对不能再次出示。你只能从可用证据列表中选择，且不能选择已出示证据ID列表中的任何证据。**\n\n"
                f"请从可用证据中选择一个或多个证据。{evidence_presentation_rule}\n\n"
                f"**重要要求：**\n"
                f"0. **绝对禁止重复出示已出示的证据。已出示证据ID列表中的证据（{presented_evidence_ids}）绝对不能再次选择。你只能从可用证据列表中选择未出示过的证据。**\n"
                f"0. **严格禁止在举证陈述中包含任何形式的证据预告或后续计划，包括但不限于：\"下一步拟出示证据\"、\"后续举证预告\"、\"后续举证\"、\"下一步拟\"、\"证据预告\"、\"将在下一阶段申请\"、\"申请法院依职权调取\"、\"下一组拟出示\"、\"下一步\"+\"出示\"等任何提及未来证据或后续步骤的内容。只说明当前出示的证据即可。**\n"
                f"0.0. **严格禁止在证明目的中使用\"待说明\"、\"待填写\"、\"待补充\"等占位符。证明目的必须提供具体、明确的说明，说明该证据或证据组要证明什么事实。如果无法确定具体证明目的，必须根据证据内容和案件情况合理推断并说明。**\n"
                f"0.1. **严格禁止在举证陈述中使用任何书状格式或格式化内容，包括但不限于：**\n"
                f"   - 开头格式：\"尊敬的审判长、审判员：\"、\"作为本案XX的代理人，现依法向法庭出示证据。\"、\"出示证据清单\"等\n"
                f"   - 结尾格式：\"以上证据原件均已备齐，可供法庭核对。\"、\"恳请法庭依法予以采信。\"、\"请求法庭对该组证据予以采信\"、\"代理人：（签名）\"、\"执业律师事务所\"、\"日期：\"、\"（签名）\"等\n"
                f"   - 证据形式说明：\"形式：书证（复印件）\"、\"形式：书证\"、\"形式：\"等任何包含\"形式：\"的内容\n"
                f"   举证陈述应该直接说明证据内容，不需要任何格式化的开头、结尾或形式说明。**\n"
                f"0.2. **严格禁止使用任何表情符号、emoji、特殊符号（如✓、✗、✅、❌、⚠等），只使用纯文本。**\n"
                f"1. **如果你将多个证据作为一组出示（如证据1、2、3），必须在evidence_ids中包含该组的所有证据编号，不得只选择其中一个。例如：如果选择证据1、2、3作为一组，则evidence_ids必须为[1, 2, 3]，不能只写[1]。**\n"
                f"1.1. **⚠️ 重要：当证据总数>5时，必须按组出示证据。优先将证明同一事实或同一争议焦点的多个证据组合在一起。建议每次选择2-5条相关证据作为一组。每组可以包含1条或多条证据。**\n"
                f"2. **如果你将多个证据作为一组出示，必须在举证陈述中按照以下格式输出（简洁版，无内容摘要）：**\n"
                f"   - 首行写：\"出示证据：\"\n"
                f"   - 下一行写：\"证据组X：证据1、证据2、证据3\"（X为证据组编号，**必须严格根据已出示证据ID列表来判断已出示的证据组数量，然后确定新的证据组编号。**判断方法：查看已出示证据ID列表，如果列表为空或只包含单个证据ID，说明这是第一次出示证据组，写\"证据组一：\"；如果列表包含多个连续的证据ID（如[1, 2, 3]），说明已经出示过1个证据组，新出示的应该写\"证据组二：\"；如果列表包含更多证据ID（如[1, 2, 3, 4, 5]），说明已经出示过2个证据组，新出示的必须写\"证据组三：\"，以此类推。**绝对禁止重复使用相同的证据组编号，每次出示新证据组时编号必须递增。**直接列出该组包含的所有证据标号，用顿号分隔。**\n"
                f"   - 再下一行写：\"证明目的：XXX\"（仅说明组整体要证明的事实，不逐条描述内容）\n"
                f"   - **禁止出现\"内容摘要\"、逐条内容细目或长篇展开，只保留以上三行。**\n"
                f"3. **每次出示证据组时，都必须有明确的证据组标注，不得遗漏。**\n"
                f"3.1. **重要：证据组编号必须严格连续递增，绝对禁止重复使用相同的编号。**你必须仔细查看已出示证据ID列表，根据已出示的证据组数量来确定新的证据组编号。判断规则：\n"
                f"   - 如果已出示证据ID列表为空或只包含单个证据ID，说明这是第一次出示证据组，写\"证据组一：\"\n"
                f"   - 如果已出示证据ID列表包含多个连续的证据ID（如[1, 2, 3]），说明已经出示过1个证据组，新出示的必须写\"证据组二：\"\n"
                f"   - 如果已出示证据ID列表包含更多证据ID（如[1, 2, 3, 4, 5]），说明已经出示过2个证据组，新出示的必须写\"证据组三：\"\n"
                f"   - 以此类推，每次出示新证据组时，编号必须比之前所有证据组的编号大1。**例如：如果之前已经出示过\"证据组一\"，那么新出示的必须是\"证据组二\"，不能再次使用\"证据组一\"。**\n"
                f"3.2. **关键：证明目的必须是针对整个证据组的，不是针对每条证据的。你需要说明这组证据作为一个整体要证明什么事实，而不是分别说明每条证据的证明目的。**\n"
            )
            if must_group:
                prompt += (
                    f"4. **⚠️ 重要：即使只出示单个证据，也必须使用\"证据组X：\"格式，不能省略证据组编号。例如：\"证据组一：证据1\"。**\n\n"
                )
            else:
                prompt += (
                f"4. **如果只出示单个证据，则不需要标注证据组编号，也不需要说明来源，直接说明证据名称和证明目的即可。**\n\n"
            )
            prompt = prompt + f"{output_format}"
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages, silent=True)  # 静默模式，避免流式输出JSON
        
        try:
            # 提取JSON内容（处理markdown代码块格式）
            import re
            content = response.content.strip()
            json_match = re.search(r'```(?:json)?\s*([\s\S]*?)```', content)
            if json_match:
                content = json_match.group(1).strip()
            result = json.loads(content)
        except json.JSONDecodeError:
            # 尝试从响应内容中提取证明目的
            purpose_from_content = ""
            if "证明目的" in response.content:
                import re
                purpose_match = re.search(r'证明目的[：:]\s*(.+?)(?:\n|$)', response.content)
                if purpose_match:
                    purpose_from_content = purpose_match.group(1).strip()
            
            result = {
                "evidence_ids": [available_evidence[0].get('id')] if available_evidence else [],
                "evidence_names": [available_evidence[0].get('name', '')] if available_evidence else [],
                "evidence_source": "由原告提供",
                "purpose": purpose_from_content if purpose_from_content and purpose_from_content != "待说明" else "该证据用于证明案件相关事实",
                "presentation": response.content
            }
        
        # 构建完整的举证发言
        evidence_names = result.get('evidence_names', [])
        evidence_ids = result.get('evidence_ids', [])
        evidence_source = result.get('evidence_source', '')
        purpose = result.get('purpose', '')
        presentation = result.get('presentation', '')

        # 重要：确保evidence_ids中的证据都在available_evidence中，且不在已出示列表中
        # 这是双重检查，防止LLM返回已出示的证据
        if evidence_ids:
            # 验证evidence_ids是否都在available_evidence中
            available_ids = [e.get('id') for e in available_evidence]
            # 过滤掉不在可用列表中的证据，以及已在已出示列表中的证据
            evidence_ids = [
                eid for eid in evidence_ids 
                if eid in available_ids and eid not in presented_evidence_ids
            ]
            if not evidence_ids:
                # 如果所有证据都不在可用列表中或都已出示，fallback到第一个可用证据
                if available_evidence:
                    evidence_ids = [available_evidence[0].get('id')]
                    evidence_names = [available_evidence[0].get('name', '')]
                else:
                    evidence_ids = []
                    evidence_names = []
        
        # 如果证明目的是"待说明"或为空，尝试从presentation中提取
        if not purpose or purpose == "待说明" or purpose.strip() == "":
            import re
            # 尝试从presentation中提取证明目的
            if "证明目的" in presentation:
                purpose_match = re.search(r'证明目的[：:]\s*(.+?)(?:\n|$)', presentation)
                if purpose_match:
                    purpose = purpose_match.group(1).strip()
                    # 如果提取到的还是"待说明"，则生成默认说明
                    if purpose == "待说明" or purpose.strip() == "":
                        if len(evidence_ids) > 1:
                            purpose = f"该组证据用于证明案件相关事实"
                        else:
                            evidence_name = evidence_names[0] if evidence_names else f"证据{evidence_ids[0] if evidence_ids else ''}"
                            purpose = f"该证据用于证明案件相关事实"
                else:
                    # 如果无法提取，生成默认说明
                    if len(evidence_ids) > 1:
                        purpose = f"该组证据用于证明案件相关事实"
                    else:
                        evidence_name = evidence_names[0] if evidence_names else f"证据{evidence_ids[0] if evidence_ids else ''}"
                        purpose = f"该证据用于证明案件相关事实"
            else:
                # 如果presentation中没有证明目的，生成默认说明
                if len(evidence_ids) > 1:
                    purpose = f"该组证据用于证明案件相关事实"
                else:
                    evidence_name = evidence_names[0] if evidence_names else f"证据{evidence_ids[0] if evidence_ids else ''}"
                    purpose = f"该证据用于证明案件相关事实"
        
        # 直接使用格式化后的presentation作为对话历史，确保与完整庭审历史一致
        # presentation已经包含了完整的举证陈述格式（包括证据组、证明目的等）
        # 不再添加额外的格式信息，直接使用presentation内容
        presentation_statement = presentation if presentation else '（无陈述）'
        
        self.add_to_history(self.name, presentation_statement)
        return result
    
    def cross_examine_evidence(
        self,
        evidence_ids: List[int],
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
    ) -> Dict:
        """
        质证
        Args:
            evidence_ids: 被质证的证据ID列表
            evidence_list: 证据列表
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
        Returns:
            质证结果字典
        """
        # 从新的嵌套结构中获取质证提示词
        evidence_stage = self.prompts.get('原告律师', {}).get('证据调查', {})
        cross_examine_config = evidence_stage.get('质证', {})
        system_prompt = self.prompts['原告律师']['角色设定'] + cross_examine_config.get('任务', '')
        output_format = cross_examine_config.get('输出格式要求', '')
        prompt_template = cross_examine_config.get('prompt_template', '')
        
        target_evidence = [e for e in evidence_list if e.get('id') in evidence_ids]
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')}"
            for e in target_evidence
        ])
        
        constraint = (
            "\n\n重要约束：质证阶段仅针对证据本身发表意见，不就案件事实或法条展开独立辩论；"
            "可以引用法条来支撑对证据真实性/合法性/关联性/证明力的观点，但不得另行展开事实认定或法律适用讨论。"
        )
        if prompt_template:
            # 提供证据出示规则
            evidence_presentation_rule = "1. **你可以选择单个证据或多个证据作为一组出示。**\n   - 如果选择单个证据，直接在evidence_ids中返回单个编号，如[14]\n   - 如果选择多个证据作为一组，在evidence_ids中返回所有编号，如[14, 15, 16]"

            evidence_grouping_rule = "1. **出示证据时应该按组进行**：将证明同一事实或同一争议焦点的多个证据作为一组一并出示。\n   - 例如：如果有多个证据证明同一个事实，应该将它们作为一组出示，而不是一个个单独出示。"

            single_evidence_rule = (
                "如果只出示单个证据，按以下简洁格式输出（禁止“内容摘要”）：\n"
                "   - 首行：\"出示证据：\"\n"
                "   - 下一行：\"证据X：证据名称\"\n"
                "   - 再下一行：\"证明目的：XXX\"（说明要证明的事实即可）\n"
                "   - **不写任何\"内容摘要\"或逐条细目。**"
            )

            prompt = prompt_template.format(
                case_facts=case_facts,
                evidence_full=evidence_full,
                dispute_points=dispute_points,
                evidence_text=evidence_text,
                evidence_presentation_rule=evidence_presentation_rule,
                evidence_grouping_rule=evidence_grouping_rule,
                single_evidence_rule=single_evidence_rule
            ) + f"\n{output_format}{constraint}"
        else:
            # 回退到旧的硬编码方式
            prompt = (
                f"案件事实：\n{case_facts}\n\n"
                f"证据材料：\n{evidence_full}\n\n"
                f"争议焦点：\n{dispute_points}\n\n"
                f"被质证证据：\n{evidence_text}\n\n"
                f"请针对上述证据发表质证意见。质证意见必须按照'三性一力'的格式分段输出，针对证据组中的每一份证据分别说明。\n\n"
                f"重要要求：\n"
                f"1. **可以只挑选部分证据进行质证，不需要对所有证据都发表意见**\n"
                f"2. **必须分段对每一份证据的三性一力给予回应，格式如下：**\n"
                f"   - 合法性：认可该证据组的合法性（或分别说明：认可证据1、2的合法性；不认可证据3的合法性，后略具体理由）\n"
                f"   - 真实性：认可该证据组的真实性（或分别说明：认可证据1、2的真实性；不认可证据3的真实性，后略具体理由）\n"
                f"   - 关联性：认可该证据组的关联性（或分别说明：认可证据1、2的关联性；不认可证据3的关联性，后略具体理由）\n"
                f"   - 证明力：认可该证据组的证明力（或分别说明：认可证据1、2的证明力；不认可证据3的证明力，后略具体理由）\n"
                f"3. 当对某个证据的某个方面表示'认可'时，可以只写'认可'，不需要说明理由；如果认可多个证据，可以合并说明（如：认可证据1、2的合法性）\n"
                f"4. 当对某个证据的某个方面表示'不认可'时，必须详细说明不认可的理由，包括事实依据、法律依据等\n\n"
                f"{output_format}"
                f"{constraint}"
            )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages, silent=True)  # 静默模式，避免流式输出导致重复打印
        
        # 从响应中提取质证意见（支持JSON和纯文本格式）
        raw_content = response.content.strip()
        
        # 先尝试JSON解析
        result = self._extract_json_from_response(raw_content)
        
        # 如果JSON解析失败，尝试纯文本解析
        if not result:
            result = self._parse_cross_exam_text(raw_content, evidence_ids)
        
        # 如果仍然没有结果，保存原始文本到cross_examination_opinion字段
        if not result:
            result = {
                "evidence_ids": evidence_ids,
                "cross_examination_opinion": raw_content,
                "legality": "",
                "authenticity": "",
                "relevance": "",
                "probative_value": ""
            }
        
        if result:
            # 检查质证意见是否全部为“认可”
            def is_all_acknowledged(cross_exam_result: dict) -> bool:
                """检查质证结果是否全部为认可
                
                根据提示词要求：合法性总是认可，但如果决定质证，必须至少对
                真实性、关联性、证明力三者之一提出异议。
                """
                # 支持中英文字段名
                authenticity = (cross_exam_result.get('authenticity', '') or cross_exam_result.get('真实性', '') or '').strip()
                relevance = (cross_exam_result.get('relevance', '') or cross_exam_result.get('关联性', '') or '').strip()
                probative_value = (cross_exam_result.get('probative_value', '') or cross_exam_result.get('证明力', '') or '').strip()
                
                # 检查除合法性外的三项是否全部认可
                fields = [authenticity, relevance, probative_value]
                
                def is_field_acknowledged(field: str) -> bool:
                    """检查单个字段是否为认可"""
                    if not field:  # 空字段默认认可
                        return True
                    
                    # 明确检查是否包含不认可/异议的表述
                    objection_keywords = [
                        '不认可', '否认', '不承认', '存疑', '异议', '质疑',
                        '证明力弱', '证明力不足', '证明力有限', '证明力较弱',
                        '不具有', '不能证明', '无法证明', '不足以',
                        '不直接', '缺乏', '不充分', '存在问题', '有疑点'
                    ]
                    for keyword in objection_keywords:
                        if keyword in field:
                            return False
                    
                    # 检查是否是纯粹的认可表述
                    # 去除标点符号后检查
                    clean_field = field.rstrip('。.!').strip()
                    if clean_field == '认可' or clean_field.startswith('认可该') or clean_field.startswith('认可证据'):
                        return True
                    
                    # 如果字段内容超过20个字符，很可能包含具体异议理由
                    if len(clean_field) > 20:
                        return False
                    
                    return True
                
                # 统计认可的字段数
                acknowledged_count = sum(1 for f in fields if is_field_acknowledged(f))
                
                # 如果真实性、关联性、证明力三项全部为认可，则返回True
                return acknowledged_count == 3
            
            # 如果质证意见中真实性、关联性、证明力全部为认可，返回错误信息
            if is_all_acknowledged(result):
                self.add_to_history(self.name, f"质证意见（无效，真实性、关联性、证明力全部认可）：{json.dumps(result, ensure_ascii=False)}")
                return {
                    "evidence_ids": evidence_ids,
                    "legality": "",
                    "authenticity": "",
                    "relevance": "",
                    "probative_value": "",
                    "error": "质证意见中真实性、关联性、证明力全部为认可，不应进行质证（合法性除外）"
                }
            
            self.add_to_history(self.name, f"质证意见：{json.dumps(result, ensure_ascii=False)}")
            return result
    
    def _parse_cross_exam_text(self, content: str, evidence_ids: List[int]) -> Optional[Dict]:
        """从纯文本格式中解析质证意见
        
        支持格式如：
        针对证据[X]的质证意见：
        合法性：认可
        真实性：不认可，理由：...
        关联性：不认可，理由：...
        证明力：证明力弱，理由：...
        """
        import re
        
        if not content:
            return None
        
        result = {
            "evidence_ids": evidence_ids,
            "cross_examination_opinion": content,  # 保存原始文本
            "legality": "",
            "authenticity": "",
            "relevance": "",
            "probative_value": ""
        }
        
        # 解析合法性
        legality_match = re.search(r'合法性[：:](.*?)(?=真实性[：:]|关联性[：:]|证明力[：:]|$)', content, re.DOTALL)
        if legality_match:
            result["legality"] = legality_match.group(1).strip()
        
        # 解析真实性
        authenticity_match = re.search(r'真实性[：:](.*?)(?=关联性[：:]|证明力[：:]|$)', content, re.DOTALL)
        if authenticity_match:
            result["authenticity"] = authenticity_match.group(1).strip()
        
        # 解析关联性
        relevance_match = re.search(r'关联性[：:](.*?)(?=证明力[：:]|$)', content, re.DOTALL)
        if relevance_match:
            result["relevance"] = relevance_match.group(1).strip()
        
        # 解析证明力
        probative_match = re.search(r'证明力[：:](.*?)(?=针对证据|\n\n|$)', content, re.DOTALL)
        if probative_match:
            result["probative_value"] = probative_match.group(1).strip()
        
        # 检查是否成功解析出了任何字段
        if result["legality"] or result["authenticity"] or result["relevance"] or result["probative_value"]:
            return result
        
        # 如果没有解析出字段，但内容包含三性一力关键词，仍返回结果（带原始文本）
        if '合法性' in content or '真实性' in content or '关联性' in content or '证明力' in content:
            return result
        
        return None
    
    def _extract_json_from_response(self, content: str) -> Optional[Dict]:
        """从LLM响应中提取JSON部分，忽略后续的自然语言文本"""
        import json
        import re
        
        if not content:
            return None
        
        content = content.strip()
        
        # 方法1: 尝试直接解析整个内容
        try:
            data = json.loads(content)
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, ValueError):
            pass
        
        # 方法2: 尝试从代码块中提取JSON（使用大括号平衡匹配）
        code_block_match = re.search(r'```(?:json)?\s*\n?([\s\S]*?)\n?```', content)
        if code_block_match:
            block_content = code_block_match.group(1).strip()
            # 从代码块内容中提取完整的JSON对象
            brace_count = 0
            start_idx = -1
            for i, char in enumerate(block_content):
                if char == '{':
                    if brace_count == 0:
                        start_idx = i
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                    if brace_count == 0 and start_idx != -1:
                        json_str = block_content[start_idx:i+1]
                        try:
                            data = json.loads(json_str)
                            if isinstance(data, dict):
                                return data
                        except (json.JSONDecodeError, ValueError):
                            pass
                        break  # 只解析第一个完整JSON对象
        
        # 方法3: 尝试提取第一个完整的JSON对象（从第一个{到匹配的}）
        brace_count = 0
        start_idx = -1
        for i, char in enumerate(content):
            if char == '{':
                if brace_count == 0:
                    start_idx = i
                brace_count += 1
            elif char == '}':
                brace_count -= 1
                if brace_count == 0 and start_idx != -1:
                    json_str = content[start_idx:i+1]
                    try:
                        data = json.loads(json_str)
                        if isinstance(data, dict):
                            return data
                    except (json.JSONDecodeError, ValueError):
                        pass
                    start_idx = -1
        
        return None
    
    def _extract_text_from_json(self, content: str) -> str:
        """从JSON格式中提取文本内容，如果解析失败则直接返回原内容"""
        if not content:
            return content
        
        import json
        import re
        
        content = content.strip()
        
        # 尝试解析JSON格式
        try:
            data = json.loads(content)
            if isinstance(data, dict):
                # 优先提取 cross_examination_opinion 或 overall_opinion
                text = data.get("cross_examination_opinion", "") or data.get("overall_opinion", "")
                if text:
                    return text.strip()
                # 如果没有，尝试组合三性一力
                parts = []
                if data.get("authenticity"):
                    parts.append(f"真实性：{data.get('authenticity')}")
                if data.get("legality"):
                    parts.append(f"合法性：{data.get('legality')}")
                if data.get("relevance"):
                    parts.append(f"关联性：{data.get('relevance')}")
                if data.get("probative_value"):
                    parts.append(f"证明力：{data.get('probative_value')}")
                if data.get("overall_opinion"):
                    parts.append(f"综合意见：{data.get('overall_opinion')}")
                if parts:
                    return "\n".join(parts)
        except (json.JSONDecodeError, ValueError):
            pass
        
        # 尝试从代码块中提取JSON
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', content, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                if isinstance(data, dict):
                    text = data.get("cross_examination_opinion", "") or data.get("overall_opinion", "")
                    if text:
                        return text.strip()
            except (json.JSONDecodeError, ValueError):
                pass
        
        # 如果无法解析JSON，直接返回原内容
        return content
    
    def decide_whether_to_cross_examine(
        self,
        evidence_ids: List[int],
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        presentation_text: str = "",
    ) -> Dict:
        """
        决定是否对证据进行质证
        Args:
            evidence_ids: 被质证的证据ID列表
            evidence_list: 证据列表
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
            presentation_text: 举证方的举证陈述
        Returns:
            决策结果字典，包含是否质证和理由
        """
        # 从 prompts 中获取提示词
        evidence_stage = self.prompts.get('原告律师', {}).get('证据调查', {})
        decide_cross_examine_config = evidence_stage.get('决定是否质证', {})
        system_role = self.prompts['原告律师']['角色设定'] + decide_cross_examine_config.get('任务', "请决定是否对被告出示的证据进行质证。")
        prompt_template = decide_cross_examine_config.get('prompt_template', '')
        
        target_evidence = [e for e in evidence_list if e.get('id') in evidence_ids]
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')}"
            for e in target_evidence
        ])
        
        if prompt_template:
            prompt = prompt_template.format(
                case_facts=case_facts,
                evidence_full=evidence_full,
                dispute_points=dispute_points,
                evidence_text=evidence_text,
                presentation_text=presentation_text,
                evidence_ids=evidence_ids
            )
        else:
            # 回退到旧的硬编码方式
            prompt = (
                f"案件事实：\n{case_facts}\n\n"
                f"证据材料：\n{evidence_full}\n\n"
                f"争议焦点：\n{dispute_points}\n\n"
                f"对方出示的证据：\n{evidence_text}\n\n"
                f"对方举证陈述：\n{presentation_text}\n\n"
                f"请仔细分析上述证据，决定是否进行质证，并详细说明理由。\n\n"
                f"质证判断标准：\n"
                f"1. 真实性：证据是否为原件、复印件是否清晰、签名是否真实等\n"
                f"2. 合法性：证据取得方式是否合法、是否违反法定程序等\n"
                f"3. 关联性：证据与待证事实的关联程度、是否对案件关键事实有影响\n"
                f"4. 证明力：证据的证明价值、是否足以证明对方主张的事实\n\n"
                f"如果决定进行质证，必须详细说明：\n"
                f"- 具体对证据的哪个方面（真实性/合法性/关联性/证明力）有异议\n"
                f"- 为什么认为该证据存在问题（具体原因，如：证据来源不明、与已知事实矛盾、存在伪造可能等）\n"
                f"- 该证据的问题对案件认定的影响程度\n\n"
                f"如果决定不进行质证，必须详细说明：\n"
                f"- 为什么认可该证据的真实性、合法性、关联性和证明力\n"
                f"- 该证据对我方立场的影响（是否不利，以及如何应对）\n\n"
                f"**重要：如果对方出示的是证据组（包含多个证据），你可以选择只针对证据组中的部分证据进行质证，不需要对所有证据都进行质证。**\n\n"
                f"请以JSON格式输出：\n"
                f"{{\n"
                f"  \"evidence_ids\": {evidence_ids},\n"
                f"  \"will_cross_examine\": true 或 false（是否进行质证）\n"
                f"  \"cross_examine_evidence_ids\": [证据ID列表]（如果will_cross_examine为true，必须指定要质证的证据ID列表，可以是全部证据，也可以是部分证据。例如：如果对方出示了证据组[1, 2, 3]，你可以选择只质证证据1，则cross_examine_evidence_ids为[1]）\n"
                f"  \"reason\": \"质证理由\"（详细说明为什么选择质证这些证据）\n"
                f"}}"
            )
        
        messages = [SystemMessage(content=system_role), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages)
        
        try:
            result = json.loads(response.content)
            # 如果will_cross_examine为true但没有指定cross_examine_evidence_ids，默认质证所有证据
            if result.get('will_cross_examine', False) and 'cross_examine_evidence_ids' not in result:
                result['cross_examine_evidence_ids'] = evidence_ids
            # 如果will_cross_examine为false，cross_examine_evidence_ids应该为空列表
            if not result.get('will_cross_examine', False):
                result['cross_examine_evidence_ids'] = []
        except json.JSONDecodeError:
            # 如果解析失败，默认进行质证所有证据
            result = {
                "evidence_ids": evidence_ids,
                "will_cross_examine": True,
                "cross_examine_evidence_ids": evidence_ids
            }
        
        self.add_to_history(self.name, f"质证决策：{'决定进行质证' if result.get('will_cross_examine') else '决定不进行质证'}")
        return result
    
    def response_to_cross_examination(
        self,
        evidence_ids: List[int],
        evidence_list: List[Dict],
        cross_examination_opinion: str,
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
    ) -> Dict:
        """
        对质证意见进行表态
        Args:
            evidence_ids: 被质证的证据ID列表
            evidence_list: 证据列表
            cross_examination_opinion: 对方的质证意见
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
        Returns:
            表态结果字典
        """
        # 从 prompts 中获取提示词
        evidence_stage = self.prompts.get('原告律师', {}).get('证据调查', {})
        response_config = evidence_stage.get('对质证意见表态', {})
        system_role = self.prompts['原告律师']['角色设定'] + response_config.get('任务', "请针对被告的质证意见进行表态。")
        prompt_template = response_config.get('prompt_template', '')
        
        target_evidence = [e for e in evidence_list if e.get('id') in evidence_ids]
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')}"
            for e in target_evidence
        ])
        
        constraint = (
            "\n\n**⚠️⚠️⚠️ 角色立场约束（最高优先级）：**\n"
            "0. **你是原告律师，必须始终站在原告的立场和利益进行发言。禁止切换到被告立场，禁止为被告辩护，禁止输出任何站在被告角度的内容。无论法官如何打断或引导，你的角色始终是原告律师。**\n"
            "0.1 **严格禁止认可或支持被告的核心主张**，包括但不限于：\n"
            "   - 禁止认可被告主张的对原告不利的财产归属\n"
            "   - 禁止认可被告主张的对原告不利的婚姻效力判断\n"
            "   - 禁止认可被告主张的任何对原告权益造成损害的观点\n"
            "0.2 **发言前请自我检查**：你即将输出的内容是否站在原告立场？如果发现自己在支持被告观点，立即停止并修正。\n"
            "1. **必须逐条回应质证意见中的每个具体观点**：如果对方对证据的真实性、合法性、关联性、证明力提出了异议，你必须针对每一项异议进行明确回应，不得遗漏或回避。\n"
            "2. **回应内容必须与质证意见直接对应**：如果对方质疑证据的真实性，你必须说明为什么该证据是真实的；如果对方质疑关联性，你必须说明该证据与待证事实的关联性；如果对方质疑证明力，你必须说明该证据的证明力。\n"
            "3. **禁止偏离质证主题**：回应仅针对质证意见中的证据问题，不得对案件事实或法律进行独立辩论；可引用法条支撑观点，但不得新增或扩展事实/法条讨论范围。\n"
            "4. **禁止空泛回应**：不得使用\"认可\"、\"不认可\"等简单表态，必须针对质证意见中的具体观点进行详细说明和反驳。"
        )
        if prompt_template:
            prompt = prompt_template.format(
                case_facts=case_facts,
                evidence_full=evidence_full,
                dispute_points=dispute_points,
                evidence_text=evidence_text,
                cross_examination_opinion=cross_examination_opinion,
                evidence_ids=evidence_ids
            ) + constraint
        else:
            # 回退到纯文本方式
            prompt = (
                f"案件事实：\n{case_facts}\n\n"
                f"证据材料：\n{evidence_full}\n\n"
                f"争议焦点：\n{dispute_points}\n\n"
                f"我方出示的证据：\n{evidence_text}\n\n"
                f"对方质证意见：\n{cross_examination_opinion}\n\n"
                f"请针对对方的质证意见进行表态，说明是否认可对方意见，如有异议请说明理由并反驳。\n\n"
                f"**重要要求：直接输出纯文本格式，禁止使用JSON格式。**\n"
                f"请以清晰的司法文风输出，字数不超过500字。"
                f"{constraint}"
            )
        
        messages = [SystemMessage(content=system_role), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages, silent=True)  # 静默模式，避免流式输出导致重复打印
        
        # 直接使用纯文本响应，不再解析JSON
        response_content = response.content.strip()
        
        # 记录回应内容
        self.add_to_history(self.name, f"对质证意见的表态：{response_content}")
        
        return {
            "证据编号": evidence_ids,
            "回应内容": response_content
        }
    
    def decide_whether_to_respond(
        self,
        evidence_ids: List[int],
        evidence_list: List[Dict],
        cross_examination_opinion: str,
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
    ) -> Dict:
        """
        决定是否对质证意见进行回应
        Args:
            evidence_ids: 被质证的证据ID列表
            evidence_list: 证据列表
            cross_examination_opinion: 对方的质证意见
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
        Returns:
            决策结果字典，包含是否回应和理由
        """
        # 从 prompts 中获取提示词
        evidence_stage = self.prompts.get('原告律师', {}).get('证据调查', {})
        decide_respond_prompt_config = evidence_stage.get('决定是否回应', {})
        system_role = self.prompts['原告律师']['角色设定'] + decide_respond_prompt_config.get('任务', "请决定是否对被告的质证意见进行回应。")
        prompt_template = decide_respond_prompt_config.get('prompt_template', '')
        
        target_evidence = [e for e in evidence_list if e.get('id') in evidence_ids]
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')}"
            for e in target_evidence
        ])
        
        if prompt_template:
            prompt = prompt_template.format(
                case_facts=case_facts,
                evidence_full=evidence_full,
                dispute_points=dispute_points,
                evidence_text=evidence_text,
                cross_examination_opinion=cross_examination_opinion,
                evidence_ids=evidence_ids
            )
        else:
            # 回退到纯文本方式
            prompt = (
                f"案件事实：\n{case_facts}\n\n"
                f"证据材料：\n{evidence_full}\n\n"
                f"争议焦点：\n{dispute_points}\n\n"
                f"我方出示的证据：\n{evidence_text}\n\n"
                f"对方质证意见：\n{cross_examination_opinion}\n\n"
                f"请决定是否对对方的质证意见进行回应。\n\n"
                f"**重要要求：直接输出纯文本格式，禁止使用JSON格式。**\n\n"
                f"请直接回答：\n"
                f"- 第一行：是否回应：是/否\n"
                f"- 第二行起：理由（详细说明决定是否回应的理由）"
            )
        
        messages = [SystemMessage(content=system_role), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages, silent=True)  # 静默模式，避免流式输出导致重复打印
        
        # 解析纯文本响应
        response_content = response.content.strip()
        
        # 判断是否回应
        will_respond = True  # 默认回应
        if '是否回应：否' in response_content or '是否回应: 否' in response_content or '不回应' in response_content[:50]:
            will_respond = False
        elif '是否回应：是' in response_content or '是否回应: 是' in response_content or '决定回应' in response_content[:50]:
            will_respond = True
        
        result = {
            "evidence_ids": evidence_ids,
            "will_respond": will_respond,
            "reason": response_content
        }
        
        self.add_to_history(self.name, f"回应决策：{'决定进行回应' if result.get('will_respond') else '决定不进行回应'}，理由：{result.get('reason', '')}")
        return result
    
    def request_judge_permission_to_respond(
        self,
        evidence_ids: List[int],
        evidence_list: List[Dict],
        cross_examination_opinion: str,
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
    ) -> Dict:
        """
        请求法官同意进行回应
        Args:
            evidence_ids: 被质证的证据ID列表
            evidence_list: 证据列表
            cross_examination_opinion: 对方的质证意见
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
        Returns:
            请求结果字典，包含请求内容和理由
        """
        # 从 prompts 中获取提示词
        evidence_stage = self.prompts.get('原告律师', {}).get('证据调查', {})
        request_config = evidence_stage.get('请求法官同意回应', {})
        system_role = self.prompts['原告律师']['角色设定'] + request_config.get('任务', "请准备向法官请求同意进行回应。")
        prompt_template = request_config.get('prompt_template', '')
        
        target_evidence = [e for e in evidence_list if e.get('id') in evidence_ids]
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')}"
            for e in target_evidence
        ])
        
        if prompt_template:
            prompt = prompt_template.format(
                case_facts=case_facts,
                evidence_full=evidence_full,
                dispute_points=dispute_points,
                evidence_text=evidence_text,
                cross_examination_opinion=cross_examination_opinion,
                evidence_ids=evidence_ids
            )
        else:
            # 回退到旧的硬编码方式
            prompt = (
                f"案件事实：\n{case_facts}\n\n"
                f"证据材料：\n{evidence_full}\n\n"
                f"争议焦点：\n{dispute_points}\n\n"
                f"我方出示的证据：\n{evidence_text}\n\n"
                f"对方质证意见：\n{cross_examination_opinion}\n\n"
                f"请准备向法官请求同意进行回应。你需要说明：\n"
                f"1. 为什么要进行回应（针对质证意见中的哪些观点需要回应）\n"
                f"2. 回应的主要内容是什么\n"
                f"3. 为什么需要法官的同意\n\n"
                f"请以JSON格式输出请求内容：\n"
                f"{{\n"
                f"  \"evidence_ids\": {evidence_ids},\n"
                f"  \"request_content\": \"向法官请求同意进行回应的具体内容（如：尊敬的法官，我方请求对被告的质证意见进行回应，主要针对...）\",\n"
                f"  \"response_reason\": \"说明为什么要进行回应，针对质证意见中的哪些观点\",\n"
                f"  \"response_summary\": \"简要说明准备回应的主要内容\"\n"
                f"}}"
            )
        
        messages = [SystemMessage(content=system_role), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages)
        
        try:
            result = json.loads(response.content)
        except json.JSONDecodeError:
            result = {
                "evidence_ids": evidence_ids,
                "request_content": "尊敬的法官，我方请求对质证意见进行回应。",
                "response_reason": "需要回应对方案证意见",
                "response_summary": "待补充"
            }
        
        self.add_to_history(self.name, f"请求法官同意回应：{result.get('request_content', '')}")
        return result
    
    def debate_evidence_overall(
        self,
        all_evidence_ids: List[int],
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        investigation_history: List[Dict] = None,
    ) -> Dict:
        """
        证据整体辩论
        注意：此方法已废弃。根据新的设计，质证环节就是证据整体辩论，不需要单独的证据整体辩论环节。
        此方法保留仅为兼容性，返回空结果。
        """
        # 已废弃：质证环节就是证据整体辩论，不需要单独的证据整体辩论环节
        result = {
            "argument": "质证环节已包含证据整体辩论，无需单独进行",
            "key_points": [],
            "evidence_chain_analysis": ""
        }
        
        self.add_to_history(self.name, "证据整体辩论：已废弃，质证环节已包含证据整体辩论")
        return result
    
    def closing_statement(self, case_background: str, dispute_points: str, case_facts: str, evidence: str, history: list) -> str:
        """
        总结陈词
        Args:
            case_background: 案件背景
            dispute_points: 争议焦点
        Returns:
            总结陈词
        """
        stage_prompt = self.prompts['原告律师']['总结陈词']
        system_prompt = self.prompts['原告律师']['角色设定'] + stage_prompt['任务']
        output_format = stage_prompt['输出格式要求']
        
        history_text = self.get_history_text(history)
        laws = self.retrieve_laws(dispute_points)
        
        prompt = f"""案件背景：{case_background}\n争议焦点：{dispute_points}\n案情：{case_facts}\n证据：{evidence}\n{history_text}\n{output_format}"""
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        
        response = self._invoke_llm(messages)
        closing = response.content.strip()
        
        # 如果返回的是JSON格式，提取内容并转换为纯文本
        import json
        import re
        
        # 尝试解析JSON格式
        try:
            # 尝试从代码块中提取JSON
            json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', closing, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group(1))
            else:
                # 尝试直接解析整个内容
                data = json.loads(closing)
            
            if isinstance(data, dict):
                # 提取point和unresonable字段
                point = data.get("point", "").strip()
                unresonable = data.get("unresonable", "").strip()
                
                # 组合成纯文本
                parts = []
                if point:
                    parts.append(point)
                if unresonable:
                    parts.append(unresonable)
                
                if parts:
                    closing = "\n\n".join(parts)
        except (json.JSONDecodeError, ValueError, AttributeError):
            # 如果不是JSON格式，直接使用原内容
            pass
        
        self.add_to_history(self.name, f"总结陈词：{closing}")
        
        return closing
    
    def process(self, input_data: Dict) -> str:
        """处理输入"""
        action = input_data.get("action")
        
        if action == "form_claim":
            return self.form_claim(
                input_data.get("case_facts", ""),
                input_data.get("evidence", ""),
            )
        elif action == "debate":
            return self.debate(
                input_data.get("dispute_points", ""),
                input_data.get("current_focus", ""),
                input_data.get("opponent_argument", ""),
                input_data.get("round_num", 1),
                input_data.get("case_facts", ""),
                input_data.get("evidence", ""),
                input_data.get("history", []),
                input_data.get("judge_instruction", ""),
                input_data.get("self_history"),
                input_data.get("opponent_history"),
                input_data.get("focus_history"),
                input_data.get("completed_focuses"),
                input_data.get("total_focuses"),
                input_data.get("evidence_catalog", ""),
                input_data.get("regenerate_notice", "")
            )
        elif action == "closing_statement":
            return self.closing_statement(
                input_data.get("case_background", ""),
                input_data.get("dispute_points", ""),
                input_data.get("case_facts", ""),
                input_data.get("evidence", ""),
                input_data.get("history", [])
            )
        else:
            return "未知操作"

