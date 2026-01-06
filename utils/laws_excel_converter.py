"""法条数据转换工具：将Excel格式的法条数据转换为JSON格式"""
import pandas as pd
import json
import os

def convert_laws_excel_to_json():
    """将案例1 legal_clauses-反馈.xlsx转换为JSON格式"""
    base_dir = os.path.dirname(os.path.dirname(__file__))
    excel_path = os.path.join(base_dir, 'data', '案例1 legal_clauses-反馈.xlsx')
    json_path = os.path.join(base_dir, 'data', 'processed', 'laws.json')
    
    if not os.path.exists(excel_path):
        print(f"错误：法条数据文件不存在: {excel_path}")
        return
    
    try:
        # 读取Excel文件
        df = pd.read_excel(excel_path)
        
        print(f"读取到的列名: {df.columns.tolist()}")
        print(f"前3行数据预览:")
        print(df.head(3))
        
        # 转换为JSON格式
        laws_list = []
        
        # 根据Excel的实际列名来处理：主体、法律名称、条文号、法条内容
        for idx, row in df.iterrows():
            # 构建标题：法律名称 + 条文号
            法律名称 = str(row.get('法律名称', '')).strip() if pd.notna(row.get('法律名称')) else ""
            条文号 = str(row.get('条文号', '')).strip() if pd.notna(row.get('条文号')) else ""
            法条内容 = str(row.get('法条内容', '')).strip() if pd.notna(row.get('法条内容')) else ""
            
            # 构建完整的标题
            if 法律名称 and 条文号:
                title = f"{法律名称}{条文号}"
            elif 法律名称:
                title = 法律名称
            elif 条文号:
                title = 条文号
            else:
                # 如果都没有，跳过这条记录
                continue
            
            # 只添加有效的法条
            if title and 法条内容:
                law = {
                    "title": title,
                    "content": 法条内容
                }
                laws_list.append(law)
        
        # 保存为JSON文件
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(laws_list, f, ensure_ascii=False, indent=2)
        
        print(f"\n✅ 法条数据转换成功！")
        print(f"   输入文件: {excel_path}")
        print(f"   输出文件: {json_path}")
        print(f"   转换条目: {len(laws_list)} 条法条")
        
        # 显示前3条示例
        if laws_list:
            print(f"\n前3条法条示例:")
            for i, law in enumerate(laws_list[:3], 1):
                print(f"\n法条 {i}:")
                print(f"  标题: {law['title'][:50]}..." if len(law['title']) > 50 else f"  标题: {law['title']}")
                print(f"  内容: {law['content'][:50]}..." if len(law.get('content', '')) > 50 else f"  内容: {law.get('content', '')}")
        
        return laws_list
        
    except Exception as e:
        print(f"❌ 法条数据转换失败: {e}")
        import traceback
        traceback.print_exc()
        return None


if __name__ == "__main__":
    convert_laws_excel_to_json()
