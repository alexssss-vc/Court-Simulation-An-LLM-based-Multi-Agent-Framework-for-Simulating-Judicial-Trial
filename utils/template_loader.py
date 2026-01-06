"""模板、填写说明和范例加载工具"""
import os
from typing import Dict, Optional
from docx import Document
from utils.convert_templates_to_md import convert_docx_to_markdown


class TemplateLoader:
    """加载和管理法律文档模板、填写说明和范例"""
    
    def __init__(self, base_dir: Optional[str] = None):
        if base_dir is None:
            base_dir = os.path.dirname(os.path.dirname(__file__))
        self.base_dir = base_dir
        self.data_dir = os.path.join(base_dir, "data")
        
    def load_docx_content(self, file_path: str) -> str:
        """读取docx文件内容，转换为markdown格式"""
        if not os.path.exists(file_path):
            return ""
        try:
            return convert_docx_to_markdown(file_path)
        except Exception as e:
            print(f"警告：读取文件 {file_path} 失败: {e}")
            # 降级处理：直接读取文本
            try:
                doc = Document(file_path)
                return '\n'.join([para.text for para in doc.paragraphs])
            except Exception as e2:
                print(f"降级处理也失败: {e2}")
                return ""
    
    def load_complaint_templates(self) -> Dict[str, str]:
        """加载起诉状相关文件"""
        # 优先使用最新的1205版本模板
        template_md_path = os.path.join(self.data_dir, "起诉状模板-1205.md")
        if os.path.exists(template_md_path):
            with open(template_md_path, 'r', encoding='utf-8') as f:
                template = f.read()
        else:
            # 回退到清洁版模板
            template_md_path = os.path.join(self.data_dir, "1-2-清洁版-起诉状1127.md")
            if os.path.exists(template_md_path):
                with open(template_md_path, 'r', encoding='utf-8') as f:
                    template = f.read()
            else:
                # 如果markdown不存在，尝试从docx转换
                template_docx_path = os.path.join(self.data_dir, "1-2-清洁版-起诉状1127.docx")
                if os.path.exists(template_docx_path):
                    template = self.load_docx_content(template_docx_path)
                else:
                    # 回退到旧模板
                    template_md_path = os.path.join(self.data_dir, "起诉状1121.md")
                    if os.path.exists(template_md_path):
                        with open(template_md_path, 'r', encoding='utf-8') as f:
                            template = f.read()
                    else:
                        template = self.load_docx_content(
                            os.path.join(self.data_dir, "起诉状1121.docx")
                        )
        
        return {
            "template": template,
            "instructions": self.load_docx_content(
                os.path.join(self.data_dir, "起诉状填写说明.docx")
            ),
            "example": self.load_docx_content(
                os.path.join(self.data_dir, "起诉状范例.docx")
            )
        }
    
    def load_defense_templates(self) -> Dict[str, str]:
        """加载答辩状相关文件"""
        # 优先使用最新的1205版本模板
        template_md_path = os.path.join(self.data_dir, "民事答辩状模板-1205.md")
        if os.path.exists(template_md_path):
            with open(template_md_path, 'r', encoding='utf-8') as f:
                template = f.read()
        else:
            # 回退到清洁版模板
            template_md_path = os.path.join(self.data_dir, "2-2-清洁版-答辩状1127.md")
            if os.path.exists(template_md_path):
                with open(template_md_path, 'r', encoding='utf-8') as f:
                    template = f.read()
            else:
                # 如果markdown不存在，尝试从docx转换
                template_docx_path = os.path.join(self.data_dir, "2-2-清洁版-答辩状1127.docx")
                if os.path.exists(template_docx_path):
                    template = self.load_docx_content(template_docx_path)
                else:
                    # 回退到旧模板
                    template_md_path = os.path.join(self.data_dir, "答辩状1121.md")
                    if os.path.exists(template_md_path):
                        with open(template_md_path, 'r', encoding='utf-8') as f:
                            template = f.read()
                    else:
                        template = self.load_docx_content(
                            os.path.join(self.data_dir, "答辩状1121.docx")
                        )
        
        return {
            "template": template,
            "instructions": self.load_docx_content(
                os.path.join(self.data_dir, "答辩状填写说明.docx")
            ),
            "example": self.load_docx_content(
                os.path.join(self.data_dir, "答辩状范例.docx")
            )
        }
    
    def load_judgment_template(self) -> str:
        """加载判决书模板"""
        # 优先使用最新的1205版本模板
        template_md_path = os.path.join(self.data_dir, "民事判决书模板-1205.md")
        if os.path.exists(template_md_path):
            with open(template_md_path, 'r', encoding='utf-8') as f:
                return f.read()
        else:
            # 回退到清洁版模板
            template_md_path = os.path.join(self.data_dir, "3-2-清洁版-民事判决书(一审民事案件用)1127.md")
            if os.path.exists(template_md_path):
                with open(template_md_path, 'r', encoding='utf-8') as f:
                    return f.read()
            else:
                # 如果markdown不存在，尝试从docx转换
                template_docx_path = os.path.join(self.data_dir, "3-2-清洁版-民事判决书(一审民事案件用)1127.docx")
                if os.path.exists(template_docx_path):
                    return self.load_docx_content(template_docx_path)
                else:
                    # 回退到旧模板
                    template_md_path = os.path.join(self.data_dir, "民事判决书(一审民事案件用).md")
                    if os.path.exists(template_md_path):
                        with open(template_md_path, 'r', encoding='utf-8') as f:
                            return f.read()
                    else:
                        return self.load_docx_content(
                            os.path.join(self.data_dir, "民事判决书(一审民事案件用).docx")
                        )
    
    def load_conditional_rules(self) -> str:
        """加载条件规则文件（法定代理人、委托代理人、法定代表人三者释义与适用情形）"""
        rules_md_path = os.path.join(self.data_dir, "法定代理人、委托代理人、法定代表人三者释义与适用情形.md")
        if os.path.exists(rules_md_path):
            with open(rules_md_path, 'r', encoding='utf-8') as f:
                return f.read()
        else:
            # 如果markdown不存在，尝试从docx转换
            rules_docx_path = os.path.join(self.data_dir, "20251205文书模版更新", "法定代理人、委托代理人、法定代表人三者释义与适用情形.docx")
            if os.path.exists(rules_docx_path):
                return self.load_docx_content(rules_docx_path)
            else:
                return ""
    
    def get_complaint_prompt(self) -> str:
        """生成起诉状生成的完整提示，包含模板、填写说明和范例"""
        templates = self.load_complaint_templates()
        conditional_rules = self.load_conditional_rules()
        
        prompt_parts = []
        
        # 0. 条件规则（重要：必须在最前面，让智能体先理解何时需要填写哪些信息）
        # 直接硬编码规则内容，不从文件读取
        prompt_parts.append("# 第一步：仔细学习条件规则（这是理解何时生成可选字段的关键）\n\n")
        prompt_parts.append("## 重要说明\n")
        prompt_parts.append("在开始填写起诉状之前，你**必须先完整阅读并深入理解**以下条件规则。\n")
        prompt_parts.append("这些规则详细说明了在什么情况下需要填写法定代理人、委托代理人、法定代表人等信息。\n")
        prompt_parts.append("你需要理解每种代理人的概念、适用情形、写法格式和具体示例。\n\n")
        prompt_parts.append("**学习任务：**\n")
        prompt_parts.append("1. **理解概念**：仔细阅读法定代理人、委托代理人、法定代表人三者的概念定义\n")
        prompt_parts.append("2. **掌握情形**：深入理解每种代理人适用的主要情形和条件\n")
        prompt_parts.append("3. **学习格式**：记住起诉状中的写法格式和位置要求\n")
        prompt_parts.append("4. **参考示例**：认真学习下面提供的具体示例\n\n")
        prompt_parts.append("---\n\n")
        prompt_parts.append("## 条件规则完整内容\n\n")
        
        # 硬编码规则内容
        prompt_parts.append("**法定代理人、委托代理人、法定代表人三者释义与适用情形**\n\n")
        
        prompt_parts.append("**一、法定代理人**\n\n")
        prompt_parts.append("1、概念：指基于法律（如《民法典》）的直接规定而取得代理权，为无民事行为能力人或限制民事行为能力人（如未成年人、不能辨认自己行为的成年人）代为进行诉讼活动的人。\n\n")
        prompt_parts.append("2、主要情形：\n")
        prompt_parts.append("（1）未成年人：通常情形下由其父母作为法定代理人。父母去世或无监护能力：由（外）祖父母、兄姐或经法律程序指定的其他监护人担任。\n")
        prompt_parts.append("（2）无民事行为能力或限制民事行为能力的成年人：精神病人等，由其配偶、父母、成年子女或其他经法律程序确定的监护人担任。\n\n")
        prompt_parts.append("3、起诉状中的写法：\n")
        prompt_parts.append("原告：[姓名], 性别，民族，出生日期，住址[详细地址]，公民身份号码[身份证号]，联系方式[联系电话]。\n")
        prompt_parts.append("法定代理人：[姓名]（写明与原告的关系，如原告之父）, 性别，民族，出生日期，住址[详细地址]，公民身份号码[身份证号]，联系方式[联系电话]。\n")
        prompt_parts.append("法定代理人：[姓名]（写明与原告的关系，如原告之母）, 性别，民族，出生日期，住址[详细地址]，公民身份号码[身份证号]，联系方式[联系电话]。\n\n")
        prompt_parts.append("4、示例：\n")
        prompt_parts.append("原告：张三，男，汉族，2015年8月1日出生，住广东省深圳市宝安区西乡街道301号，公民身份证号44522020150801304X，联系电话13618300204。\n")
        prompt_parts.append("法定代理人：张一（系原告之父），男，汉族，1980年3月5日出生，住广东省深圳市宝安区西乡街道301号，公民身份证号445220198003053012，联系电话18313600204。\n")
        prompt_parts.append("法定代理人：张二（系原告之母），女，汉族，1982年7月10日出生，住广东省深圳市宝安区西乡街道301号，公民身份证号445220198207101230，联系电话18675664965。\n\n")
        
        prompt_parts.append("**二、委托代理人**\n\n")
        prompt_parts.append("1、概念：指基于当事人、法定代理人或诉讼代表人的明确书面授权，在授权范围内代为进行诉讼活动的人。这是诉讼中最常见、最广泛的代理形式。\n\n")
        prompt_parts.append("2、主要情形：\n")
        prompt_parts.append("（1）律师或基层法律服务工作者：最常见的委托代理人，需提交律师事务所/法律服务所的公函及授权委托书。\n")
        prompt_parts.append("（2）当事人的近亲属或者工作人员：\n")
        prompt_parts.append("    \"近亲属\"指配偶、父母、子女、兄弟姐妹、祖父母、外祖父母、孙子女、外孙子女。\n")
        prompt_parts.append("    \"工作人员\"指与作为当事人的法人、非法人组织存在劳动关系的人员。\n")
        prompt_parts.append("（3）当事人所在社区、单位以及有关社会团体推荐的公民。\n\n")
        prompt_parts.append("3、起诉状中的写法：\n")
        prompt_parts.append("原告：[名称]，住所地：[详细地址]，统一社会信用代码：[具体信息]。\n")
        prompt_parts.append("法定代表人：[姓名]，[职务]。\n")
        prompt_parts.append("委托代理人：[姓名]，[律所名称]律师/原告的近亲属[写明亲属身份]/原告[社区、单位或有关社会团体推荐]。\n\n")
        prompt_parts.append("4、示例：\n")
        prompt_parts.append("原告：发现科技有限公司，住所地吉林省长春市朝阳区华荣大厦201室，统一社会信用代码：11100000MB0142128R。\n")
        prompt_parts.append("法定代表人：李四，该公司总经理。\n")
        prompt_parts.append("委托代理人：王五，得衡律师事务所律师。\n")
        prompt_parts.append("委托代理人：赵六（系原告公司员工），该公司法务专员。\n\n")
        
        prompt_parts.append("**三、法定代表人**\n\n")
        prompt_parts.append("1、概念：指依照法律或者法人章程的规定，代表法人（如公司、事业单位）或非法人组织（如合伙企业、个人独资企业）行使职权的主要负责人。其行为直接被视为该组织本身的行为。\n\n")
        prompt_parts.append("2、主要情形：\n")
        prompt_parts.append("（1）公司制企业：根据公司章程，通常为董事长、执行董事或总经理（经理）。\n")
        prompt_parts.append("（2）非营利法人（如基金会、社会服务机构）：通常为理事长、董事长或章程规定的负责人。\n")
        prompt_parts.append("（3）机关法人、事业单位法人、社会团体法人：通常为法律或章程规定的正职负责人（如局长、校长、会长）。\n")
        prompt_parts.append("（4）非法人组织：如合伙企业的执行事务合伙人；个人独资企业的投资人等。\n\n")
        prompt_parts.append("3、起诉状中的写法：\n")
        prompt_parts.append("原告：[名称]，住所地：[详细地址]，统一社会信用代码：[具体信息]。\n")
        prompt_parts.append("法定代表人：[姓名]，[职务]。\n\n")
        prompt_parts.append("4、示例：\n")
        prompt_parts.append("原告：前进科技有限公司，住所地吉林省长春市朝阳区前进大厦701室，统一社会信用代码：11100000MB0143039R。\n")
        prompt_parts.append("法定代表人：陈七，该公司董事长。\n\n")
        
        prompt_parts.append("---\n\n")
        prompt_parts.append("## 第二步：根据条件规则分析案件\n\n")
        prompt_parts.append("在阅读理解了上述条件规则后，现在你需要根据案件实际情况进行分析判断：\n\n")
        prompt_parts.append("### 判断流程\n\n")
        prompt_parts.append("**关于法定代理人：**\n")
        prompt_parts.append("1. 检查当事人是否为**未成年人**（出生日期距今未满18周岁）\n")
        prompt_parts.append("2. 检查当事人是否为**无民事行为能力或限制民事行为能力的成年人**（如案件事实中提到精神疾病等）\n")
        prompt_parts.append("3. 如果符合上述情形，**必须生成**法定代理人信息，通常为父母、配偶、成年子女等\n")
        prompt_parts.append("4. 如果不符合，**完全删除**模板中'（选择式，如需则生成）法定代理人'这一整行\n\n")
        prompt_parts.append("**关于委托代理人：**\n")
        prompt_parts.append("1. 检查当事人是否为**企业、公司或组织**\n")
        prompt_parts.append("   - 如果是，**强烈建议生成**委托代理人（通常为律师或公司法务人员）\n")
        prompt_parts.append("   - 参考上述条件规则中'二、委托代理人'的示例\n")
        prompt_parts.append("2. 检查案件事实中是否**明确提到律师、代理人、法律顾问**等\n")
        prompt_parts.append("   - 如果提到，**必须生成**委托代理人信息\n")
        prompt_parts.append("3. 评估案件复杂程度：\n")
        prompt_parts.append("   - 涉及**大额款项**（如数十万以上）\n")
        prompt_parts.append("   - 涉及**复杂法律关系**（如合同、侵权、知识产权等专业领域）\n")
        prompt_parts.append("   - 有**多个争议焦点**或证据材料复杂\n")
        prompt_parts.append("   - 如果案件复杂，**建议生成**委托代理人\n")
        prompt_parts.append("4. 对于普通自然人当事人的简单案件，可以不生成委托代理人\n")
        prompt_parts.append("5. 委托代理人可以是：**律师**（最常见）、**近亲属**、**工作人员**、**社区/单位推荐的公民**\n\n")
        prompt_parts.append("**关于法定代表人：**\n")
        prompt_parts.append("1. **仅当当事人是企业、公司或组织时**才需要法定代表人\n")
        prompt_parts.append("2. 如果当事人是自然人，**完全删除**'（选择式，如需则生成）法定代表人'这一整行\n")
        prompt_parts.append("3. 如果当事人是企业/组织，**必须生成**法定代表人信息（通常为董事长、总经理等）\n")
        prompt_parts.append("4. 参考上述条件规则中'三、法定代表人'的示例\n\n")
        prompt_parts.append("### 关键原则\n\n")
        prompt_parts.append("- **必须根据条件规则和案件事实综合判断**，不要想当然\n")
        prompt_parts.append("- **符合条件就生成，不符合就删除整行**，不要保留括号或提示语\n")
        prompt_parts.append("- **生成时必须按照条件规则中的示例格式填写**，包括关系说明、职务等\n")
        prompt_parts.append("- **位置要求**：当事人信息后紧跟其法定代理人/委托代理人/法定代表人（如果需要）\n\n")
        
        # 1. 填写说明
        if templates["instructions"]:
            prompt_parts.append("## 填写说明\n")
            prompt_parts.append("请严格按照以下填写说明来生成起诉状：\n")
            prompt_parts.append(templates["instructions"])
            prompt_parts.append("\n")
        
        # 2. 范例学习
        if templates["example"]:
            prompt_parts.append("## 范例参考\n")
            prompt_parts.append("请仔细学习以下范例，理解其格式、结构和写作风格：\n")
            prompt_parts.append(templates["example"])
            prompt_parts.append("\n")
            prompt_parts.append("注意：范例中的格式、结构、用词风格都应该在你的生成中体现。\n")
            prompt_parts.append("\n")
        
        # 3. 模板标记说明（重要：让模型理解模板中的各种标记）
        prompt_parts.append("## 模板标记说明（必须仔细理解）\n")
        prompt_parts.append("在查看模板之前，你必须先理解模板中各种标记的含义：\n\n")
        prompt_parts.append("### 1. 括号内的说明（如'（选择式，如需则生成）'、'（以上写明...）'等）\n")
        prompt_parts.append("- **这些是填写说明和格式要求，不是要填写的实际内容**\n")
        prompt_parts.append("- 你需要仔细阅读并理解这些说明的含义\n")
        prompt_parts.append("- 例如：'（选择式，如需则生成）'表示这是一个可选字段，你需要根据案件实际情况判断是否需要填写\n")
        prompt_parts.append("- 例如：'（以上写明...）'是格式说明，告诉你这一部分应该填写什么内容\n")
        prompt_parts.append("- **在最终生成的文书中，这些说明性文字应该被删除，只保留实际填写的内容**\n")
        prompt_parts.append("- **但是，你必须先理解这些说明，然后根据说明的要求来填写内容**\n\n")
        prompt_parts.append("### 2. 省略号（……）\n")
        prompt_parts.append("- **省略号表示这里需要填充具体内容**\n")
        prompt_parts.append("- 你需要根据案件事实、证据和法律依据，在这里填写完整、具体的内容\n")
        prompt_parts.append("- 不能简单地保留省略号，必须用实际内容替换\n")
        prompt_parts.append("- 内容应该详细、具体，符合法律文书的写作要求\n\n")
        prompt_parts.append("### 3. 方括号占位符（如[姓名]、[详细地址]、[身份证号]等）\n")
        prompt_parts.append("- **方括号内的内容是需要替换的占位符**\n")
        prompt_parts.append("- 你需要从案件材料中提取相应的信息，替换这些占位符\n")
        prompt_parts.append("- 如果案件材料中没有直接提供，需要根据案件事实合理推断\n")
        prompt_parts.append("- **绝对不能保留方括号和占位符，必须填写完整、真实的信息**\n\n")
        prompt_parts.append("### 4. 示例文字（如'示例：一、答辩人...'）\n")
        prompt_parts.append("- **这些是示例格式，告诉你应该如何组织内容**\n")
        prompt_parts.append("- 你需要理解示例的结构和格式，然后根据案件实际情况填写\n")
        prompt_parts.append("- 可以保留示例的结构，但内容必须替换为本案的具体情况\n\n")
        prompt_parts.append("### 5. 选择性符号（'或'、'/'等）\n")
        prompt_parts.append("- **模板中的'或'、'/'等符号表示二选一或多选一的情况**\n")
        prompt_parts.append("- 例如：'（或依法由审判员独任审判）'表示可以选择'依法由审判员独任审判'，也可以不选\n")
        prompt_parts.append("- 例如：'公开（或不公开）'表示可以选择'公开'或'不公开'，根据实际情况选择其中一个\n")
        prompt_parts.append("- 例如：'经审理查明/本院认定事实如下'表示可以使用'经审理查明'或'本院认定事实如下'，选择一个即可\n")
        prompt_parts.append("- 例如：'请求解除/撤销'表示根据实际情况选择'解除'或'撤销'，只选择一个\n")
        prompt_parts.append("- 例如：'婚生子/女'表示根据实际情况选择'婚生子'或'婚生女'，只选择一个\n")
        prompt_parts.append("- **重要：遇到这些选择性符号时，你必须根据案件实际情况只选择一个选项，不要两个都写上去**\n")
        prompt_parts.append("- **在最终输出中，删除未选择的选项和选择性符号（如'或'、'/'），只保留你选择的那个选项**\n\n")
        prompt_parts.append("**关键理解：模板不仅仅是填空，而是教你如何写法律文书。你需要：**\n")
        prompt_parts.append("1. **理解模板中的说明和格式要求**\n")
        prompt_parts.append("2. **学习范例的写作风格和结构**\n")
        prompt_parts.append("3. **根据案件实际情况，按照模板的格式要求填写内容**\n")
        prompt_parts.append("4. **在理解的基础上填写，而不是机械地替换占位符**\n")
        prompt_parts.append("5. **遇到选择性符号时，根据实际情况只选择一个选项，不要保留多个选项**\n\n")
        
        # 4. 模板结构（作为变量，必须严格遵循）
        if templates["template"]:
            prompt_parts.append("## 模板结构（必须严格遵循）\n")
            prompt_parts.append("以下模板是生成起诉状的唯一标准格式。你必须：\n")
            prompt_parts.append("1. **完全保留模板的所有结构、标题、段落格式和排版**\n")
            prompt_parts.append("2. **仔细阅读模板中的说明文字，理解每个部分的填写要求**\n")
            prompt_parts.append("3. **根据说明要求，将模板中的占位符和省略号替换为本案的具体信息**\n")
            prompt_parts.append("4. **不得删除、修改或重新组织模板的结构，但可以删除说明性文字**\n")
            prompt_parts.append("5. **必须保留模板中的所有 HTML 格式标签，如 `<center>`、`<div align=\"right\">` 等，这些标签用于控制文本的对齐和格式**\n")
            prompt_parts.append("6. **模板中的格式标签（如 `<center>`、`</center>`、`<div align=\"right\">`、`</div>`）必须原样保留，不得删除或修改**\n\n")
            prompt_parts.append("**模板内容（请仔细阅读其中的说明和格式要求）：**\n")
            prompt_parts.append("```\n")
            prompt_parts.append(templates["template"])
            prompt_parts.append("\n```\n\n")
            prompt_parts.append("**重要：**\n")
            prompt_parts.append("1. **即使模板在代码块中展示，你生成的输出也必须保留模板中的所有格式，包括 HTML 标签（如 `<center>`、`<div align=\"right\">` 等）**\n")
            prompt_parts.append("2. **你必须理解模板中的说明文字，然后根据说明的要求填写内容，而不是简单地替换占位符**\n")
            prompt_parts.append("3. **在最终输出中，删除所有说明性文字（括号内的说明），只保留实际填写的内容**\n\n")
        
        # 5. 写作要求
        prompt_parts.append("## 写作要求\n")
        prompt_parts.append("### 理解与填写原则\n")
        prompt_parts.append("- **首先理解模板中的说明和格式要求，然后根据案件实际情况填写**\n")
        prompt_parts.append("- **不要机械地替换占位符，而是要理解每个部分应该填写什么内容，然后填写**\n")
        prompt_parts.append("- **严格按照上述模板格式生成，不得改变模板的结构和格式**\n\n")
        prompt_parts.append("### 占位符处理\n")
        prompt_parts.append("- **方括号占位符（如[姓名]、[详细地址]、[身份证号]、[联系电话]等）必须替换为本案的具体信息**\n")
        prompt_parts.append("- **省略号（……）必须替换为完整、具体的内容，不能保留省略号**\n")
        prompt_parts.append("- **重要：所有信息必须填写完整，包括身份证号、电话号码、联系方式、详细地址等，不得使用 xxx、***、XX 或任何遮盖形式，必须填写完整的真实信息。如果案件材料中没有提供具体地址，请根据案件事实合理推断并填写完整地址，绝对不要使用任何形式的XX占位符，包括但不限于：'XX路'、'XX街道'、'XX街'、'XX号'、'XX小区'、'XX栋'、'XX房'、'XX室'、'XX幢'、'XX花园'、'XX区'、'XX市'、'XX省'等。必须填写完整的、真实的地址信息**\n\n")
        prompt_parts.append("### 说明性文字处理\n")
        prompt_parts.append("- **模板中括号内的说明文字（如'（选择式，如需则生成）'、'（以上写明...）'等）是填写指导，不是要保留的内容**\n")
        prompt_parts.append("- **你需要先理解这些说明的含义，然后根据说明的要求填写内容**\n")
        prompt_parts.append("- **在最终生成的文书中，删除所有说明性文字（括号及其内容），只保留实际填写的内容**\n")
        prompt_parts.append("- **关于可选字段：模板中标记为'（选择式，如需则生成）'的内容，你需要根据案件实际情况和条件规则判断是否需要生成。如果需要，则生成该内容并填写具体信息，同时删除括号和说明文字；如果不需要，则完全删除整行（包括括号和说明文字），不要保留任何痕迹。例如：如果案件中没有法定代理人，则删除'（选择式，如需则生成）法定代理人:...'这一整行。**\n\n")
        prompt_parts.append("### 选择性符号处理\n")
        prompt_parts.append("- **模板中的'或'、'/'等符号表示二选一或多选一的情况**\n")
        prompt_parts.append("- **你必须根据案件实际情况，只选择一个选项，不要两个都写上去**\n")
        prompt_parts.append("- **在最终输出中，删除未选择的选项和选择性符号（如'或'、'/'），只保留你选择的那个选项**\n")
        prompt_parts.append("- **例如：如果模板中有'公开（或不公开）'，根据案件实际情况选择'公开'或'不公开'，只写一个**\n")
        prompt_parts.append("- **例如：如果模板中有'经审理查明/本院认定事实如下'，选择一个表述即可，不要两个都写**\n\n")
        prompt_parts.append("### 格式要求\n")
        prompt_parts.append("- 保留模板中的所有标题、段落分隔、列表格式等\n")
        prompt_parts.append("- **必须保留模板中的所有 HTML 格式标签（如 `<center>`、`</center>`、`<div align=\"right\">`、`</div>` 等），这些标签用于控制文本对齐，必须原样保留**\n")
        prompt_parts.append("- 必须严格按照填写说明的要求来填写每个部分\n")
        prompt_parts.append("- 参考范例的格式和风格，但内容要根据本案实际情况填写\n")
        prompt_parts.append("- 引用证据或法律条文时以 Markdown 列表列明具体来源\n")
        prompt_parts.append("- 起诉状正文不限制字数，但需保持专业、严谨、正式\n")
        prompt_parts.append("- **禁止使用任何表情符号、emoji、特殊符号（如✓、✗、✅、❌、⚠等），只使用纯文本**\n\n")
        prompt_parts.append("### 最终输出要求\n")
        prompt_parts.append("- **你的输出应该看起来就像是在理解了模板说明后，按照格式要求填写好的完整文书**\n")
        prompt_parts.append("- **不应该包含任何说明性文字、占位符或省略号**\n")
        prompt_parts.append("- **应该是一份完整、专业、符合法律文书规范的文件**\n")
        
        return "\n".join(prompt_parts)
    
    def get_defense_prompt(self) -> str:
        """生成答辩状生成的完整提示，包含模板、填写说明和范例"""
        templates = self.load_defense_templates()
        conditional_rules = self.load_conditional_rules()
        
        prompt_parts = []
        
        # 0. 条件规则（重要：必须在最前面，让智能体先理解何时需要填写哪些信息）
        if conditional_rules:
            prompt_parts.append("## 重要：条件规则（必须仔细阅读）\n")
            prompt_parts.append("在生成答辩状之前，你必须仔细阅读以下条件规则，理解在什么情况下需要填写法定代理人、委托代理人、法定代表人等信息：\n\n")
            prompt_parts.append(conditional_rules)
            prompt_parts.append("\n\n")
            prompt_parts.append("**关键要求：**\n")
            prompt_parts.append("1. 在填写答辩状时，你必须根据上述条件规则判断是否需要填写法定代理人、委托代理人、法定代表人等信息。\n")
            prompt_parts.append("2. 只有当案件情况符合条件规则中描述的情形时，才填写相应的信息。\n")
            prompt_parts.append("3. 如果案件情况不符合条件，则完全删除模板中标记为'（选择式，如需则生成）'的整行内容，不要保留任何痕迹。\n")
            prompt_parts.append("4. 如果案件情况符合条件，则按照条件规则中的示例格式填写完整信息。\n\n")
            prompt_parts.append("5. 位置要求：当事人信息后紧跟填写其法定代理人/委托代理人（如果需要）；若不需要则删除该行，不留空行或提示语。\n\n")
        
        # 1. 填写说明
        if templates["instructions"]:
            prompt_parts.append("## 填写说明\n")
            prompt_parts.append("请严格按照以下填写说明来生成答辩状：\n")
            prompt_parts.append(templates["instructions"])
            prompt_parts.append("\n")
        
        # 2. 范例学习
        if templates["example"]:
            prompt_parts.append("## 范例参考\n")
            prompt_parts.append("请仔细学习以下范例，理解其格式、结构和写作风格：\n")
            prompt_parts.append(templates["example"])
            prompt_parts.append("\n")
            prompt_parts.append("注意：范例中的格式、结构、用词风格都应该在你的生成中体现。\n")
            prompt_parts.append("\n")
        
        # 3. 模板标记说明（重要：让模型理解模板中的各种标记）
        prompt_parts.append("## 模板标记说明（必须仔细理解）\n")
        prompt_parts.append("在查看模板之前，你必须先理解模板中各种标记的含义：\n\n")
        prompt_parts.append("### 1. 括号内的说明（如'（选择式，如需则生成）'、'（以上写明...）'等）\n")
        prompt_parts.append("- **这些是填写说明和格式要求，不是要填写的实际内容**\n")
        prompt_parts.append("- 你需要仔细阅读并理解这些说明的含义\n")
        prompt_parts.append("- 例如：'（选择式，如需则生成）'表示这是一个可选字段，你需要根据案件实际情况判断是否需要填写\n")
        prompt_parts.append("- 例如：'（以上写明...）'是格式说明，告诉你这一部分应该填写什么内容\n")
        prompt_parts.append("- **在最终生成的文书中，这些说明性文字应该被删除，只保留实际填写的内容**\n")
        prompt_parts.append("- **但是，你必须先理解这些说明，然后根据说明的要求来填写内容**\n\n")
        prompt_parts.append("### 2. 省略号（……）\n")
        prompt_parts.append("- **省略号表示这里需要填充具体内容**\n")
        prompt_parts.append("- 你需要根据案件事实、证据和法律依据，在这里填写完整、具体的内容\n")
        prompt_parts.append("- 不能简单地保留省略号，必须用实际内容替换\n")
        prompt_parts.append("- 内容应该详细、具体，符合法律文书的写作要求\n\n")
        prompt_parts.append("### 3. 方括号占位符（如[姓名]、[详细地址]、[身份证号]等）\n")
        prompt_parts.append("- **方括号内的内容是需要替换的占位符**\n")
        prompt_parts.append("- 你需要从案件材料中提取相应的信息，替换这些占位符\n")
        prompt_parts.append("- 如果案件材料中没有直接提供，需要根据案件事实合理推断\n")
        prompt_parts.append("- **绝对不能保留方括号和占位符，必须填写完整、真实的信息**\n\n")
        prompt_parts.append("### 4. 示例文字（如'示例：一、答辩人...'）\n")
        prompt_parts.append("- **这些是示例格式，告诉你应该如何组织内容**\n")
        prompt_parts.append("- 你需要理解示例的结构和格式，然后根据案件实际情况填写\n")
        prompt_parts.append("- 可以保留示例的结构，但内容必须替换为本案的具体情况\n\n")
        prompt_parts.append("### 5. 选择性符号（'或'、'/'等）\n")
        prompt_parts.append("- **模板中的'或'、'/'等符号表示二选一或多选一的情况**\n")
        prompt_parts.append("- 例如：'（或依法由审判员独任审判）'表示可以选择'依法由审判员独任审判'，也可以不选\n")
        prompt_parts.append("- 例如：'公开（或不公开）'表示可以选择'公开'或'不公开'，根据实际情况选择其中一个\n")
        prompt_parts.append("- 例如：'经审理查明/本院认定事实如下'表示可以使用'经审理查明'或'本院认定事实如下'，选择一个即可\n")
        prompt_parts.append("- 例如：'请求解除/撤销'表示根据实际情况选择'解除'或'撤销'，只选择一个\n")
        prompt_parts.append("- 例如：'婚生子/女'表示根据实际情况选择'婚生子'或'婚生女'，只选择一个\n")
        prompt_parts.append("- **重要：遇到这些选择性符号时，你必须根据案件实际情况只选择一个选项，不要两个都写上去**\n")
        prompt_parts.append("- **在最终输出中，删除未选择的选项和选择性符号（如'或'、'/'），只保留你选择的那个选项**\n\n")
        prompt_parts.append("**关键理解：模板不仅仅是填空，而是教你如何写法律文书。你需要：**\n")
        prompt_parts.append("1. **理解模板中的说明和格式要求**\n")
        prompt_parts.append("2. **学习范例的写作风格和结构**\n")
        prompt_parts.append("3. **根据案件实际情况，按照模板的格式要求填写内容**\n")
        prompt_parts.append("4. **在理解的基础上填写，而不是机械地替换占位符**\n")
        prompt_parts.append("5. **遇到选择性符号时，根据实际情况只选择一个选项，不要保留多个选项**\n\n")
        
        # 4. 模板结构（作为变量，必须严格遵循）
        if templates["template"]:
            prompt_parts.append("## 模板结构（必须严格遵循）\n")
            prompt_parts.append("以下模板是生成答辩状的唯一标准格式。你必须：\n")
            prompt_parts.append("1. **完全保留模板的所有结构、标题、段落格式和排版**\n")
            prompt_parts.append("2. **仔细阅读模板中的说明文字，理解每个部分的填写要求**\n")
            prompt_parts.append("3. **根据说明要求，将模板中的占位符和省略号替换为本案的具体信息**\n")
            prompt_parts.append("4. **不得删除、修改或重新组织模板的结构，但可以删除说明性文字**\n")
            prompt_parts.append("5. **必须保留模板中的所有 HTML 格式标签，如 `<center>`、`<div align=\"right\">` 等，这些标签用于控制文本的对齐和格式**\n")
            prompt_parts.append("6. **模板中的格式标签（如 `<center>`、`</center>`、`<div align=\"right\">`、`</div>`）必须原样保留，不得删除或修改**\n\n")
            prompt_parts.append("**模板内容（请仔细阅读其中的说明和格式要求）：**\n")
            prompt_parts.append("```\n")
            prompt_parts.append(templates["template"])
            prompt_parts.append("\n```\n\n")
            prompt_parts.append("**重要：**\n")
            prompt_parts.append("1. **即使模板在代码块中展示，你生成的输出也必须保留模板中的所有格式，包括 HTML 标签（如 `<center>`、`<div align=\"right\">` 等）**\n")
            prompt_parts.append("2. **你必须理解模板中的说明文字，然后根据说明的要求填写内容，而不是简单地替换占位符**\n")
            prompt_parts.append("3. **在最终输出中，删除所有说明性文字（括号内的说明），只保留实际填写的内容**\n\n")
        
        # 5. 写作要求
        prompt_parts.append("## 写作要求\n")
        prompt_parts.append("### 理解与填写原则\n")
        prompt_parts.append("- **首先理解模板中的说明和格式要求，然后根据案件实际情况填写**\n")
        prompt_parts.append("- **不要机械地替换占位符，而是要理解每个部分应该填写什么内容，然后填写**\n")
        prompt_parts.append("- **严格按照上述模板格式生成，不得改变模板的结构和格式**\n\n")
        prompt_parts.append("### 占位符处理\n")
        prompt_parts.append("- **方括号占位符（如[姓名]、[详细地址]、[身份证号]、[联系电话]等）必须替换为本案的具体信息**\n")
        prompt_parts.append("- **省略号（……）必须替换为完整、具体的内容，不能保留省略号**\n")
        prompt_parts.append("- **重要：所有信息必须填写完整，包括身份证号、电话号码、联系方式、详细地址等，不得使用 xxx、***、XX 或任何遮盖形式，必须填写完整的真实信息。如果案件材料中没有提供具体地址，请根据案件事实合理推断并填写完整地址，绝对不要使用任何形式的XX占位符，包括但不限于：'XX路'、'XX街道'、'XX街'、'XX号'、'XX小区'、'XX栋'、'XX房'、'XX室'、'XX幢'、'XX花园'、'XX区'、'XX市'、'XX省'等。必须填写完整的、真实的地址信息**\n\n")
        prompt_parts.append("### 说明性文字处理\n")
        prompt_parts.append("- **模板中括号内的说明文字（如‘（选择式，如需则生成）’、‘（以上写明...）’等）是填写指导，不是要保留的内容**\n")
        prompt_parts.append("- **你需要先理解这些说明的含义，然后根据说明的要求填写内容**\n")
        prompt_parts.append("- **在最终生成的文书中，删除所有说明性文字（括号及其内容），只保留实际填写的内容**\n")
        prompt_parts.append("- **关于可选字段：模板中标记为‘（选择式，如需则生成）’的内容，你必须根据上述‘条件规则’部分来判断是否需要生成。仔细分析案件情况，如果符合条件规则中描述的情形，则生成该内容并按照条件规则中的示例格式填写完整信息，同时删除括号和说明文字；如果不符合条件，则完全删除整行（包括括号和说明文字），不要保留任何痕迹。例如：如果案件中的被告是成年人且具有完全民事行为能力，则删除‘（选择式，如需则生成）法定代理人:...’这一整行。**\n")
        prompt_parts.append("\n")
        prompt_parts.append("⚠️ ⚠️ ⚠️ **极其重要！绝对禁止以下错误表述！** ⚠️ ⚠️ ⚠️\n\n")
        prompt_parts.append("**禁止的错误示例：**\n")
        prompt_parts.append("- ❌ **错误1**：委托代理人：无。\n")
        prompt_parts.append("- ❌ **错误2**：法定代理人：无。\n")
        prompt_parts.append("- ❌ **错误3**：法定代表人：无。\n")
        prompt_parts.append("- ❌ **错误4**：委托代理人：无\n")
        prompt_parts.append("- ❌ **错误5**：法定代理人：不详\n")
        prompt_parts.append("- ❌ **错误6**：法定代表人：不适用\n")
        prompt_parts.append("\n")
        prompt_parts.append("**正确的做法：**\n")
        prompt_parts.append("- ✅ **情形1：如果不需要** → 完全删除该行，什么都不写，直接跳过到下一部分\n")
        prompt_parts.append("- ✅ **情形2：如果需要** → 必须填写完整信息，例如：“委托代理人：张三，北京市XX律师事务所律师。”\n")
        prompt_parts.append("\n")
        prompt_parts.append("**记住：只有两种选择 —— 完全删除或者填写完整，绝不允许生成“无”或类似占位符！**\n\n")
        prompt_parts.append("### 格式要求\n")
        prompt_parts.append("- 保留模板中的所有标题、段落分隔、列表格式等\n")
        prompt_parts.append("- **必须保留模板中的所有 HTML 格式标签（如 `<center>`、`</center>`、`<div align=\"right\">`、`</div>` 等），这些标签用于控制文本对齐，必须原样保留**\n")
        prompt_parts.append("- 必须严格按照填写说明的要求来填写每个部分\n")
        prompt_parts.append("- 参考范例的格式和风格，但内容要根据本案实际情况填写\n")
        prompt_parts.append("- 必须逐条回应原告诉讼请求，并对事实与法律进行反驳\n")
        prompt_parts.append("- 引用证据或法律条文时以 Markdown 列表列明具体来源\n")
        prompt_parts.append("- **禁止使用任何表情符号、emoji、特殊符号（如✓、✗、✅、❌、⚠等），只使用纯文本**\n\n")
        prompt_parts.append("### 最终输出要求\n")
        prompt_parts.append("- **你的输出应该看起来就像是在理解了模板说明后，按照格式要求填写好的完整文书**\n")
        prompt_parts.append("- **不应该包含任何说明性文字、占位符或省略号**\n")
        prompt_parts.append("- **应该是一份完整、专业、符合法律文书规范的文件**\n")
        
        return "\n".join(prompt_parts)
    
    def get_judgment_prompt(self) -> str:
        """生成判决书生成的完整提示"""
        template = self.load_judgment_template()
        conditional_rules = self.load_conditional_rules()
        
        prompt_parts = []
        
        # 0. 条件规则（重要：必须在最前面，让智能体先理解何时需要填写哪些信息）
        if conditional_rules:
            prompt_parts.append("## 重要：条件规则（必须仔细阅读）\n")
            prompt_parts.append("在生成判决书之前，你必须仔细阅读以下条件规则，理解在什么情况下需要填写法定代理人、委托代理人、法定代表人等信息：\n\n")
            prompt_parts.append(conditional_rules)
            prompt_parts.append("\n\n")
            prompt_parts.append("**关键要求：**\n")
            prompt_parts.append("1. 在填写判决书时，你必须根据上述条件规则判断是否需要填写法定代理人、委托代理人、法定代表人等信息。\n")
            prompt_parts.append("2. 只有当案件情况符合条件规则中描述的情形时，才填写相应的信息。\n")
            prompt_parts.append("3. 如果案件情况不符合条件，则完全删除模板中标记为'（选择式，如需则生成）'的整行内容，不要保留任何痕迹。\n")
            prompt_parts.append("4. 如果案件情况符合条件，则按照条件规则中的示例格式填写完整信息。\n\n")
        
        # 1. 模板标记说明（重要：让模型理解模板中的各种标记）
        prompt_parts.append("## 模板标记说明（必须仔细理解）\n")
        prompt_parts.append("在查看模板之前，你必须先理解模板中各种标记的含义：\n\n")
        prompt_parts.append("### 1. 括号内的说明（如'（选择式，如需则生成）'、'（或依法由审判员独任审判）'等）\n")
        prompt_parts.append("- **这些是填写说明和格式要求，不是要填写的实际内容**\n")
        prompt_parts.append("- 你需要仔细阅读并理解这些说明的含义\n")
        prompt_parts.append("- 例如：'（选择式，如需则生成）'表示这是一个可选字段，你需要根据案件实际情况判断是否需要填写\n")
        prompt_parts.append("- 例如：'（或依法由审判员独任审判）'是格式说明，告诉你这一部分应该填写什么内容\n")
        prompt_parts.append("- **在最终生成的文书中，这些说明性文字应该被删除，只保留实际填写的内容**\n")
        prompt_parts.append("- **但是，你必须先理解这些说明，然后根据说明的要求来填写内容**\n\n")
        prompt_parts.append("### 2. 省略号（……）\n")
        prompt_parts.append("- **省略号表示这里需要填充具体内容**\n")
        prompt_parts.append("- 你需要根据案件事实、证据和法律依据，在这里填写完整、具体的内容\n")
        prompt_parts.append("- 不能简单地保留省略号，必须用实际内容替换\n")
        prompt_parts.append("- 内容应该详细、具体，符合法律文书的写作要求\n\n")
        prompt_parts.append("### 3. 方括号占位符（如[姓名]、[详细地址]、[身份证号]等）\n")
        prompt_parts.append("- **方括号内的内容是需要替换的占位符**\n")
        prompt_parts.append("- 你需要从案件材料中提取相应的信息，替换这些占位符\n")
        prompt_parts.append("- 如果案件材料中没有直接提供，需要根据案件事实合理推断\n")
        prompt_parts.append("- **绝对不能保留方括号和占位符，必须填写完整、真实的信息**\n\n")
        prompt_parts.append("### 4. 选择性符号（'或'、'/'等）\n")
        prompt_parts.append("- **模板中的'或'、'/'等符号表示二选一或多选一的情况**\n")
        prompt_parts.append("- 例如：'（或依法由审判员独任审判）'表示可以选择'依法由审判员独任审判'，也可以不选\n")
        prompt_parts.append("- 例如：'公开（或不公开）'表示可以选择'公开'或'不公开'，根据实际情况选择其中一个\n")
        prompt_parts.append("- 例如：'经审理查明/本院认定事实如下'表示可以使用'经审理查明'或'本院认定事实如下'，选择一个即可\n")
        prompt_parts.append("- 例如：'请求解除/撤销'表示根据实际情况选择'解除'或'撤销'，只选择一个\n")
        prompt_parts.append("- 例如：'婚生子/女'表示根据实际情况选择'婚生子'或'婚生女'，只选择一个\n")
        prompt_parts.append("- **重要：遇到这些选择性符号时，你必须根据案件实际情况只选择一个选项，不要两个都写上去**\n")
        prompt_parts.append("- **在最终输出中，删除未选择的选项和选择性符号（如'或'、'/'），只保留你选择的那个选项**\n\n")
        prompt_parts.append("**关键理解：模板不仅仅是填空，而是教你如何写法律文书。你需要：**\n")
        prompt_parts.append("1. **理解模板中的说明和格式要求**\n")
        prompt_parts.append("2. **根据案件实际情况，按照模板的格式要求填写内容**\n")
        prompt_parts.append("3. **在理解的基础上填写，而不是机械地替换占位符**\n")
        prompt_parts.append("4. **遇到选择性符号时，根据实际情况只选择一个选项，不要保留多个选项**\n\n")
        
        # 2. 模板结构（作为变量，必须严格遵循）
        if template:
            prompt_parts.append("## 模板结构（必须严格遵循）\n")
            prompt_parts.append("以下模板是生成判决书的唯一标准格式。你必须：\n")
            prompt_parts.append("1. **完全保留模板的所有结构、标题、段落格式和排版**\n")
            prompt_parts.append("2. **仔细阅读模板中的说明文字，理解每个部分的填写要求**\n")
            prompt_parts.append("3. **根据说明要求，将模板中的占位符和省略号替换为本案的具体信息**\n")
            prompt_parts.append("4. **不得删除、修改或重新组织模板的结构，但可以删除说明性文字**\n")
            prompt_parts.append("5. **必须保留模板中的所有 HTML 格式标签，如 `<center>`、`<div align=\"right\">` 等，这些标签用于控制文本的对齐和格式**\n")
            prompt_parts.append("6. **模板中的格式标签（如 `<center>`、`</center>`、`<div align=\"right\">`、`</div>`）必须原样保留，不得删除或修改**\n\n")
            prompt_parts.append("**模板内容（请仔细阅读其中的说明和格式要求）：**\n")
            prompt_parts.append("```\n")
            prompt_parts.append(template)
            prompt_parts.append("\n```\n\n")
            prompt_parts.append("**重要：**\n")
            prompt_parts.append("1. **即使模板在代码块中展示，你生成的输出也必须保留模板中的所有格式，包括 HTML 标签（如 `<center>`、`<div align=\"right\">` 等）**\n")
            prompt_parts.append("2. **你必须理解模板中的说明文字，然后根据说明的要求填写内容，而不是简单地替换占位符**\n")
            prompt_parts.append("3. **在最终输出中，删除所有说明性文字（括号内的说明），只保留实际填写的内容**\n\n")
        
        # 3. 写作要求
        prompt_parts.append("## 写作要求\n")
        prompt_parts.append("### 理解与填写原则\n")
        prompt_parts.append("- **首先理解模板中的说明和格式要求，然后根据案件实际情况填写**\n")
        prompt_parts.append("- **不要机械地替换占位符，而是要理解每个部分应该填写什么内容，然后填写**\n")
        prompt_parts.append("- **严格按照上述模板格式生成，不得改变模板的结构和格式**\n\n")
        prompt_parts.append("### 占位符处理\n")
        prompt_parts.append("- **方括号占位符（如[姓名]、[详细地址]、[身份证号]等）必须替换为本案的具体信息**\n")
        prompt_parts.append("- **省略号（……）必须替换为完整、具体的内容，不能保留省略号**\n\n")
        prompt_parts.append("### 说明性文字处理\n")
        prompt_parts.append("- **模板中括号内的说明文字（如'（选择式，如需则生成）'、'（或依法由审判员独任审判）'等）是填写指导，不是要保留的内容**\n")
        prompt_parts.append("- **你需要先理解这些说明的含义，然后根据说明的要求填写内容**\n")
        prompt_parts.append("- **在最终生成的文书中，删除所有说明性文字（括号及其内容），只保留实际填写的内容**\n")
        prompt_parts.append("- **关于可选字段：模板中标记为'（选择式，如需则生成）'的内容，你必须根据上述'条件规则'部分来判断是否需要生成。仔细分析案件情况，如果符合条件规则中描述的情形，则生成该内容并按照条件规则中的示例格式填写完整信息，同时删除括号和说明文字；如果不符合条件，则完全删除整行（包括括号和说明文字），不要保留任何痕迹。例如：如果案件中的当事人是成年人且具有完全民事行为能力，则删除'（选择式，如需则生成）法定代理人:...'这一整行。**\n\n")
        prompt_parts.append("### 选择性符号处理\n")
        prompt_parts.append("- **模板中的'或'、'/'等符号表示二选一或多选一的情况**\n")
        prompt_parts.append("- **你必须根据案件实际情况，只选择一个选项，不要两个都写上去**\n")
        prompt_parts.append("- **在最终输出中，删除未选择的选项和选择性符号（如'或'、'/'），只保留你选择的那个选项**\n")
        prompt_parts.append("- **例如：如果模板中有'公开（或不公开）'，根据案件实际情况选择'公开'或'不公开'，只写一个**\n")
        prompt_parts.append("- **例如：如果模板中有'经审理查明/本院认定事实如下'，选择一个表述即可，不要两个都写**\n\n")
        prompt_parts.append("### 格式要求\n")
        prompt_parts.append("- 保留模板中的所有标题、段落分隔、列表格式等\n")
        prompt_parts.append("- **必须保留模板中的所有 HTML 格式标签（如 `<center>`、`</center>`、`<div align=\"right\">`、`</div>` 等），这些标签用于控制文本对齐，必须原样保留**\n")
        prompt_parts.append("- 判决书必须严谨、专业、符合法律文书规范\n")
        prompt_parts.append("- 引用法律条文时以 Markdown 列表形式呈现\n")
        prompt_parts.append("- **禁止使用任何表情符号、emoji、特殊符号（如✓、✗、✅、❌、⚠等），只使用纯文本**\n\n")
        prompt_parts.append("### 最终输出要求\n")
        prompt_parts.append("- **你的输出应该看起来就像是在理解了模板说明后，按照格式要求填写好的完整文书**\n")
        prompt_parts.append("- **不应该包含任何说明性文字、占位符或省略号**\n")
        prompt_parts.append("- **应该是一份完整、专业、符合法律文书规范的文件**\n")
        
        return "\n".join(prompt_parts)


if __name__ == "__main__":
    # 测试
    loader = TemplateLoader()
    print("=" * 80)
    print("起诉状提示")
    print("=" * 80)
    print(loader.get_complaint_prompt()[:1000])
    print("\n" + "=" * 80)
    print("答辩状提示")
    print("=" * 80)
    print(loader.get_defense_prompt()[:1000])

