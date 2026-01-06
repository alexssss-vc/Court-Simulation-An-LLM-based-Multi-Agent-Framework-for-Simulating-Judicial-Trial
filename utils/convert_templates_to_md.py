"""将 Word 文档模板转换为 Markdown 格式"""
import os
import re
from typing import Optional
import docx
from pathlib import Path

# 尝试导入处理 .doc 文件的库
HAS_TEXTRACT = False
HAS_ANTIWORD = False

try:
    import textract
    HAS_TEXTRACT = True
except ImportError:
    pass

try:
    import subprocess
    # 检查是否有 antiword 命令
    result = subprocess.run(['which', 'antiword'], capture_output=True)
    HAS_ANTIWORD = result.returncode == 0
except:
    pass


def convert_docx_to_markdown(docx_path: str, output_path: Optional[str] = None) -> str:
    """
    将 docx 文件转换为 markdown，尽量保持原有格式
    
    Args:
        docx_path: docx 文件路径
        output_path: 输出 markdown 文件路径（可选）
    
    Returns:
        markdown 文本内容
    """
    doc = docx.Document(docx_path)
    markdown_lines = []
    
    # 用于检测是否在列表中
    in_list = False
    
    for i, para in enumerate(doc.paragraphs):
        text = para.text
        
        # 检查段落样式
        style_name = para.style.name.lower() if para.style else ""
        
        # 检查是否是列表项（通过检查段落开头的数字或符号）
        is_numbered = bool(re.match(r'^\d+[\.、）]', text.strip()))
        is_bulleted = bool(re.match(r'^[•·○●■□▲△►▸→\-]', text.strip()))
        
        # 处理空段落
        if not text.strip():
            if not in_list:
                markdown_lines.append("")
            continue
        
        # 处理标题样式
        if 'heading' in style_name or 'title' in style_name:
            in_list = False
            level = 1
            if 'heading 1' in style_name or 'title' in style_name:
                level = 1
            elif 'heading 2' in style_name:
                level = 2
            elif 'heading 3' in style_name:
                level = 3
            elif 'heading 4' in style_name:
                level = 4
            elif 'heading 5' in style_name:
                level = 5
            elif 'heading 6' in style_name:
                level = 6
            
            formatted_text = _format_runs(para.runs)
            markdown_lines.append(f"{'#' * level} {formatted_text}")
        # 处理中文标题（以"一、二、三、"开头，但保持原格式，不做标记）
        elif re.match(r'^[一二三四五六七八九十]+[、．.]', text.strip()):
            in_list = False
            formatted_text = _format_runs(para.runs)
            # 保持原格式，不添加 markdown 标题标记，因为模板中可能不需要
            markdown_lines.append(formatted_text)
        # 处理列表项（保持原格式，不转换）
        elif is_numbered or is_bulleted:
            in_list = True
            formatted_text = _format_runs(para.runs)
            # 保持原有的数字/符号格式，不转换为 markdown 列表
            markdown_lines.append(formatted_text)
        # 处理普通段落（尽量保持原样）
        else:
            in_list = False
            formatted_text = _format_runs(para.runs)
            markdown_lines.append(formatted_text)
    
    # 处理表格
    for table in doc.tables:
        markdown_lines.append("")  # 表格前空行
        # 处理表头
        if table.rows:
            header_row = table.rows[0]
            header_cells = [cell.text.strip().replace("\n", "<br>") for cell in header_row.cells]
            markdown_lines.append("| " + " | ".join(header_cells) + " |")
            markdown_lines.append("| " + " | ".join(["---"] * len(header_cells)) + " |")
            
            # 处理数据行
            for row in table.rows[1:]:
                cells = [cell.text.strip().replace("\n", "<br>") for cell in row.cells]
                # 确保行数一致
                while len(cells) < len(header_cells):
                    cells.append("")
                markdown_lines.append("| " + " | ".join(cells) + " |")
        markdown_lines.append("")  # 表格后空行
    
    markdown_text = "\n".join(markdown_lines)
    
    # 清理多余的空行（保留段落间的单空行，但不超过两个连续空行）
    markdown_text = re.sub(r'\n{3,}', '\n\n', markdown_text)
    
    # 保存到文件
    if output_path:
        os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(markdown_text)
        print(f"已保存到: {output_path}")
    
    return markdown_text


def _format_runs(runs) -> str:
    """
    格式化段落中的 runs（处理粗体、斜体等）
    注意：尽量保持原格式，不要过度格式化
    
    Args:
        runs: paragraph.runs 列表
    
    Returns:
        格式化后的文本
    """
    formatted_parts = []
    
    for run in runs:
        text = run.text
        if not text:
            continue
        
        # 检查格式，但尽量保持原样
        # 只有当确实有明显的格式时才添加 markdown 标记
        original_text = text
        
        # 应用格式（嵌套顺序很重要）
        if run.italic:
            text = f"*{text}*"
        if run.bold:
            text = f"**{text}**"
        if run.underline and not run.bold and not run.italic:
            # 下划线通常不转换为 markdown，保持原样
            text = original_text
        
        formatted_parts.append(text)
    
    result = "".join(formatted_parts)
    
    # 如果没有格式变化，返回原始文本（所有 run 合并）
    if not any(run.bold or run.italic for run in runs if run.text):
        return "".join(run.text for run in runs)
    
    return result


def convert_doc_to_markdown(doc_path: str, output_path: Optional[str] = None) -> str:
    """
    将 .doc 文件转换为 markdown
    
    Args:
        doc_path: .doc 文件路径
        output_path: 输出 markdown 文件路径（可选）
    
    Returns:
        markdown 文本内容
    """
    text_content = ""
    
    # 方法1: 使用 textract
    if HAS_TEXTRACT:
        try:
            text_content = textract.process(doc_path).decode('utf-8')
        except Exception as e:
            print(f"使用 textract 转换失败: {e}")
    
    # 方法2: 使用 antiword
    if not text_content and HAS_ANTIWORD:
        try:
            import subprocess
            result = subprocess.run(
                ['antiword', doc_path],
                capture_output=True,
                text=True,
                encoding='utf-8'
            )
            if result.returncode == 0:
                text_content = result.stdout
        except Exception as e:
            print(f"使用 antiword 转换失败: {e}")
    
    # 方法3: 尝试使用 macOS 的 textutil 命令
    if not text_content:
        try:
            import subprocess
            result = subprocess.run(
                ['textutil', '-convert', 'txt', '-stdout', doc_path],
                capture_output=True,
                text=True,
                encoding='utf-8',
                timeout=30
            )
            if result.returncode == 0 and result.stdout:
                text_content = result.stdout
        except Exception as e:
            print(f"使用 textutil 转换失败: {e}")
    
    # 方法4: 尝试使用 LibreOffice 转换
    if not text_content:
        try:
            import subprocess
            # 先转换为 docx
            temp_dir = os.path.dirname(doc_path) or '.'
            result = subprocess.run(
                ['libreoffice', '--headless', '--convert-to', 'docx', '--outdir', 
                 temp_dir, doc_path],
                capture_output=True,
                timeout=30
            )
            if result.returncode == 0:
                # 如果成功转换，使用 docx 转换函数
                docx_path = os.path.join(temp_dir, 
                                        os.path.basename(doc_path).replace('.doc', '.docx'))
                if os.path.exists(docx_path):
                    text_content = convert_docx_to_markdown(docx_path, None)
                    # 清理临时文件
                    if docx_path != doc_path:
                        try:
                            os.remove(docx_path)
                        except:
                            pass
        except Exception as e:
            print(f"使用 LibreOffice 转换失败: {e}")
    
    # 如果以上方法都失败，建议用户手动转换
    if not text_content:
        print("警告: 无法自动转换 .doc 文件")
        print("建议方法:")
        print("  1. 在 Microsoft Word 中打开 .doc 文件，另存为 .docx 格式")
        print("  2. 或者安装 antiword: brew install antiword")
        print("  3. 或者使用在线转换工具")
        text_content = f"# 转换说明\n\n"
        text_content += f"无法自动转换 {os.path.basename(doc_path)} 文件。\n\n"
        text_content += "请使用以下方法之一手动转换：\n"
        text_content += "1. 在 Microsoft Word 中打开文件，另存为 .docx 格式\n"
        text_content += "2. 或者安装 antiword: `brew install antiword`\n"
        text_content += "3. 或者使用在线转换工具将 .doc 转换为 .docx\n\n"
        text_content += "转换后，请重新运行此脚本。"
    
    # 简单的文本到 markdown 转换（保持原格式）
    if text_content and not text_content.startswith("# 转换说明"):
        lines = text_content.split('\n')
        markdown_lines = []
        
        for line in lines:
            line = line.rstrip()
            if not line:
                markdown_lines.append("")
            else:
                # 尽量保持原格式，不做过多转换
                markdown_lines.append(line)
        
        markdown_text = "\n".join(markdown_lines)
    else:
        markdown_text = text_content
    
    # 保存到文件
    if output_path:
        os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(markdown_text)
        print(f"已保存到: {output_path}")
    
    return markdown_text


def main():
    """主函数"""
    base_dir = Path(__file__).parent.parent
    data_dir = base_dir / "data"
    
    # 定义要转换的文件
    files_to_convert = [
        ("起诉状模板（详细版）.docx", "起诉状模板（详细版）.md"),
        ("民事判决书(一审民事案件用).doc", "民事判决书模板（详细版）.md"),
        ("民事答辩状（详细版）.docx", "民事答辩状模板（详细版）.md"),
    ]
    
    print("开始转换 Word 文档模板为 Markdown 格式...\n")
    
    for input_file, output_file in files_to_convert:
        input_path = data_dir / input_file
        output_path = data_dir / output_file
        
        if not input_path.exists():
            print(f"警告: 文件不存在 {input_path}")
            continue
        
        print(f"正在转换: {input_file} -> {output_file}")
        
        try:
            if input_file.endswith('.docx'):
                convert_docx_to_markdown(str(input_path), str(output_path))
            elif input_file.endswith('.doc'):
                convert_doc_to_markdown(str(input_path), str(output_path))
            else:
                print(f"不支持的文件格式: {input_file}")
        except Exception as e:
            print(f"转换失败: {e}")
            import traceback
            traceback.print_exc()
        
        print()
    
    print("转换完成！")


if __name__ == "__main__":
    main()

