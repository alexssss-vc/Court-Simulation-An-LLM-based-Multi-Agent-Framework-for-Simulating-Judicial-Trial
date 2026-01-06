"""清理已生成的文档，移除HTML标签和颜色代码"""
import os
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from utils.clean_markdown import clean_markdown, convert_json_to_markdown


def clean_document_file(file_path: str):
    """清理单个文档文件"""
    if not os.path.exists(file_path):
        print(f"文件不存在: {file_path}")
        return
    
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 判断是否是JSON格式（答辩状）
    if "答辩" in file_path and content.strip().startswith("{"):
        cleaned = convert_json_to_markdown(content, "被告答辩状")
    else:
        cleaned = clean_markdown(content)
    
    # 保存清理后的内容
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(cleaned)
    
    print(f"✅ 已清理: {file_path}")


def clean_all_docs(output_dir: str):
    """清理输出目录中的所有文档"""
    output_path = Path(output_dir)
    
    if not output_path.exists():
        print(f"目录不存在: {output_dir}")
        return
    
    # 查找所有.md文件
    md_files = list(output_path.rglob("*.md"))
    
    print(f"找到 {len(md_files)} 个Markdown文件")
    
    for md_file in md_files:
        clean_document_file(str(md_file))
    
    print(f"\n✅ 已完成清理 {len(md_files)} 个文件")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        output_dir = sys.argv[1]
    else:
        # 默认使用最新的输出目录
        outputs_dir = project_root / "outputs"
        if outputs_dir.exists():
            dirs = sorted([d for d in outputs_dir.iterdir() if d.is_dir()], key=lambda x: x.stat().st_mtime, reverse=True)
            if dirs:
                output_dir = str(dirs[0])
                print(f"使用最新输出目录: {output_dir}")
            else:
                print("未找到输出目录")
                sys.exit(1)
        else:
            print("outputs目录不存在")
            sys.exit(1)
    
    clean_all_docs(output_dir)

