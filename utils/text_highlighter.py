"""文本高亮工具 - 用于标注法条、证据、案例等"""
import re
from typing import List, Tuple


class TextHighlighter:
    """文本高亮器，用于标注法条、证据、案例等"""
    
    # 法条模式
    LAW_PATTERNS = [
        # 《最高人民法院关于适用〈中华人民共和国婚姻法〉若干问题的解释（一）》第五条规定
        r'《[^》]+(?:解释|规定|通知|意见)[^》]*》[^，。；：]*第[一二三四五六七八九十百千万\d]+条[^，。；：]*(?:规定|款|项)?',
        # 《法律名称》第X条第X款/项（如：第一千零五十一条第一项、第一千零五十一条第一款）
        r'《[^》]+》第[一二三四五六七八九十百千万\d]+条[第]?[一二三四五六七八九十百千万\d]+[款项]',
        # 《法律名称》第X条
        r'《[^》]+》第[一二三四五六七八九十百千万\d]+条',
        # 最高人民法院关于...的解释/规定（不带书名号）
        r'最高人民法院[^，。；：]+(?:解释|规定|通知|意见)[^，。；：]*第[一二三四五六七八九十百千万\d]+条[^，。；：]*(?:规定|款|项)?',
        # 民法典/刑法/合同法等 + 第X条
        r'(?:民法典|刑法|合同法|婚姻法|继承法|侵权责任法|物权法)[^，。；：]*第[一二三四五六七八九十百千万\d]+条[^，。；：]*',
        # 司法解释 + 第X条
        r'《?[^》]*(?:司法解释|适用解释|若干问题的解释)[^》]*》?[^，。；：]*第[一二三四五六七八九十百千万\d]+条',
    ]
    
    # 证据模式
    EVIDENCE_PATTERNS = [
        # 证据X、证据清单中的证据
        r'证据[一二三四五六七八九十\d]+[：:]',
        r'《[^》]*(?:合同|协议|收据|发票|凭证|记录|证明|证书|鉴定|报告)[^》]*》',
        r'[^，。；：]*[合同|协议|收据|发票|凭证|记录|证明|证书|鉴定|报告][^，。；：]*',
    ]
    
    # 案例模式
    CASE_PATTERNS = [
        # 指导案例、典型案例
        r'指导案例[一二三四五六七八九十\d]+号',
        r'典型案例[一二三四五六七八九十\d]+号',
        r'[^，。；：]*(?:案例|判例)[^，。；：]*',
    ]
    
    @staticmethod
    def highlight_laws(text: str) -> str:
        """
        标注法条（红色）
        """
        # 收集所有匹配，避免重复标注
        all_matches = []
        for pattern in TextHighlighter.LAW_PATTERNS:
            for match in re.finditer(pattern, text):
                start, end = match.span()
                matched_text = match.group(0)
                # 检查是否已经被标注过
                if not matched_text.startswith('<span'):
                    all_matches.append((start, end, matched_text))
        
        # 按位置排序，合并重叠的匹配
        if not all_matches:
            return text
        
        # 按开始位置排序
        all_matches.sort(key=lambda x: x[0])
        
        # 合并重叠的匹配
        merged = []
        for start, end, text_match in all_matches:
            if not merged:
                merged.append((start, end, text_match))
            else:
                last_start, last_end, last_text = merged[-1]
                # 如果重叠，合并
                if start <= last_end:
                    # 合并：取更长的匹配
                    if end > last_end:
                        merged[-1] = (last_start, end, text[start:end])
                else:
                    merged.append((start, end, text_match))
        
        # 从后往前替换，避免索引偏移
        result = text
        for start, end, matched_text in reversed(merged):
            highlighted = f'<span style="color: red; font-weight: bold;">{matched_text}</span>'
            result = result[:start] + highlighted + result[end:]
        
        return result
    
    @staticmethod
    def highlight_evidence(text: str) -> str:
        """
        标注证据（蓝色）
        """
        # 收集所有匹配
        all_matches = []
        for pattern in TextHighlighter.EVIDENCE_PATTERNS:
            for match in re.finditer(pattern, text):
                start, end = match.span()
                matched_text = match.group(0)
                if not matched_text.startswith('<span'):
                    all_matches.append((start, end, matched_text))
        
        if not all_matches:
            return text
        
        # 合并重叠匹配
        all_matches.sort(key=lambda x: x[0])
        merged = []
        for start, end, text_match in all_matches:
            if not merged:
                merged.append((start, end, text_match))
            else:
                last_start, last_end, _ = merged[-1]
                if start <= last_end:
                    if end > last_end:
                        merged[-1] = (last_start, end, text[start:end])
                else:
                    merged.append((start, end, text_match))
        
        # 从后往前替换
        result = text
        for start, end, matched_text in reversed(merged):
            highlighted = f'<span style="color: blue; font-weight: bold;">{matched_text}</span>'
            result = result[:start] + highlighted + result[end:]
        
        return result
    
    @staticmethod
    def highlight_cases(text: str) -> str:
        """
        标注案例（绿色）
        """
        # 收集所有匹配
        all_matches = []
        for pattern in TextHighlighter.CASE_PATTERNS:
            for match in re.finditer(pattern, text):
                start, end = match.span()
                matched_text = match.group(0)
                if not matched_text.startswith('<span'):
                    all_matches.append((start, end, matched_text))
        
        if not all_matches:
            return text
        
        # 合并重叠匹配
        all_matches.sort(key=lambda x: x[0])
        merged = []
        for start, end, text_match in all_matches:
            if not merged:
                merged.append((start, end, text_match))
            else:
                last_start, last_end, _ = merged[-1]
                if start <= last_end:
                    if end > last_end:
                        merged[-1] = (last_start, end, text[start:end])
                else:
                    merged.append((start, end, text_match))
        
        # 从后往前替换
        result = text
        for start, end, matched_text in reversed(merged):
            highlighted = f'<span style="color: green; font-weight: bold;">{matched_text}</span>'
            result = result[:start] + highlighted + result[end:]
        
        return result
    
    @staticmethod
    def highlight_all(text: str) -> str:
        """
        标注所有类型（法条、证据、案例）
        注意：先标注法条，再标注证据，最后标注案例，避免重复标注
        """
        result = text
        # 先标注法条（红色）
        result = TextHighlighter.highlight_laws(result)
        # 再标注证据（蓝色）
        result = TextHighlighter.highlight_evidence(result)
        # 最后标注案例（绿色）
        result = TextHighlighter.highlight_cases(result)
        return result


def highlight_text(text: str) -> str:
    """
    便捷函数：对文本进行高亮标注
    """
    return TextHighlighter.highlight_all(text)

