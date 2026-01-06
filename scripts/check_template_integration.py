"""详细检查模板集成情况"""
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from utils.template_loader import TemplateLoader

def check_template_integration():
    """检查模板是否正确集成到提示词中"""
    loader = TemplateLoader()
    
    print("=" * 80)
    print("模板集成检查报告")
    print("=" * 80)
    print()
    
    # 1. 检查起诉状
    print("【1. 起诉状模板检查】")
    print("-" * 80)
    complaint_templates = loader.load_complaint_templates()
    complaint_prompt = loader.get_complaint_prompt()
    
    print(f"✅ 模板文件已加载: {len(complaint_templates['template'])} 字符")
    print(f"✅ 填写说明已加载: {len(complaint_templates['instructions'])} 字符")
    print(f"✅ 范例已加载: {len(complaint_templates['example'])} 字符")
    print(f"✅ 提示词已生成: {len(complaint_prompt)} 字符")
    
    # 检查模板是否在提示词中
    template_in_prompt = complaint_templates['template'] in complaint_prompt
    print(f"{'✅' if template_in_prompt else '❌'} 模板完整包含在提示词中: {template_in_prompt}")
    
    # 检查关键标记
    key_markers = [
        "模板内容（变量）",
        "```",
        "必须严格遵循",
        "就像在模板中填空一样",
        "[姓名]",
        "请求事项",
        "事实与理由"
    ]
    print("\n关键标记检查:")
    for marker in key_markers:
        found = marker in complaint_prompt
        print(f"  {'✅' if found else '❌'} {marker}: {found}")
    
    print()
    
    # 2. 检查答辩状
    print("【2. 答辩状模板检查】")
    print("-" * 80)
    defense_templates = loader.load_defense_templates()
    defense_prompt = loader.get_defense_prompt()
    
    print(f"✅ 模板文件已加载: {len(defense_templates['template'])} 字符")
    print(f"✅ 填写说明已加载: {len(defense_templates['instructions'])} 字符")
    print(f"✅ 范例已加载: {len(defense_templates['example'])} 字符")
    print(f"✅ 提示词已生成: {len(defense_prompt)} 字符")
    
    template_in_prompt = defense_templates['template'] in defense_prompt
    print(f"{'✅' if template_in_prompt else '❌'} 模板完整包含在提示词中: {template_in_prompt}")
    
    key_markers = [
        "模板内容（变量）",
        "```",
        "必须严格遵循",
        "[姓名]",
        "答辩意见"
    ]
    print("\n关键标记检查:")
    for marker in key_markers:
        found = marker in defense_prompt
        print(f"  {'✅' if found else '❌'} {marker}: {found}")
    
    print()
    
    # 3. 检查判决书
    print("【3. 判决书模板检查】")
    print("-" * 80)
    judgment_template = loader.load_judgment_template()
    judgment_prompt = loader.get_judgment_prompt()
    
    print(f"✅ 模板文件已加载: {len(judgment_template)} 字符")
    print(f"✅ 提示词已生成: {len(judgment_prompt)} 字符")
    
    template_in_prompt = judgment_template in judgment_prompt
    print(f"{'✅' if template_in_prompt else '❌'} 模板完整包含在提示词中: {template_in_prompt}")
    
    key_markers = [
        "模板内容（变量）",
        "```",
        "必须严格遵循",
        "民事判决书",
        "原告",
        "被告",
        "本院认为"
    ]
    print("\n关键标记检查:")
    for marker in key_markers:
        found = marker in judgment_prompt
        print(f"  {'✅' if found else '❌'} {marker}: {found}")
    
    print()
    
    # 4. 检查智能体代码
    print("【4. 智能体代码检查】")
    print("-" * 80)
    
    # 检查plaintiff_lawyer.py
    try:
        with open('agents/plaintiff_lawyer.py', 'r', encoding='utf-8') as f:
            plaintiff_code = f.read()
        uses_template_loader = 'TemplateLoader' in plaintiff_code
        uses_integrated_prompt = 'integrated_prompt' in plaintiff_code
        has_template_instructions = '严格按照模板格式' in plaintiff_code
        print(f"{'✅' if uses_template_loader else '❌'} 使用TemplateLoader: {uses_template_loader}")
        print(f"{'✅' if uses_integrated_prompt else '❌'} 使用integrated_prompt: {uses_integrated_prompt}")
        print(f"{'✅' if has_template_instructions else '❌'} 包含模板格式指令: {has_template_instructions}")
    except Exception as e:
        print(f"❌ 无法检查plaintiff_lawyer.py: {e}")
    
    # 检查defendant_lawyer.py
    try:
        with open('agents/defendant_lawyer.py', 'r', encoding='utf-8') as f:
            defendant_code = f.read()
        uses_template_loader = 'TemplateLoader' in defendant_code
        uses_integrated_prompt = 'integrated_prompt' in defendant_code
        has_template_instructions = '严格按照模板格式' in defendant_code
        print(f"{'✅' if uses_template_loader else '❌'} 使用TemplateLoader: {uses_template_loader}")
        print(f"{'✅' if uses_integrated_prompt else '❌'} 使用integrated_prompt: {uses_integrated_prompt}")
        print(f"{'✅' if has_template_instructions else '❌'} 包含模板格式指令: {has_template_instructions}")
    except Exception as e:
        print(f"❌ 无法检查defendant_lawyer.py: {e}")
    
    # 检查judge.py
    try:
        with open('agents/judge.py', 'r', encoding='utf-8') as f:
            judge_code = f.read()
        uses_template_loader = 'TemplateLoader' in judge_code
        uses_template_block = 'template_block' in judge_code
        has_template_instructions = '严格按照模板格式' in judge_code
        print(f"{'✅' if uses_template_loader else '❌'} 使用TemplateLoader: {uses_template_loader}")
        print(f"{'✅' if uses_template_block else '❌'} 使用template_block: {uses_template_block}")
        print(f"{'✅' if has_template_instructions else '❌'} 包含模板格式指令: {has_template_instructions}")
    except Exception as e:
        print(f"❌ 无法检查judge.py: {e}")
    
    print()
    print("=" * 80)
    print("检查完成！")
    print("=" * 80)

if __name__ == "__main__":
    check_template_integration()

