"""类案数据转换工具：将Excel格式的类案数据转换为JSON格式"""
import pandas as pd
import json
import os

def convert_cases_excel_to_json():
    """将24-类案数据-反馈-去隐私版.xlsx转换为JSON格式"""
    base_dir = os.path.dirname(os.path.dirname(__file__))
    excel_path = os.path.join(base_dir, 'data', '24-类案数据-反馈-去隐私版.xlsx')
    json_path = os.path.join(base_dir, 'data', 'processed', 'cases.json')
    
    if not os.path.exists(excel_path):
        print(f"错误：类案数据文件不存在: {excel_path}")
        return
    
    try:
        # 读取Excel文件
        df = pd.read_excel(excel_path)
        
        # 转换为JSON格式
        cases_list = []
        for _, row in df.iterrows():
            case = {
                "序号": int(row.get('序号', 0)) if pd.notna(row.get('序号')) else 0,
                "论证观点": str(row.get('论证观点（证明事项）', '')).strip() if pd.notna(row.get('论证观点（证明事项）')) else '',
                "案件名称": str(row.get('案件名称', '')).strip() if pd.notna(row.get('案件名称')) else '',
                "案号": str(row.get('案号', '')).strip() if pd.notna(row.get('案号')) else '',
                "审理法院": str(row.get('审理法院', '')).strip() if pd.notna(row.get('审理法院')) else '',
                "判决摘录": str(row.get('判决摘录', '')).strip() if pd.notna(row.get('判决摘录')) else ''
            }
            cases_list.append(case)
        
        # 保存为JSON文件
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(cases_list, f, ensure_ascii=False, indent=2)
        
        print(f"✅ 类案数据转换成功！")
        print(f"   输入文件: {excel_path}")
        print(f"   输出文件: {json_path}")
        print(f"   转换条目: {len(cases_list)} 个类案")
        
        return cases_list
        
    except Exception as e:
        print(f"❌ 类案数据转换失败: {e}")
        import traceback
        traceback.print_exc()
        return None


if __name__ == "__main__":
    convert_cases_excel_to_json()
