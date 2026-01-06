"""测试模板加载和提示词生成"""
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from utils.template_loader import TemplateLoader

loader = TemplateLoader()

# 检查起诉状模板
print('=' * 80)
print('起诉状提示词检查')
print('=' * 80)
complaint_prompt = loader.get_complaint_prompt()
print(f'提示词总长度: {len(complaint_prompt)} 字符')
print(f'是否包含"模板内容（变量）": {"模板内容（变量）" in complaint_prompt}')
print(f'是否包含代码块标记: {"```" in complaint_prompt}')
print(f'是否包含"起诉状": {"起诉状" in complaint_prompt}')
print(f'是否包含占位符示例: {"[姓名]" in complaint_prompt or "[详细地址]" in complaint_prompt}')

# 检查模板内容
template = loader.load_complaint_templates()['template']
print(f'\n模板内容长度: {len(template)} 字符')
print(f'模板前200字符:')
print(template[:200])
print()

# 检查提示词中是否包含完整模板
if template in complaint_prompt:
    print('✅ 模板完整包含在提示词中')
else:
    print('⚠️ 模板可能未完整包含在提示词中')
    # 检查模板的关键部分
    key_parts = ['请求事项', '事实与理由', '[姓名]', '[详细地址]']
    for part in key_parts:
        if part in template and part in complaint_prompt:
            print(f'  ✅ 包含关键部分: {part}')
        elif part in template:
            print(f'  ❌ 缺少关键部分: {part}')

print('\n' + '=' * 80)
print('答辩状提示词检查')
print('=' * 80)
defense_prompt = loader.get_defense_prompt()
print(f'提示词总长度: {len(defense_prompt)} 字符')
print(f'是否包含"模板内容（变量）": {"模板内容（变量）" in defense_prompt}')
print(f'是否包含"答辩状": {"答辩状" in defense_prompt}')

template_defense = loader.load_defense_templates()['template']
print(f'\n模板内容长度: {len(template_defense)} 字符')
print(f'模板前200字符:')
print(template_defense[:200])

if template_defense in defense_prompt:
    print('✅ 模板完整包含在提示词中')
else:
    print('⚠️ 模板可能未完整包含在提示词中')

print('\n' + '=' * 80)
print('判决书提示词检查')
print('=' * 80)
judgment_prompt = loader.get_judgment_prompt()
print(f'提示词总长度: {len(judgment_prompt)} 字符')
print(f'是否包含"模板内容（变量）": {"模板内容（变量）" in judgment_prompt}')
print(f'是否包含"判决书": {"判决书" in judgment_prompt}')

template_judgment = loader.load_judgment_template()
print(f'\n模板内容长度: {len(template_judgment)} 字符')
print(f'模板前200字符:')
print(template_judgment[:200])

if template_judgment in judgment_prompt:
    print('✅ 模板完整包含在提示词中')
else:
    print('⚠️ 模板可能未完整包含在提示词中')

