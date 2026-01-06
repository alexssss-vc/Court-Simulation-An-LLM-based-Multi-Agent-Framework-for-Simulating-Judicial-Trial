"""法官智能体"""
import json
import os
from typing import Dict, List, Tuple, Optional
from agents.base_agent import BaseAgent
try:
    from langchain_core.messages import SystemMessage, HumanMessage
except ImportError:
    # 兼容旧版本
    from langchain.schema import SystemMessage, HumanMessage



class Judge(BaseAgent):
    """法官"""
    
    def __init__(self, law_retriever=None, prompts: dict = {}, model: Optional[str] = None, api_key: Optional[str] = None, base_url: Optional[str] = None):
        super().__init__(
            name="法官",
            role="法官角色",
            law_retriever=law_retriever,
            prompts=prompts,
            model=model,
            api_key=api_key,
            base_url=base_url
        )
        self.dispute_points = None  # 争议焦点
    
    def _process_html_formatting(self, text: str) -> str:
        """
        处理HTML格式标签，将<center>等转换为标准格式，并移除残留的说明性文字
        
        注意：根据新的 prompt 设计，模型应该已经在生成时理解了模板中的说明并自行处理。
        此方法仅作为兜底清理，用于移除可能残留的说明性文字（如"（以上写明..."等）。
        """
        import re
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
    
    def form_dispute_points(
        self, 
        case_facts: str, 
        evidence: str, 
        plaintiff_claim: str, 
        defendant_response: str,
        evidence_investigation_summary: str = ""
    ) -> str:
        """
        形成争议焦点（在证据调查之后）
        Args:
            case_facts: 案件事实
            evidence: 证据
            plaintiff_claim: 原告诉求/起诉状
            defendant_response: 被告答辩
            evidence_investigation_summary: 证据调查历史摘要
        Returns:
            争议焦点文本
        """
        stage_prompt = self.prompts['法官']['观点形成']
        system_prompt = self.prompts['法官']['角色设定'] + stage_prompt['任务']
        
        evidence_investigation_text = ""
        if evidence_investigation_summary:
            evidence_investigation_text = f"""
## 证据调查情况摘要
（以下为已完成的证据调查过程，包括举证、质证、法官询问等）
{evidence_investigation_summary}
"""
        
        # 从 JSON 中读取 prompt 模板
        prompt_template = stage_prompt.get('prompt_template', '')
        if not prompt_template:
            raise ValueError("未找到 '观点形成' 的 prompt_template，请检查 prompt1107.json 文件")
        
        prompt = prompt_template.format(
            case_facts=case_facts,
            evidence=evidence,
            plaintiff_claim=plaintiff_claim,
            defendant_response=defendant_response,
            evidence_investigation_text=evidence_investigation_text
        )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        
        response = self._invoke_llm(messages)
        
        # 尝试解析JSON格式的响应
        try:
            result = json.loads(response.content)
            if isinstance(result, dict) and "dispute_points" in result:
                # 构建包含理由的完整版本（用于保存）
                dispute_points_with_reasons = "# 争议焦点\n\n"
                dispute_points_only = []  # 仅焦点列表（用于辩论）
                
                for idx, item in enumerate(result["dispute_points"], 1):
                    point = item.get("point", "")
                    reason = item.get("reason", "")
                    dispute_points_with_reasons += f"## {idx}. {point}\n\n"
                    dispute_points_with_reasons += f"**生成理由：** {reason}\n\n"
                    dispute_points_only.append(point)
                
                # 保存包含理由的完整版本到历史
                self.add_to_history(self.name, f"争议焦点（含理由）：\n{dispute_points_with_reasons}")
                
                # 返回仅包含焦点的Markdown格式（用于后续解析和使用）
                dispute_points_markdown = "# 争议焦点\n\n" + "\n".join([
                    f"{idx}. {point}" for idx, point in enumerate(dispute_points_only, 1)
                ])
                
                return dispute_points_markdown
        except json.JSONDecodeError:
            # 如果解析失败，回退到原来的文本格式
            dispute_points = response.content
            self.add_to_history(self.name, f"争议焦点：{dispute_points}")
            return dispute_points
    
    def check_and_intervene(
        self,
        plaintiff_argument: str,
        defendant_argument: str,
        dispute_point: str,
        case_facts: str,
        evidence: str,
        history: List[Dict],
        completed_focuses: List[str],
        all_focuses: List[str],
        focus_history_snippets: List[str],
        repetition_alert: bool = False,
    ) -> Dict[str, str]:
        """
        检查并决定是否介入
        Args:
            plaintiff_argument: 原告论点
            defendant_argument: 被告论点
            dispute_point: 当前争议焦点
            case_facts: 案件事实
            evidence: 证据
            history: 庭审历史
            completed_focuses: 已完成争议焦点列表
            all_focuses: 全部争议焦点列表
            focus_history_snippets: 当前焦点轮次摘要
        Returns:
            包含介入决策与指令的字典
        """
        stage_prompt = self.prompts['法官']['辩论阶段']
        system_prompt = self.prompts['法官']['角色设定'] + stage_prompt['任务']
        output_format = (
            "请严格以JSON格式回复：\n"
            "{\n"
            "  \"action\": \"intervene\" 或 \"no_action\",\n"
            "  \"reason\": \"说明是否介入的理由\",\n"
            "  \"broadcast_instruction\": \"给双方的共同指令，如无则留空\",\n"
            "  \"plaintiff_instruction\": \"给原告的指令，如无则留空\",\n"
            "  \"defendant_instruction\": \"给被告的指令，如无则留空\",\n"
            "  \"next_speaker\": \"下轮先发言方，plaintiff 或 defendant，如维持默认请填空字符串\",\n"
            "  \"continue_focus\": true 或 false，false 表示本争议焦点可结束,\n"
            "  \"next_focus_index\": 若需切换焦点，则填写目标焦点编号（从1开始），否则填0,\n"
            "  \"end_stage\": true 或 false，true 表示结束辩论阶段进入总结陈词\n"
            "}\n"
            "必须只返回合法 JSON。"
        )

        reminders: List[str] = []

        def _format_list(items: List[str], empty_hint: str) -> str:
            if not items:
                return f"- {empty_hint}"
            return "\n".join(f"- {item}" for item in items)

        completed_text = "、".join(completed_focuses) if completed_focuses else "无"
        remaining_focuses = [
            focus for focus in all_focuses
            if focus not in completed_focuses and focus != dispute_point
        ]
        remaining_text = "、".join(remaining_focuses) if remaining_focuses else "无"
        focus_history_text = _format_list(
            focus_history_snippets,
            "当前焦点尚无完整历史，请重点评估本轮发言质量。"
        )
        history_text = self.get_history_text(history)
        reminders_text = "\n".join(f"- {item}" for item in reminders) if reminders else ""

        repetition_summary = (
            "当前轮次检测到原被告双方输出与既往语义高度重复，请优先考虑发出终止或切换指令，或要求双方提供全新依据。"
            if repetition_alert else
            "未检测到严重重复，可正常结合其他因素判断是否介入。"
        )
        repetition_alert_text = '是，双方仍重复' if repetition_alert else '否'

        # 从 JSON 中读取 prompt 模板
        prompt_template = stage_prompt.get('prompt_template', '')
        if not prompt_template:
            raise ValueError("未找到 '辩论阶段' 的 prompt_template，请检查 prompt1107.json 文件")
        
        prompt = prompt_template.format(
            dispute_point=dispute_point,
            completed_text=completed_text,
            remaining_text=remaining_text,
            plaintiff_argument=plaintiff_argument,
            defendant_argument=defendant_argument,
            repetition_alert_text=repetition_alert_text,
            focus_history_text=focus_history_text,
            history_text=history_text,
            repetition_summary=repetition_summary,
            reminders_text=reminders_text,
            output_format=output_format
        )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        
        response = self._invoke_llm(messages)
        raw_text = response.content.strip()

        try:
            decision_payload = json.loads(raw_text)
        except json.JSONDecodeError:
            decision_payload = {
                "action": "intervene",
                "reason": "未能解析法官回复，默认提示人工关注。",
                "broadcast_instruction": raw_text,
                "plaintiff_instruction": "",
                "defendant_instruction": "",
                "next_speaker": "",
                "continue_focus": True
            }
        action = str(decision_payload.get("action", "")).lower()
        needs_intervention = action == "intervene"

        reason = decision_payload.get("reason", "").strip()
        if not reason:
            reason = "法官认为本轮辩论无需额外说明。" if not needs_intervention else "请严格遵循上述指令。"

        broadcast_instruction = decision_payload.get("broadcast_instruction", "").strip()
        plaintiff_instruction = decision_payload.get("plaintiff_instruction", "").strip()
        defendant_instruction = decision_payload.get("defendant_instruction", "").strip()
        next_speaker = decision_payload.get("next_speaker", "").strip().lower()
        if next_speaker not in {"plaintiff", "defendant"}:
            next_speaker = ""

        decision = {
            "needs_intervention": needs_intervention,
            "reason": reason,
            "broadcast_instruction": broadcast_instruction,
            "plaintiff_instruction": plaintiff_instruction,
            "defendant_instruction": defendant_instruction,
            "next_speaker": next_speaker,
            "continue_focus": bool(decision_payload.get("continue_focus", True)),
            "next_focus_index": int(decision_payload.get("next_focus_index", 0) or 0),
            "end_stage": bool(decision_payload.get("end_stage", False)),
            "raw": raw_text
        }

        self.add_to_history(self.name, f"辩论环节判定：{raw_text}")

        return decision
    
    def inquire_evidence(
        self,
        evidence_ids: List[int],
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        presentation_history: List[Dict] = None,
    ) -> Dict:
        """
        就证据问题进行询问
        Args:
            evidence_ids: 相关证据ID列表
            evidence_list: 证据列表
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
            presentation_history: 举证质证历史
        Returns:
            询问结果字典
        """
        stage_prompt = self.prompts['法官']['证据调查']
        system_prompt = self.prompts['法官']['角色设定'] + stage_prompt['任务']
        output_format = stage_prompt['输出格式要求']
        
        target_evidence = [e for e in evidence_list if e.get('id') in evidence_ids]
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')}"
            for e in target_evidence
        ])
        
        history_text = ""
        if presentation_history:
            history_text = "\n".join([
                f"- {entry.get('role', '')}: {entry.get('content', '')}"
                for entry in presentation_history[-5:]
            ])
        
        # 从 JSON 中读取 prompt 模板
        prompt_template = stage_prompt.get('inquire_evidence_prompt', '')
        if not prompt_template:
            raise ValueError("未找到 'inquire_evidence_prompt'，请检查 prompt1107.json 文件")
        
        prompt = prompt_template.format(
            case_facts=case_facts,
            evidence_full=evidence_full,
            dispute_points=dispute_points,
            evidence_text=evidence_text,
            history_text=history_text,
            output_format=output_format
        )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages)
        
        try:
            result = json.loads(response.content)
        except json.JSONDecodeError:
            result = {
                "action": "no_action",
                "inquiry": "",
                "target": "",
                "organize_discussion": False,
                "discussion_topic": ""
            }
        
        self.add_to_history(self.name, f"证据调查询问：{result.get('inquiry', '无需询问')}")
        return result
    
    def decide_whether_to_inquire(
        self,
        evidence_ids: List[int],
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        presentation_history: List[Dict] = None,
    ) -> Dict:
        """
        判断是否需要就证据问题进行询问（可选，只在必要时）
        Args:
            evidence_ids: 相关证据ID列表
            evidence_list: 证据列表
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
            presentation_history: 举证质证历史
        Returns:
            判断结果字典，包含是否需要询问和询问内容
        """
        target_evidence = [e for e in evidence_list if e.get('id') in evidence_ids]
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')}"
            for e in target_evidence
        ])
        
        history_text = ""
        if presentation_history:
            history_text = "\n".join([
                f"- {entry.get('role', '')}: {entry.get('content', '')[:200]}..."
                for entry in presentation_history[-5:]
            ])
        
        # 从 JSON 中读取 prompt 模板
        stage_prompt = self.prompts['法官']['证据调查'].get('决定是否询问', {})
        system_prompt = self.prompts['法官']['角色设定'] + stage_prompt.get('任务', '请判断是否需要就证据问题进行询问（只在必要时）。')
        prompt_template = stage_prompt.get('prompt_template', '')
        
        if not prompt_template:
            raise ValueError("未找到 '决定是否询问' 的 prompt_template，请检查 prompt1107.json 文件")
        
        prompt = prompt_template.format(
            case_facts=case_facts,
            evidence_full=evidence_full,
            dispute_points=dispute_points,
            evidence_text=evidence_text,
            history_text=history_text,
            evidence_ids=evidence_ids
        )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages, silent=True)  # 静默模式，避免流式输出JSON
        
        try:
            result = json.loads(response.content)
        except json.JSONDecodeError:
            result = {
                "evidence_ids": evidence_ids,
                "should_inquire": False,
                "reason": "无法解析判断结果",
                "inquiry": "",
                "target": ""
            }
        
        return result
    
    def decide_whether_to_grant_permission(
        self,
        evidence_ids: List[int],
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        request_content: str = "",
        request_reason: str = "",
        presentation_history: List[Dict] = None,
    ) -> Dict:
        """
        判断是否同意举证方的回应请求
        Args:
            evidence_ids: 证据ID列表
            evidence_list: 证据列表
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
            request_content: 请求内容
            request_reason: 请求理由
            presentation_history: 举证质证历史
        Returns:
            判断结果字典
        """
        target_evidence = [e for e in evidence_list if e.get('id') in evidence_ids]
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')}"
            for e in target_evidence
        ])
        
        history_text = ""
        if presentation_history:
            history_text = "\n".join([
                f"- {entry.get('role', '')}: {entry.get('content', '')[:200]}..."
                for entry in presentation_history[-5:]
            ])
        
        # 从 JSON 中读取 prompt 模板
        stage_prompt = self.prompts['法官']['证据调查'].get('决定是否同意回应', {})
        system_prompt = self.prompts['法官']['角色设定'] + stage_prompt.get('任务', '请判断是否同意举证方的回应请求。')
        prompt_template = stage_prompt.get('prompt_template', '')
        
        if not prompt_template:
            raise ValueError("未找到 '决定是否同意回应' 的 prompt_template，请检查 prompt1107.json 文件")
        
        prompt = prompt_template.format(
            case_facts=case_facts,
            evidence_full=evidence_full,
            dispute_points=dispute_points,
            evidence_text=evidence_text,
            history_text=history_text,
            request_content=request_content,
            request_reason=request_reason,
            evidence_ids=evidence_ids
        )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages)
        
        try:
            result = json.loads(response.content)
        except json.JSONDecodeError:
            result = {
                "evidence_ids": evidence_ids,
                "grant_permission": True,
                "reason": "无法解析判断结果，默认同意",
                "instruction": ""
            }
        
        return result
    
    def monitor_speech_quality(
        self,
        speaker_role: str,
        speech_content: str,
        evidence_ids: List[int],
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        presentation_history: List[Dict] = None,
    ) -> Dict:
        """
        监控发言质量，判断是否存在偏离、重复等问题，必要时制止
        Args:
            speaker_role: 发言者角色（原告律师、被告律师）
            speech_content: 发言内容
            evidence_ids: 证据ID列表
            evidence_list: 证据列表
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
            presentation_history: 举证质证历史
        Returns:
            监控结果字典，包含是否需要制止和制止内容
        """
        import re

        # 先行校验：是否质证未出示或不在证据清单中的证据
        # 注意：引用其他证据来支持论证（如"结合证据6、根据证据7"等）是正常的诉讼策略，不应被打断
        current_ids = {str(eid) for eid in evidence_ids}
        
        # 查找所有提到的证据ID
        all_mentioned_ids = set(re.findall(r"证据\s*([0-9]+)", speech_content or ""))
        
        # 定义引用词和质证词
        reference_patterns = [
            r'结合.*?证据\s*[0-9]+',
            r'参见.*?证据\s*[0-9]+',
            r'根据.*?证据\s*[0-9]+',
            r'依据.*?证据\s*[0-9]+',
            r'参考.*?证据\s*[0-9]+',
            r'配合.*?证据\s*[0-9]+',
            r'证据\s*[0-9]+[\s、,]*[和与]?[\s、,]*证据\s*[0-9]+.*?可知',  # "证据6、7可知"
            r'证据\s*[0-9]+[\s、,]*[和与]?[\s、,]*证据\s*[0-9]+.*?证明',  # "证据6、7证明"
            r'证据\s*[0-9]+[\s、,]*[和与]?[\s、,]*证据\s*[0-9]+.*?表明',  # "证据6、7表明"
            r'以及证据\s*[0-9]+',
            r'联系证据\s*[0-9]+',
            r'对照证据\s*[0-9]+',
            r'在证据\s*[0-9]+.*?中',  # "在证据6中"
            # 新增：更多引用模式
            r'与证据\s*[0-9]+.*?相互印证',  # "与证据4相互印证"
            r'与证据\s*[0-9]+.*?共同证明',  # "与证据6共同证明"
            r'本证据与.*?证据\s*[0-9]+',  # "本证据与证据5"
            r'证据\s*[0-9]+.*?等证据',  # "证据4、证据6等证据"
            r'形成.*?证据链',  # "形成证据链"
            r'证据\s*[0-9]+.*?印证',  # "证据4印证"
            r'证据\s*[0-9]+.*?佐证',  # "证据6佐证"
            r'证据\s*[0-9]+[\s（\(]',  # "证据4（户口本）" - 标注证据名称的引用
            r'证据\s*[0-9]+.*?一致',  # "证据4一致"
            r'证据\s*[0-9]+.*?统一',  # "证据4统一"
            r'证据\s*[0-9]+.*?显示',  # "证据4显示"
            r'证据\s*[0-9]+.*?反映',  # "证据6反映"
            r'证据\s*[0-9]+.*?记载',  # "证据4记载"
            r'证据\s*[0-9]+.*?证实',  # "证据6证实"
        ]
        
        # 提取被引用（而非质证）的证据ID
        referenced_ids = set()
        for pattern in reference_patterns:
            matches = re.findall(pattern, speech_content or "", re.IGNORECASE)
            for match in matches:
                ids_in_match = re.findall(r"证据\s*([0-9]+)", match)
                referenced_ids.update(ids_in_match)
        
        # 从所有提到的ID中排除被引用的ID，剩余的才是"直接质证"的ID
        # 同时排除当前出示的证据ID
        directly_challenged_ids = all_mentioned_ids - referenced_ids - current_ids
        
        # 只有"直接质证"未出示证据才需要打断
        # 不再检查 valid_ids（证据清单），因为引用在案证据是允许的
        if directly_challenged_ids:
            return {
                "evidence_ids": evidence_ids,
                "should_interrupt": True,
                "reason": (
                    f"{speaker_role} 针对未出示的证据进行直接质证：证据{', '.join(sorted(directly_challenged_ids))}。"
                    "质证阶段只能围绕当前出示的证据进行。"
                ),
                "interruption_content": (
                    f"请围绕当前出示的证据{', '.join(sorted(current_ids)) or '（无）'}进行质证。"
                    f"引用其他证据来支持论证是允许的，但不应直接质证未出示的证据。"
                )
            }

        target_evidence = [e for e in evidence_list if e.get('id') in evidence_ids]
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')}"
            for e in target_evidence
        ])
        
        history_text = ""
        if presentation_history:
            history_text = "\n".join([
                f"- {entry.get('role', '')}: {entry.get('content', '')[:200]}..."
                for entry in presentation_history[-10:]
            ])
        
        # 从 JSON 中读取 prompt 模板
        stage_prompt = self.prompts['法官']['证据调查'].get('监控发言质量', {})
        system_prompt = self.prompts['法官']['角色设定'] + stage_prompt.get('任务', '请监控发言质量，在必要时及时制止偏离或重复的发言。')
        prompt_template = stage_prompt.get('prompt_template', '')
        
        if not prompt_template:
            raise ValueError("未找到 '监控发言质量' 的 prompt_template，请检查 prompt1107.json 文件")
        
        prompt = prompt_template.format(
            case_facts=case_facts,
            evidence_full=evidence_full,
            dispute_points=dispute_points,
            evidence_text=evidence_text,
            history_text=history_text,
            speaker_role=speaker_role,
            speech_content=speech_content,
            evidence_ids=evidence_ids
        )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages, silent=True)  # 静默模式，避免输出"发言正常，无需制止"等内容
        
        # 直接使用纯文本响应，不再解析JSON
        response_content = response.content.strip()
        
        # 检查是否需要制止（基于关键词判断）
        should_interrupt = False
        
        # 检查严重问题关键词
        critical_keywords = [
            '需要制止', '应当制止', '必须制止', '立即制止',
            '捆造', '伪造', '人身攻击', '新增事实',
            '完全不涉及', '严重偏离', '完全相同',
            '无理取闹', '程序违规', '请围绕', '请停止',
            '不得继续', '应停止', '偏离主题'
        ]
        
        for keyword in critical_keywords:
            if keyword in response_content:
                should_interrupt = True
                break
        
        result = {
            "evidence_ids": evidence_ids,
            "should_interrupt": should_interrupt,
            "reason": response_content if should_interrupt else "发言正常，无需制止",
            "interruption_content": response_content if should_interrupt else ""
        }
        
        # 二次过滤：降低制止敏感度，避免过度打断
        if result.get("should_interrupt", False):
            reason = result.get("reason", "").lower()
            interruption_content = result.get("interruption_content", "").lower()
            
            # 如果制止理由只是"空泛重复"、"开场白"、"模板化语言"等，则不制止
            non_critical_keywords = [
                "空泛", "开场白", "模板", "重复表述",
                "已无争议", "表态性语言", "常见法律语言",
                "常见表述", "套话", "形式化"
            ]
            
            # 检查是否只是轻微问题
            is_minor_issue = any(keyword in reason or keyword in interruption_content 
                                  for keyword in non_critical_keywords)
            
            # 检查是否有严重问题的关键词
            critical_keywords = [
                "捆造", "伪造", "人身攻击", "新增事实",
                "完全不涉及", "严重偏离", "完全相同",
                "无理取闹", "程序违规"
            ]
            
            has_critical_issue = any(keyword in reason or keyword in interruption_content 
                                      for keyword in critical_keywords)
            
            # 如果只是轻微问题且没有严重问题，则不制止（静默处理，不输出）
            if is_minor_issue and not has_critical_issue:
                # 静默过滤，不输出任何内容
                result["should_interrupt"] = False
                result["reason"] = ""
                result["interruption_content"] = ""
        
        return result
    
    def decide_whether_to_request_supplementary_speech(
        self,
        evidence_ids: List[int],
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        presentation_history: List[Dict] = None,
    ) -> Dict:
        """
        判断是否需要要求某一方补充发言
        Args:
            evidence_ids: 证据ID列表
            evidence_list: 证据列表
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
            presentation_history: 举证质证历史
        Returns:
            判断结果字典，包含是否需要要求补充发言和要求内容
        """
        target_evidence = [e for e in evidence_list if e.get('id') in evidence_ids]
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')}"
            for e in target_evidence
        ])
        
        history_text = ""
        if presentation_history:
            history_text = "\n".join([
                f"- {entry.get('role', '')}: {entry.get('content', '')[:200]}..."
                for entry in presentation_history[-10:]
            ])
        
        # 从 JSON 中读取 prompt 模板
        stage_prompt = self.prompts['法官']['证据调查'].get('决定是否要求补充发言', {})
        system_prompt = self.prompts['法官']['角色设定'] + stage_prompt.get('任务', '请判断是否需要要求某一方进行补充发言（只在确实需要时）。')
        prompt_template = stage_prompt.get('prompt_template', '')
        
        if not prompt_template:
            raise ValueError("未找到 '决定是否要求补充发言' 的 prompt_template，请检查 prompt1107.json 文件")
        
        prompt = prompt_template.format(
            case_facts=case_facts,
            evidence_full=evidence_full,
            dispute_points=dispute_points,
            evidence_text=evidence_text,
            history_text=history_text,
            evidence_ids=evidence_ids
        )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages)
        
        try:
            result = json.loads(response.content)
        except json.JSONDecodeError:
            result = {
                "evidence_ids": evidence_ids,
                "should_request_supplementary": False,
                "reason": "无法解析判断结果",
                "target_role": "",
                "request_content": ""
            }
        
        return result
    
    def decide_whether_to_request_response(
        self,
        evidence_ids: List[int],
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        cross_examination_opinion: str = "",
        presenter_decision: Dict = None,
    ) -> Dict:
        """
        判断是否需要要求举证方对质证意见进行说明
        Args:
            evidence_ids: 证据ID列表
            evidence_list: 证据列表
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
            cross_examination_opinion: 质证意见
            presenter_decision: 举证方决定不回应时的决策信息
        Returns:
            判断结果字典
        """
        target_evidence = [e for e in evidence_list if e.get('id') in evidence_ids]
        evidence_text = "\n".join([
            f"证据{e.get('id')}: {e.get('name', '')} - {e.get('content', '')}"
            for e in target_evidence
        ])
        
        presenter_reason = ""
        if presenter_decision:
            presenter_reason = presenter_decision.get('reason', '')
        
        # 从 JSON 中读取 prompt 模板
        stage_prompt = self.prompts['法官']['证据调查'].get('决定是否要求说明', {})
        system_prompt = self.prompts['法官']['角色设定'] + stage_prompt.get('任务', '请判断是否需要要求举证方对质证意见进行说明。')
        prompt_template = stage_prompt.get('prompt_template', '')
        
        if not prompt_template:
            raise ValueError("未找到 '决定是否要求说明' 的 prompt_template，请检查 prompt1107.json 文件")
        
        prompt = prompt_template.format(
            case_facts=case_facts,
            evidence_full=evidence_full,
            dispute_points=dispute_points,
            evidence_text=evidence_text,
            cross_examination_opinion=cross_examination_opinion,
            presenter_reason=presenter_reason,
            evidence_ids=evidence_ids
        )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages)
        
        try:
            result = json.loads(response.content)
        except json.JSONDecodeError:
            result = {
                "evidence_ids": evidence_ids,
                "should_request_response": False,
                "reason": "无法解析判断结果",
                "request_content": ""
            }
        
        return result
    
    def decide_whether_to_organize_debate(
        self,
        evidence_ids: List[int],
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        evidence_record: Dict = None,
    ) -> Dict:
        """
        判断是否需要组织补充辩论
        注意：此方法已废弃。根据新的设计，质证环节不应有组织辩论的环节，辩论环节只有在证据调查这个环节过了之后才进行整体辩论。
        此方法保留仅为兼容性，始终返回不组织辩论的结果，且不保存到历史记录中。
        """
        # 已废弃：质证环节不应有组织辩论的环节，辩论环节只有在证据调查这个环节过了之后才进行整体辩论
        result = {
            "evidence_ids": evidence_ids,
            "should_organize_debate": False,
            "reason": "质证环节不应有组织辩论的环节，辩论环节只有在证据调查这个环节过了之后才进行整体辩论",
            "debate_topic": ""
        }
        
        # 不再保存到历史记录中，因为质证环节不应有组织辩论的环节
        # self.add_to_history(self.name, decision_text)
        return result
    
    def decide_whether_to_investigate_evidence(
        self,
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        presentation_history: List[Dict] = None,
        application_from_plaintiff: bool = False,
        application_from_defendant: bool = False,
    ) -> Dict:
        """
        判断是否需要法庭自行调查证据
        Args:
            evidence_list: 证据列表
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
            presentation_history: 举证质证历史
            application_from_plaintiff: 原告是否申请法庭调查
            application_from_defendant: 被告是否申请法庭调查
        Returns:
            判断结果字典，包含是否需要调查、调查理由、调查内容等
        """
        history_text = ""
        if presentation_history:
            history_text = "\n".join([
                f"- {entry.get('role', '')}: {entry.get('content', '')[:200]}..."
                for entry in presentation_history[-10:]
            ])
        
        # 统计已出示的证据
        presented_evidence_ids = []
        for entry in (presentation_history or []):
            if entry.get("action") == "present":
                presented_evidence_ids.extend(entry.get("evidence_ids", []))
        
        presented_count = len(presented_evidence_ids)
        total_count = len(evidence_list)
        
        application_info = ""
        if application_from_plaintiff:
            application_info += "原告已申请法庭调查证据。"
        if application_from_defendant:
            application_info += "被告已申请法庭调查证据。"
        if not application_info:
            application_info = "暂无当事人申请法庭调查。"
        
        # 从 JSON 中读取 prompt 模板
        stage_prompt = self.prompts['法官']['证据调查'].get('决定是否法庭调查', {})
        if not stage_prompt:
            # 如果没有专门的prompt，使用通用判断逻辑
            stage_prompt = {
                '任务': '请判断是否需要法庭自行调查证据。根据《民事诉讼法》相关规定，在证据不足或当事人申请时，法庭可以自行调查证据。',
                'prompt_template': (
                    "请根据以下情况判断是否需要法庭自行调查证据：\n\n"
                    "案件事实：\n{case_facts}\n\n"
                    "完整证据材料：\n{evidence_full}\n\n"
                    "争议焦点：\n{dispute_points}\n\n"
                    "已出示证据数量：{presented_count}/{total_count}\n"
                    "申请情况：{application_info}\n\n"
                    "举证质证历史：\n{history_text}\n\n"
                    "请判断：\n"
                    "1. 当前证据是否足以查明案件事实？\n"
                    "2. 是否有必要由法庭调查补充证据？\n"
                    "3. 当事人申请是否合理？\n\n"
                    "请以JSON格式回复：\n"
                    "{{\n"
                    '  "should_investigate": true 或 false,\n'
                    '  "reason": "判断理由",\n'
                    '  "investigation_content": "如需调查，说明调查内容和证据类型",\n'
                    '  "evidence_description": "如需调查，描述需要调查的证据（如：证人证言、书证、物证等）"\n'
                    "}}\n"
                )
            }
        
        system_prompt = self.prompts['法官']['角色设定'] + stage_prompt.get('任务', '请判断是否需要法庭自行调查证据。')
        prompt_template = stage_prompt.get('prompt_template', '')
        
        if not prompt_template:
            # 使用默认模板
            prompt_template = (
                "请根据以下情况判断是否需要法庭自行调查证据：\n\n"
                "案件事实：\n{case_facts}\n\n"
                "完整证据材料：\n{evidence_full}\n\n"
                "争议焦点：\n{dispute_points}\n\n"
                "已出示证据数量：{presented_count}/{total_count}\n"
                "申请情况：{application_info}\n\n"
                "举证质证历史：\n{history_text}\n\n"
                "请判断是否需要法庭自行调查证据，并以JSON格式回复。"
            )
        
        prompt = prompt_template.format(
            case_facts=case_facts,
            evidence_full=evidence_full,
            dispute_points=dispute_points,
            presented_count=presented_count,
            total_count=total_count,
            application_info=application_info,
            history_text=history_text
        )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages)
        
        try:
            result = json.loads(response.content)
        except json.JSONDecodeError:
            result = {
                "should_investigate": False,
                "reason": "无法解析判断结果",
                "investigation_content": "",
                "evidence_description": ""
            }
        
        return result
    
    def investigate_evidence(
        self,
        investigation_content: str,
        evidence_description: str,
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        presentation_history: List[Dict] = None,
    ) -> Dict:
        """
        法庭自行调查证据并出示
        Args:
            investigation_content: 调查内容说明
            evidence_description: 证据描述
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
            presentation_history: 举证质证历史
        Returns:
            调查结果字典，包含调查到的证据信息
        """
        history_text = ""
        if presentation_history:
            history_text = "\n".join([
                f"- {entry.get('role', '')}: {entry.get('content', '')[:200]}..."
                for entry in presentation_history[-10:]
            ])
        
        # 从 JSON 中读取 prompt 模板
        stage_prompt = self.prompts['法官']['证据调查'].get('法庭调查证据', {})
        if not stage_prompt:
            stage_prompt = {
                '任务': '请根据案件情况，模拟法庭调查证据的过程，生成调查到的证据信息。',
                'prompt_template': (
                    "请根据以下情况，模拟法庭调查证据的过程：\n\n"
                    "案件事实：\n{case_facts}\n\n"
                    "完整证据材料：\n{evidence_full}\n\n"
                    "争议焦点：\n{dispute_points}\n\n"
                    "调查内容：{investigation_content}\n"
                    "证据描述：{evidence_description}\n\n"
                    "举证质证历史：\n{history_text}\n\n"
                    "请模拟法庭调查证据的过程，生成调查到的证据信息。\n"
                    "请以JSON格式回复：\n"
                    "{{\n"
                    '  "evidence_id": 证据编号（自动生成，不与现有证据重复）,\n'
                    '  "evidence_name": "证据名称",\n'
                    '  "evidence_content": "证据内容描述",\n'
                    '  "evidence_source": "证据来源（如：法庭调查获取）",\n'
                    '  "evidence_type": "证据类型（如：书证、物证、证人证言等）",\n'
                    '  "presentation": "法庭出示证据的陈述",\n'
                    '  "purpose": "证明目的"\n'
                    "}}\n"
                )
            }
        
        system_prompt = self.prompts['法官']['角色设定'] + stage_prompt.get('任务', '请模拟法庭调查证据的过程。')
        prompt_template = stage_prompt.get('prompt_template', '')
        
        if not prompt_template:
            prompt_template = (
                "请根据以下情况，模拟法庭调查证据的过程：\n\n"
                "案件事实：\n{case_facts}\n\n"
                "完整证据材料：\n{evidence_full}\n\n"
                "争议焦点：\n{dispute_points}\n\n"
                "调查内容：{investigation_content}\n"
                "证据描述：{evidence_description}\n\n"
                "请模拟法庭调查证据的过程，生成调查到的证据信息，并以JSON格式回复。"
            )
        
        prompt = prompt_template.format(
            case_facts=case_facts,
            evidence_full=evidence_full,
            dispute_points=dispute_points,
            investigation_content=investigation_content,
            evidence_description=evidence_description,
            history_text=history_text
        )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages)
        
        try:
            result = json.loads(response.content)
        except json.JSONDecodeError:
            # 如果解析失败，生成一个默认结构
            result = {
                "evidence_id": 999,  # 使用一个较大的编号，避免与现有证据冲突
                "evidence_name": "法庭调查证据",
                "evidence_content": evidence_description or investigation_content,
                "evidence_source": "法庭调查获取",
                "evidence_type": "书证",
                "presentation": f"经法庭调查，现出示以下证据：{evidence_description}",
                "purpose": "补充查明案件事实"
            }
        
        self.add_to_history(self.name, f"法庭调查证据：{result.get('evidence_name', '')} - {result.get('presentation', '')}")
        return result
    
    def evaluate_evidence_admissibility(
        self,
        evidence_investigation_history: List[Dict],
        evidence_list: List[Dict],
        case_facts: str,
        evidence_full: str,
        dispute_points: str = "",
        evidence_admissibility_records: List[Dict] = None,
    ) -> Dict:
        """
        综合判断证据采纳情况，生成证据采纳表格
        Args:
            evidence_investigation_history: 证据调查历史记录
            evidence_list: 证据列表
            case_facts: 案件事实
            evidence_full: 完整证据材料
            dispute_points: 争议焦点
            evidence_admissibility_records: 预先整理的证据记录（可选）
        Returns:
            证据采纳判断结果，包含采纳表格
        """
        # 如果提供了预先整理的记录，直接使用；否则从历史中提取
        if evidence_admissibility_records is None or len(evidence_admissibility_records) == 0:
            # 整理所有出示的证据及其质证信息
            evidence_admissibility_records = []
            
            for entry in evidence_investigation_history:
                if entry.get("action") == "present":
                    evidence_ids = entry.get("evidence_ids", [])
                    for eid in evidence_ids:
                        evidence = next((e for e in evidence_list if e.get('id') == eid), None)
                        if evidence:
                            evidence_admissibility_records.append({
                                "evidence_id": eid,
                                "evidence_name": evidence.get("name", ""),
                                "presented_by": entry.get("role", ""),
                                "presentation": entry.get("content", ""),
                                "cross_examination": None,
                                "response_to_cross_exam": None,
                                "judge_inquiry": None
                            })
                elif entry.get("action") == "cross_examine":
                    evidence_ids = entry.get("evidence_ids", [])
                    cross_exam_result = entry.get("result", {})
                    for record in evidence_admissibility_records:
                        if record.get("evidence_id") in evidence_ids and record.get("cross_examination") is None:
                            record["cross_examination"] = {
                                "role": entry.get("role", ""),
                                "content": entry.get("content", ""),
                                "result": cross_exam_result
                            }
                elif entry.get("action") == "response_to_cross_exam":
                    evidence_ids = entry.get("evidence_ids", [])
                    for record in evidence_admissibility_records:
                        if record.get("evidence_id") in evidence_ids:
                            record["response_to_cross_exam"] = entry.get("content", "")
                elif entry.get("action") == "inquire":
                    evidence_ids = entry.get("evidence_ids", [])
                    for record in evidence_admissibility_records:
                        if record.get("evidence_id") in evidence_ids:
                            record["judge_inquiry"] = entry.get("content", "")
        else:
            # 如果使用了预先提供的记录，还需要从历史中补充质证等信息（仅当记录中没有时）
            records_by_id = {rec.get("evidence_id"): rec for rec in evidence_admissibility_records if rec.get("evidence_id")}
            
            for entry in evidence_investigation_history:
                evidence_ids = entry.get("evidence_ids", [])
                action = entry.get("action", "")
                
                for eid in evidence_ids:
                    if eid in records_by_id:
                        record = records_by_id[eid]
                        
                        if action == "cross_examine" and not record.get("cross_examination"):
                            record["cross_examination"] = {
                                "role": entry.get("role", ""),
                                "content": entry.get("content", ""),
                                "result": entry.get("result", {})
                            }
                        elif action == "response_to_cross_exam" and not record.get("response_to_cross_exam"):
                            record["response_to_cross_exam"] = entry.get("content", "")
                        elif action == "inquire" and not record.get("judge_inquiry"):
                            record["judge_inquiry"] = entry.get("content", "")
        
        # 验证证据记录数量
        if not evidence_admissibility_records or len(evidence_admissibility_records) == 0:
            print(f"警告：evidence_admissibility_records 为空，无法生成证据采纳表格")
            return {
                "admissibility_table": [],
                "adopted_evidence_list": [],
                "summary": "未找到证据记录"
            }
        
        # 构建提示词，让法官综合判断
        evidence_summary_parts = []
        for rec in evidence_admissibility_records:
            evidence_id = rec.get('evidence_id', '')
            evidence_name = rec.get('evidence_name', '')
            presented_by = rec.get('presented_by', '')
            
            # 处理 presentation 字段，可能是字符串或字典
            presentation_content = rec.get('presentation', '')
            if isinstance(presentation_content, dict):
                # 如果是字典，提取关键信息
                presentation_text = (
                    f"证据来源：{presentation_content.get('evidence_source', '')}\n"
                    f"证明目的：{presentation_content.get('purpose', '')}\n"
                    f"举证陈述：{presentation_content.get('presentation', '')}"
                )
            else:
                presentation_text = str(presentation_content)
            
            summary = f"证据{evidence_id} ({evidence_name}):\n"
            summary += f"  举证方：{presented_by}\n"
            summary += f"  举证内容：{presentation_text[:300]}...\n"
            
            if rec.get('cross_examination') and rec['cross_examination'].get('content'):
                summary += f"  质证意见：{rec['cross_examination']['content'][:300]}...\n"
            else:
                summary += f"  质证意见：对方未进行质证\n"
            
            if rec.get('response_to_cross_exam'):
                summary += f"  举证方表态：{str(rec['response_to_cross_exam'])[:300]}...\n"
            else:
                summary += f"  举证方表态：未表态\n"
            
            if rec.get('judge_inquiry'):
                summary += f"  法官询问：{str(rec['judge_inquiry'])[:200]}...\n"
            
            evidence_summary_parts.append(summary)
        
        evidence_summary = "\n".join(evidence_summary_parts)
        
        # 从 JSON 中读取 prompt 模板
        stage_prompt = self.prompts['法官']['证据调查'].get('评估证据采纳', {})
        system_prompt = self.prompts['法官']['角色设定'] + stage_prompt.get('任务', '请综合判断证据的采纳情况。')
        prompt_template = stage_prompt.get('prompt_template', '')
        
        if not prompt_template:
            raise ValueError("未找到 '评估证据采纳' 的 prompt_template，请检查 prompt1107.json 文件")
        
        prompt = prompt_template.format(
            case_facts=case_facts,
            dispute_points=dispute_points,
            evidence_count=len(evidence_admissibility_records),
            evidence_summary=evidence_summary
        )
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = self._invoke_llm(messages)
        
        # 处理可能包含代码块的响应
        response_text = response.content.strip()
        if "```json" in response_text:
            # 提取 JSON 代码块内容
            import re
            json_match = re.search(r'```json\s*\n(.*?)\n```', response_text, re.DOTALL)
            if json_match:
                response_text = json_match.group(1).strip()
        elif "```" in response_text:
            # 提取普通代码块内容
            import re
            code_match = re.search(r'```\s*\n(.*?)\n```', response_text, re.DOTALL)
            if code_match:
                response_text = code_match.group(1).strip()
        
        try:
            result = json.loads(response_text)
        except json.JSONDecodeError:
            # 如果解析失败，尝试从原始响应中提取
            try:
                # 尝试直接解析原始响应
                result = json.loads(response.content)
            except json.JSONDecodeError:
                # 如果还是失败，构建基本结构
                result = {
                    "admissibility_table": [
                        {
                            "evidence_id": rec["evidence_id"],
                            "evidence_name": rec["evidence_name"],
                            "presented_by": rec["presented_by"],
                            "adopted": True,
                            "reason": "待法官详细判断",
                            "proven_fact": ""
                        }
                        for rec in evidence_admissibility_records
                    ],
                    "adopted_evidence_list": [],
                    "summary": response.content
                }
        
        # 确保 adopted_evidence_list 存在
        table = result.get("admissibility_table", [])
        if "adopted_evidence_list" not in result or not result.get("adopted_evidence_list"):
            # 从 admissibility_table 中提取予以采纳的证据
            result["adopted_evidence_list"] = [
                {
                    "evidence_id": item.get("evidence_id"),
                    "evidence_name": item.get("evidence_name"),
                    "presented_by": item.get("presented_by"),
                    "adoption_opinion": item.get("reason", ""),
                    "proven_fact": item.get("proven_fact", "")
                }
                for item in table if item.get("adopted", False)
            ]
        
        # 删除 evidence_type 字段（如果存在）
        for item in result.get("admissibility_table", []):
            if "evidence_type" in item:
                del item["evidence_type"]
        for item in result.get("adopted_evidence_list", []):
            if "evidence_type" in item:
                del item["evidence_type"]
        
        # 保存到历史：保存完整的 JSON 结果，便于后续提取
        import json as json_module
        result_json_str = json_module.dumps(result, ensure_ascii=False, indent=2)
        self.add_to_history(self.name, f"证据采纳判断：```json\n{result_json_str}\n```")
        return result
    
    def make_judgment(
        self,
        case_background: str,
        dispute_points: str,
        trial_history: list,
        case_facts: str,
        evidence: str,
    ) -> str:
        """
        作出判决
        Args:
            case_background: 案件背景
            dispute_points: 争议焦点
            trial_history: 完整庭审历史
            case_facts: 案件事实
            evidence: 证据
        Returns:
            判决书
        """
        stage_prompt = self.prompts['法官']['判决阶段']
        system_prompt = self.prompts['法官']['角色设定'] + stage_prompt['任务']
        history_text = self.get_history_text(trial_history)

        # 使用 TemplateLoader 获取完整提示，包括模板
        from utils.template_loader import TemplateLoader
        loader = TemplateLoader()
        template_block = loader.get_judgment_prompt()
        
        prompt = f"""{template_block}

## 案件材料
案件背景：
{case_background}
争议焦点：
{dispute_points}
庭审历史：
{history_text}
案情：{case_facts}
证据：{evidence}

## 重要提醒
1. **你必须严格按照模板格式生成，就像在模板中填空一样**
2. **保留模板的所有结构、标题、段落格式，不得改变**
3. **将模板中的占位符（如"……"、"×××"等）替换为本案的具体信息**
4. **在模板的"原告×××诉称"部分，概述原告的诉讼请求和事实理由**
5. **在模板的"被告×××辩称"部分，概述被告的答辩内容**
6. **在模板的"经审理查明"部分，写明法院认定的事实和证据**
7. **在模板的"本院认为"部分，写明判决的理由和法律依据**
8. **在模板的"判决如下"部分，写明具体的判决结果**
9. **请确保判决主文中对各项财产分配明确列示百分比，例如"×%份额归×人所有"**
10. **如需引用附加法律条款，请放在"本院认为"部分末尾，采用 Markdown 列表格式**
11. **关于格式要求：模板中的 `<center>` 标签表示内容需要居中显示，`<div align="right">` 表示内容需要右对齐。生成时，请使用 `<div style="text-align: center">` 和 `<div style="text-align: right">` 来实现这些格式效果，不要保留原始的 `<center>` 标签**
12. **重要：模板中括号内的内容（如'（以上写明...'）是提示语，用于指导如何填写，不要将这些提示语包含在最终生成的文书中。生成时应该直接填写实际内容，而不是保留提示语**
13. **输出必须完全符合模板格式，不得自行改变结构**
14. **禁止使用任何表情符号、emoji、特殊符号（如✓、✗、✅、❌、⚠等），只使用纯文本**

现在请严格按照模板格式生成完整的《民事判决书》。"""
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        
        response = self._invoke_llm(messages)
        judgment = response.content
        
        # 后处理：将HTML标签转换为标准格式
        judgment = self._process_html_formatting(judgment)
        
        self.add_to_history(self.name, f"判决书：{judgment}")
        
        return judgment
    
    def evaluate_best_debater(
        self,
        trial_history: list,
        plaintiff_name: str,
        defendant_name: str,
        case_facts: str,
        evidence: str,
        dispute_points: str,
    ) -> Dict:
        """
        评选最佳辩手
        Args:
            trial_history: 完整庭审历史
            plaintiff_name: 原告律师名称
            defendant_name: 被告律师名称
            case_facts: 案件事实
            evidence: 证据
            dispute_points: 争议焦点
        Returns:
            评分结果字典
        """
        # 读取评分标准
        import pandas as pd
        import os
        
        criteria_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', '评分标准.xlsx')
        
        if not os.path.exists(criteria_file):
            raise FileNotFoundError(f"评分标准文件不存在: {criteria_file}")
        
        df = pd.read_excel(criteria_file)
        
        # 构建评分标准文本
        criteria_text = "# 评分标准\n\n"
        for idx, row in df.iterrows():
            yi_ji = row.get('一级指标', '')
            er_ji = row.get('二级指标', '')
            san_ji = row.get('三级指标', '')
            score = row.get('分数', 0)
            
            if pd.notna(yi_ji):
                criteria_text += f"\n## {yi_ji}\n"
            if pd.notna(er_ji):
                criteria_text += f"### {er_ji}\n"
            if pd.notna(san_ji):
                criteria_text += f"- {san_ji} ({score}分)\n"
        
        history_text = self.get_history_text(trial_history)
        
        prompt = f"""请根据以下评分标准，对原告律师和被告律师的庭审表现进行评分，并评选出最佳辩手。

{criteria_text}

## 案件材料
案件事实：
{case_facts}

证据：
{evidence}

争议焦点：
{dispute_points}

庭审历史：
{history_text}

## 评分要求
1. 对原告律师和被告律师分别按照评分标准进行打分
2. 对每个三级指标给出得分和评价（评价要具体、有依据）
3. 二级指标总分、一级指标总分、总分由系统自动计算，不需要你填写
4. 评选出最佳辩手（原告律师或被告律师）

请严格按照以下JSON格式返回（注意：所有总分字段填0即可，系统会自动计算）：
{{
  "原告律师评分": {{
    "总分": 0,
    "一级指标": {{
      "一级指标名称": {{
        "一级指标总分": 0,
        "二级指标": {{
          "二级指标名称": {{
            "二级指标总分": 0,
            "三级指标得分": [
              {{"指标": "指标名称", "得分": 0, "评价": "具体的评价内容，说明得分原因"}}
            ]
          }}
        }}
      }}
    }}
  }},
  "被告律师评分": {{
    "总分": 0,
    "一级指标": {{
      "一级指标名称": {{
        "一级指标总分": 0,
        "二级指标": {{
          "二级指标名称": {{
            "二级指标总分": 0,
            "三级指标得分": [
              {{"指标": "指标名称", "得分": 0, "评价": "具体的评价内容，说明得分原因"}}
            ]
          }}
        }}
      }}
    }}
  }},
  "最佳辩手": "原告律师" 或 "被告律师"
}}
"""
        
        system_prompt = self.prompts['法官']['角色设定'] + "\n请你作为法官，对双方律师的庭审表现进行客观、公正的评分。"
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        
        response = self._invoke_llm(messages)
        
        # 处理可能包含代码块的响应
        response_text = response.content.strip()
        if "```json" in response_text:
            import re
            json_match = re.search(r'```json\s*\n(.*?)\n```', response_text, re.DOTALL)
            if json_match:
                response_text = json_match.group(1).strip()
        elif "```" in response_text:
            import re
            code_match = re.search(r'```\s*\n(.*?)\n```', response_text, re.DOTALL)
            if code_match:
                response_text = code_match.group(1).strip()
        
        try:
            result = json.loads(response_text)
        except json.JSONDecodeError:
            result = {
                "原告律师评分": {"总分": 0, "一级指标": {}},
                "被告律师评分": {"总分": 0, "一级指标": {}},
                "最佳辩手": "未评选"
            }
        
        self.add_to_history(self.name, f"最佳辩手评分：```json\n{json.dumps(result, ensure_ascii=False, indent=2)}\n```")
        
        return result
    
    def generate_selection_reason(self, evaluation_result: Dict) -> str:
        """
        基于评分结果生成评选理由
        
        Args:
            evaluation_result: 评分结果字典，包含原告和被告的详细评分
        
        Returns:
            基于具体评分细节综合生成的评选理由
        """
        best_debater = evaluation_result.get('最佳辩手', '未评选')
        
        if best_debater == '未评选':
            return '（未进行评选）'
        
        plaintiff_score = evaluation_result.get('原告律师评分', {})
        defendant_score = evaluation_result.get('被告律师评分', {})
        
        plaintiff_total = plaintiff_score.get('总分', 0)
        defendant_total = defendant_score.get('总分', 0)
        
        # 收集所有三级指标的评价
        plaintiff_evaluations = []
        defendant_evaluations = []
        
        for yi_ji_name, yi_ji_content in plaintiff_score.get('一级指标', {}).items():
            for er_ji_name, er_ji_content in yi_ji_content.get('二级指标', {}).items():
                for san_ji_item in er_ji_content.get('三级指标得分', []):
                    plaintiff_evaluations.append({
                        '一级指标': yi_ji_name,
                        '二级指标': er_ji_name,
                        '三级指标': san_ji_item.get('指标', ''),
                        '得分': san_ji_item.get('得分', 0),
                        '评价': san_ji_item.get('评价', '')
                    })
        
        for yi_ji_name, yi_ji_content in defendant_score.get('一级指标', {}).items():
            for er_ji_name, er_ji_content in yi_ji_content.get('二级指标', {}).items():
                for san_ji_item in er_ji_content.get('三级指标得分', []):
                    defendant_evaluations.append({
                        '一级指标': yi_ji_name,
                        '二级指标': er_ji_name,
                        '三级指标': san_ji_item.get('指标', ''),
                        '得分': san_ji_item.get('得分', 0),
                        '评价': san_ji_item.get('评价', '')
                    })
        
        # 构建评价文本
        evaluation_text = f"""
## 评分概况
- 原告律师总分：{plaintiff_total}分
- 被告律师总分：{defendant_total}分
- 分差：{abs(plaintiff_total - defendant_total)}分

## 原告律师各项指标评价
"""
        
        current_yi_ji = None
        current_er_ji = None
        for item in plaintiff_evaluations:
            if item['一级指标'] != current_yi_ji:
                evaluation_text += f"\n### {item['一级指标']}\n"
                current_yi_ji = item['一级指标']
                current_er_ji = None
            if item['二级指标'] != current_er_ji:
                evaluation_text += f"\n#### {item['二级指标']}\n"
                current_er_ji = item['二级指标']
            evaluation_text += f"- **{item['三级指标']}**（{item['得分']}分）：{item['评价']}\n"
        
        evaluation_text += "\n## 被告律师各项指标评价\n"
        
        current_yi_ji = None
        current_er_ji = None
        for item in defendant_evaluations:
            if item['一级指标'] != current_yi_ji:
                evaluation_text += f"\n### {item['一级指标']}\n"
                current_yi_ji = item['一级指标']
                current_er_ji = None
            if item['二级指标'] != current_er_ji:
                evaluation_text += f"\n#### {item['二级指标']}\n"
                current_er_ji = item['二级指标']
            evaluation_text += f"- **{item['三级指标']}**（{item['得分']}分）：{item['评价']}\n"
        
        # 使用LLM生成综合评选理由
        prompt = f"""请根据以下详细的评分细节，生成一个综合性的最佳辩手评选理由。

{evaluation_text}

## 要求
1. 基于上述具体的三级指标评价，综合分析双方优劣势
2. 重点对比关键得分差异项（得分差距较大的指标）
3. 总结为什么{best_debater}胜出，必须引用具体的评价内容
4. 字数控制在50-100字
5. 直接输出评选理由文本，不要包含任何格式标记（如markdown、JSON等）
6. 语气应像法官一样客观、专业、简洁

请直接输出评选理由：
"""
        
        try:
            messages = [HumanMessage(content=prompt)]
            response = self._invoke_llm(messages)
            reason = response.content.strip()
            
            # 清理可能的格式标记
            import re
            reason = re.sub(r'```.*?```', '', reason, flags=re.DOTALL)
            reason = re.sub(r'#+\s*', '', reason)
            reason = reason.strip()
            
            return reason if reason else '（评选理由生成失败）'
        
        except Exception as e:
            print(f"⚠️  生成评选理由失败：{e}")
            return f'（基于评分细节，{best_debater}以{abs(plaintiff_total - defendant_total)}分优势胜出）'
    
    def evaluate_best_debater_v2(
        self,
        trial_history: list,
        plaintiff_name: str,
        defendant_name: str,
        case_facts: str,
        evidence: str,
        dispute_points: str,
    ) -> Dict:
        """
        评选最佳辩手（新版本：过程评估 + 结果评估）
        Args:
            trial_history: 完整庭审历史
            plaintiff_name: 原告律师名称
            defendant_name: 被告律师名称
            case_facts: 案件事实
            evidence: 证据
            dispute_points: 争议焦点
        Returns:
            评分结果字典
        """
        import pandas as pd
        import os
        
        # 1. 过程评估
        process_result = self._evaluate_process(
            trial_history, plaintiff_name, defendant_name,
            case_facts, evidence, dispute_points
        )
        
        # 2. 结果评估
        result_result = self._evaluate_result(
            trial_history, plaintiff_name, defendant_name,
            case_facts, evidence, dispute_points
        )
        
        # 3. 综合评分（过程60% + 结果40%）
        final_result = self._combine_evaluations(
            process_result, result_result,
            plaintiff_name, defendant_name
        )
        
        return final_result
    
    def _evaluate_process(
        self,
        trial_history: list,
        plaintiff_name: str,
        defendant_name: str,
        case_facts: str,
        evidence: str,
        dispute_points: str,
    ) -> Dict:
        """过程评估：评估律师在庭审各阶段的表现质量"""
        import pandas as pd
        import os
        
        criteria_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', '过程评估.xlsx')
        
        if not os.path.exists(criteria_file):
            raise FileNotFoundError(f"过程评估文件不存在: {criteria_file}")
        
        df = pd.read_excel(criteria_file)
        
        # 构建评分标准文本
        criteria_text = "# 过程评估标准\n\n"
        for idx, row in df.iterrows():
            yi_ji = row.get('一级指标', '')
            er_ji = row.get('二级指标', '')
            san_ji = row.get('三级指标', '')
            score = row.get('分数', 0)
            
            if pd.notna(yi_ji) and yi_ji:
                criteria_text += f"\n## {yi_ji}\n"
            if pd.notna(er_ji) and er_ji:
                criteria_text += f"### {er_ji}\n"
            if pd.notna(san_ji) and san_ji:
                criteria_text += f"- {san_ji} ({score}分)\n"
        
        history_text = self.get_history_text(trial_history)
        
        # 加载案件背景、法条、证据、类案数据用于核查
        case_background_data = self._load_case_background_data()
        laws_data = self._load_laws_data()
        evidence_data = self._load_evidence_data()
        cases_data = self._load_cases_data()
        
        # 加载评估提示词
        prompt_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'prompts', 'evaluation_prompts.json')
        if os.path.exists(prompt_file):
            with open(prompt_file, 'r', encoding='utf-8') as f:
                eval_prompts = json.load(f)
                process_prompts = eval_prompts.get('过程评估', {})
        else:
            process_prompts = {}
        
        # 构建核查要求文本
        check_requirements = '\n'.join(['- ' + req for req in process_prompts.get('核查要求', [])])
        
        # 构建评分要求文本
        scoring_requirements = '\n'.join(['- ' + req for req in process_prompts.get('评分要求', [])])
        
        prompt = f"""请根据以下评分标准，对原告律师和被告律师在庭审过程中的表现进行评分。

{criteria_text}

## 案件材料
案件事实：
{case_facts}

证据：
{evidence}

争议焦点：
{dispute_points}

庭审历史：
{history_text}

## 核查基准数据（用于验证律师引用的准确性）

### 案件背景数据
{case_background_data}

### 法条数据
{laws_data}

### 证据数据
{evidence_data}

### 类案数据
{cases_data}

## 重要：核查要求
{check_requirements}

## 评分要求
{scoring_requirements}

请严格按照以下JSON格式返回（注意：所有总分字段填0即可，系统会自动计算）：
{{
  "原告律师评分": {{
    "总分": 0,
    "一级指标": {{
      "一级指标名称": {{
        "一级指标总分": 0,
        "二级指标": {{
          "二级指标名称": {{
            "二级指标总分": 0,
            "三级指标得分": [
              {{"指标": "指标名称", "得分": 0, "评价": "具体的评价内容，说明得分原因，如果发现引用错误、事实错误等问题必须明确指出"}}
            ]
          }}
        }}
      }}
    }}
  }},
  "被告律师评分": {{
    "总分": 0,
    "一级指标": {{
      "一级指标名称": {{
        "一级指标总分": 0,
        "二级指标": {{
          "二级指标名称": {{
            "二级指标总分": 0,
            "三级指标得分": [
              {{"指标": "指标名称", "得分": 0, "评价": "具体的评价内容，说明得分原因，如果发现引用错误、事实错误等问题必须明确指出"}}
            ]
          }}
        }}
      }}
    }}
  }}
}}
"""
        
        system_prompt = self.prompts['法官']['角色设定'] + "\n" + process_prompts.get('系统提示', '请你作为法官，对双方律师的庭审表现进行客观、公正的评分。')
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        
        response = self._invoke_llm(messages)
        
        # 解析JSON响应
        response_text = response.content.strip()
        if "```json" in response_text:
            import re
            json_match = re.search(r'```json\s*\n(.*?)\n```', response_text, re.DOTALL)
            if json_match:
                response_text = json_match.group(1).strip()
        elif "```" in response_text:
            import re
            code_match = re.search(r'```\s*\n(.*?)\n```', response_text, re.DOTALL)
            if code_match:
                response_text = code_match.group(1).strip()
        
        try:
            result = json.loads(response_text)
        except json.JSONDecodeError:
            result = {
                "原告律师评分": {"总分": 0, "一级指标": {}},
                "被告律师评分": {"总分": 0, "一级指标": {}}
            }
        
        # 自动计算总分
        result = self._calculate_scores(result)
        
        return result
    
    def _evaluate_result(
        self,
        trial_history: list,
        plaintiff_name: str,
        defendant_name: str,
        case_facts: str,
        evidence: str,
        dispute_points: str,
    ) -> Dict:
        """结果评估：评估律师在关键得分点上的表现"""
        import pandas as pd
        import os
        
        criteria_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', '结果评估.xlsx')
        
        if not os.path.exists(criteria_file):
            raise FileNotFoundError(f"结果评估文件不存在: {criteria_file}")
        
        df = pd.read_excel(criteria_file)
        
        # 构建评分标准文本
        criteria_text = "# 结果评估标准（得分点）\n\n"
        
        plaintiff_points = []
        defendant_points = []
        
        for idx, row in df.iterrows():
            yi_ji = row.get('一级指标', '')
            er_ji = row.get('二级指标', '')
            score = row.get('分值', 0)
            
            if pd.notna(yi_ji) and yi_ji:
                criteria_text += f"\n## {yi_ji}\n"
            
            if pd.notna(er_ji) and er_ji and pd.notna(score):
                criteria_text += f"- {er_ji} ({score}分)\n"
                
                # 区分原告和被告的得分点（确保 yi_ji 是字符串类型）
                if pd.notna(yi_ji) and isinstance(yi_ji, str):
                    if '原告' in yi_ji:
                        plaintiff_points.append({"得分点": er_ji, "分值": score})
                    elif '被告' in yi_ji:
                        defendant_points.append({"得分点": er_ji, "分值": score})
        
        history_text = self.get_history_text(trial_history)
        
        # 加载案件背景、法条、证据、类案数据用于核查
        case_background_data = self._load_case_background_data()
        laws_data = self._load_laws_data()
        evidence_data = self._load_evidence_data()
        cases_data = self._load_cases_data()
        
        # 加载评估提示词
        prompt_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'prompts', 'evaluation_prompts.json')
        if os.path.exists(prompt_file):
            with open(prompt_file, 'r', encoding='utf-8') as f:
                eval_prompts = json.load(f)
                result_prompts = eval_prompts.get('结果评估', {})
        else:
            result_prompts = {}
        
        # 构建核查要求文本
        check_requirements = '\n'.join(['- ' + req for req in result_prompts.get('核查要求', [])])
        
        # 构建评分要求文本
        scoring_requirements = '\n'.join(['- ' + req for req in result_prompts.get('评分要求', [])])
        
        prompt = f"""请根据以下得分点标准，评估原告律师和被告律师是否在书状或辩论过程中提出了相应的观点和论证。

{criteria_text}

## 案件材料
案件事实：
{case_facts}

证据：
{evidence}

争议焦点：
{dispute_points}

庭审历史：
{history_text}

## 核查基准数据（用于验证律师引用的准确性）

### 案件背景数据
{case_background_data}

### 法条数据
{laws_data}

### 证据数据
{evidence_data}

### 类案数据
{cases_data}

## 重要：核查要求
{check_requirements}

## 评分要求
{scoring_requirements}

请严格按照以下JSON格式返回：
{{
  "原告律师得分点评估": [
    {{"得分点": "得分点描述", "分值": 10, "得分": 0, "评价": "是否提及、论证是否充分的具体说明"}}
  ],
  "被告律师得分点评估": [
    {{"得分点": "得分点描述", "分值": 10, "得分": 0, "评价": "是否提及、论证是否充分的具体说明"}}
  ]
}}
"""
        
        system_prompt = self.prompts['法官']['角色设定'] + "\n" + result_prompts.get('系统提示', '请你作为法官，评估双方律师在关键得分点上的表现。')
        
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        
        response = self._invoke_llm(messages)
        
        # 解析JSON响应
        response_text = response.content.strip()
        if "```json" in response_text:
            import re
            json_match = re.search(r'```json\s*\n(.*?)\n```', response_text, re.DOTALL)
            if json_match:
                response_text = json_match.group(1).strip()
        elif "```" in response_text:
            import re
            code_match = re.search(r'```\s*\n(.*?)\n```', response_text, re.DOTALL)
            if code_match:
                response_text = code_match.group(1).strip()
        
        try:
            result = json.loads(response_text)
        except json.JSONDecodeError:
            result = {
                "原告律师得分点评估": [],
                "被告律师得分点评估": []
            }
        
        # 计算总分
        plaintiff_total = sum([item.get('得分', 0) for item in result.get('原告律师得分点评估', [])])
        defendant_total = sum([item.get('得分', 0) for item in result.get('被告律师得分点评估', [])])
        
        result['原告律师总分'] = plaintiff_total
        result['被告律师总分'] = defendant_total
        
        return result
    
    def _load_case_background_data(self) -> str:
        """加载案件背景数据用于核查律师陈述的事实"""
        import os
        case_bg_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'processed', 'case_background.json')
        
        if not os.path.exists(case_bg_file):
            return "案件背景数据文件不存在"
        
        try:
            with open(case_bg_file, 'r', encoding='utf-8') as f:
                case_data = json.load(f)
            
            # 格式化为文本
            bg_text = ""
            
            # 基本信息
            if 'basic_info' in case_data:
                bg_text += "**基本信息**\n"
                basic = case_data['basic_info']
                for key, value in basic.items():
                    bg_text += f"- {key}: {value}\n"
                bg_text += "\n"
            
            # 案件事实
            if 'case_facts' in case_data:
                bg_text += "**案件事实**\n"
                facts = case_data['case_facts']
                if isinstance(facts, dict):
                    for key, value in facts.items():
                        bg_text += f"- {key}: {value}\n"
                elif isinstance(facts, str):
                    bg_text += f"{facts}\n"
                bg_text += "\n"
            
            # 当事人信息
            if 'parties' in case_data:
                bg_text += "**当事人信息**\n"
                parties = case_data['parties']
                if isinstance(parties, dict):
                    for party_type, party_info in parties.items():
                        bg_text += f"- {party_type}: {party_info}\n"
                bg_text += "\n"
            
            # 其他可能的字段
            for key, value in case_data.items():
                if key not in ['basic_info', 'case_facts', 'parties']:
                    bg_text += f"**{key}**\n{value}\n\n"
            
            return bg_text if bg_text else "无案件背景数据"
        except Exception as e:
            return f"加载案件背景数据失败：{e}"
    
    def _load_laws_data(self) -> str:
        """加载法条数据用于核查律师引用"""
        import os
        laws_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'processed', 'laws.json')
        
        if not os.path.exists(laws_file):
            return "法条数据文件不存在"
        
        try:
            with open(laws_file, 'r', encoding='utf-8') as f:
                laws_list = json.load(f)
            
            # 格式化为文本
            laws_text = ""
            for law in laws_list:
                title = law.get('title', '')
                content = law.get('content', '')
                if title and content:
                    laws_text += f"**{title}**\n{content}\n\n"
            
            return laws_text if laws_text else "无法条数据"
        except Exception as e:
            return f"加载法条数据失败：{e}"
    
    def _load_evidence_data(self) -> str:
        """加载证据数据用于核查律师引用"""
        import os
        evidence_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', '对抗证据材料1128.json')
        
        if not os.path.exists(evidence_file):
            return "证据数据文件不存在"
        
        try:
            with open(evidence_file, 'r', encoding='utf-8') as f:
                evidence_list = json.load(f)
            
            # 格式化为文本
            evidence_text = ""
            for evidence in evidence_list:
                编号 = evidence.get('编号', '')
                提供方 = evidence.get('提供方', '')
                证据 = evidence.get('证据', '')
                内容描述 = evidence.get('内容描述', '')
                evidence_text += f"**证据{编号}**（提供方：{提供方}）\n{证据}\n{内容描述}\n\n"
            
            return evidence_text if evidence_text else "无证据数据"
        except Exception as e:
            return f"加载证据数据失败：{e}"
    
    def _load_cases_data(self) -> str:
        """加载类案数据用于核查律师引用的类案"""
        import os
        cases_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'processed', 'cases.json')
        
        if not os.path.exists(cases_file):
            return "类案数据文件不存在"
        
        try:
            with open(cases_file, 'r', encoding='utf-8') as f:
                cases_list = json.load(f)
            
            # 格式化为文本
            cases_text = ""
            for case in cases_list:
                序号 = case.get('序号', '')
                论证观点 = case.get('论证观点', '')
                案件名称 = case.get('案件名称', '')
                案号 = case.get('案号', '')
                审理法院 = case.get('审理法院', '')
                判决摘录 = case.get('判决摘录', '')
                
                cases_text += f"**类案{序号}**\n"
                cases_text += f"- 案号：{案号}\n"
                cases_text += f"- 案件名称：{案件名称}\n"
                cases_text += f"- 审理法院：{审理法院}\n"
                cases_text += f"- 论证观点：{论证观点}\n"
                cases_text += f"- 判决摘录：{判决摘录}\n\n"
            
            return cases_text if cases_text else "无类案数据"
        except Exception as e:
            return f"加载类案数据失败：{e}"
    
    def _calculate_scores(self, evaluation: Dict) -> Dict:
        """自动计算各级指标总分"""
        for lawyer in ['原告律师评分', '被告律师评分']:
            total = 0
            for yi_ji_name, yi_ji_content in evaluation[lawyer].get('一级指标', {}).items():
                yi_ji_total = 0
                for er_ji_name, er_ji_content in yi_ji_content.get('二级指标', {}).items():
                    er_ji_total = sum([item.get('得分', 0) for item in er_ji_content.get('三级指标得分', [])])
                    er_ji_content['二级指标总分'] = er_ji_total
                    yi_ji_total += er_ji_total
                yi_ji_content['一级指标总分'] = yi_ji_total
                total += yi_ji_total
            evaluation[lawyer]['总分'] = total
        
        return evaluation
    
    def _combine_evaluations(
        self,
        process_result: Dict,
        result_result: Dict,
        plaintiff_name: str,
        defendant_name: str,
    ) -> Dict:
        """综合过程评估和结果评估，评选最佳辩手"""
        # 过程评估得分与结果评估得分直接相加
        plaintiff_process_score = process_result.get('原告律师评分', {}).get('总分', 0)
        defendant_process_score = process_result.get('被告律师评分', {}).get('总分', 0)
        
        plaintiff_result_score = result_result.get('原告律师总分', 0)
        defendant_result_score = result_result.get('被告律师总分', 0)
        
        # 计算综合得分（直接相加）
        plaintiff_final_score = plaintiff_process_score + plaintiff_result_score
        defendant_final_score = defendant_process_score + defendant_result_score
        
        # 评选最佳辩手
        best_debater = plaintiff_name if plaintiff_final_score > defendant_final_score else defendant_name
        
        combined_result = {
            "过程评估": process_result,
            "结果评估": result_result,
            "综合得分": {
                "原告律师": {
                    "过程评估得分": plaintiff_process_score,
                    "结果评估得分": plaintiff_result_score,
                    "综合得分": plaintiff_final_score
                },
                "被告律师": {
                    "过程评估得分": defendant_process_score,
                    "结果评估得分": defendant_result_score,
                    "综合得分": defendant_final_score
                }
            },
            "最佳辩手": best_debater
        }
        
        return combined_result
    
    def generate_selection_reason_v2(self, evaluation_result: Dict) -> str:
        """
        基于过程评估和结果评估生成评选理由（新版本）
        
        Args:
            evaluation_result: 综合评分结果字典
        
        Returns:
            综合评选理由
        """
        best_debater = evaluation_result.get('最佳辩手', '未评选')
        
        if best_debater == '未评选':
            return '（未进行评选）'
        
        综合得分 = evaluation_result.get('综合得分', {})
        原告综合 = 综合得分.get('原告律师', {})
        被告综合 = 综合得分.get('被告律师', {})
        
        # 构建评价摘要
        summary_text = f"""## 综合评分概况

### 原告律师
- 过程评估：{原告综合.get('过程评估得分', 0)}分
- 结果评估：{原告综合.get('结果评估得分', 0)}分
- 综合得分：{原告综合.get('综合得分', 0):.2f}分

### 被告律师
- 过程评估：{被告综合.get('过程评估得分', 0)}分
- 结果评估：{被告综合.get('结果评估得分', 0)}分
- 综合得分：{被告综合.get('综合得分', 0):.2f}分

### 分差
- 综合得分差：{abs(原告综合.get('综合得分', 0) - 被告综合.get('综合得分', 0)):.2f}分
"""
        
        # 提取关键评价信息（简化版，只提取部分关键点）
        process_eval = evaluation_result.get('过程评估', {})
        result_eval = evaluation_result.get('结果评估', {})
        
        # 加载评估提示词
        import os
        prompt_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'prompts', 'evaluation_prompts.json')
        if os.path.exists(prompt_file):
            with open(prompt_file, 'r', encoding='utf-8') as f:
                eval_prompts = json.load(f)
                combine_prompts = eval_prompts.get('综合评选', {})
        else:
            combine_prompts = {}
        
        # 构建理由生成要求文本
        reason_requirements = '\n'.join(['- ' + req for req in combine_prompts.get('理由生成要求', [])])
        
        prompt = f"""{summary_text}

## 要求
{reason_requirements}

请直接输出评选理由：
"""
        
        try:
            system_prompt = combine_prompts.get('系统提示', '你是一位资深的法庭评审专家。')
            messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
            response = self._invoke_llm(messages)
            reason = response.content.strip()
            
            # 清理可能的格式标记
            import re
            reason = re.sub(r'```.*?```', '', reason, flags=re.DOTALL)
            reason = re.sub(r'#+\s*', '', reason)
            reason = reason.strip()
            
            return reason if reason else '（评选理由生成失败）'
        
        except Exception as e:
            print(f"⚠️  生成评选理由失败：{e}")
            return f'（基于综合评分，{best_debater}以{abs(原告综合.get("综合得分", 0) - 被告综合.get("综合得分", 0)):.2f}分优势胜出）'
    
    def process(self, input_data: Dict) -> str:
        """处理输入"""
        action = input_data.get("action")
        
        if action == "form_dispute_points":
            return self.form_dispute_points(
                input_data.get("case_background", ""),
                input_data.get("plaintiff_claim", ""),
                input_data.get("defendant_response", "")
            )
        elif action == "make_judgment":
            return self.make_judgment(
                input_data.get("case_background", ""),
                input_data.get("dispute_points", ""),
                input_data.get("trial_history", []),
                input_data.get("case_facts", ""),
                input_data.get("evidence", ""),
                input_data.get("judgment_template", "")
            )
        else:
            return "未知操作"
