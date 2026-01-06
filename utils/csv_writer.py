"""CSV文件写入工具"""
import csv
from typing import List, Dict, Any
import os


def recalculate_scores(evaluation_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    重新计算评分数据，确保各级指标分数一致
    
    Args:
        evaluation_data: 原始评分数据字典
    
    Returns:
        修正后的评分数据字典
    """
    corrected_data = {}
    
    for role_name, role_data in evaluation_data.items():
        if role_name == '最佳辩手' or role_name == '评选理由' or role_name == '模型配置':
            corrected_data[role_name] = role_data
            continue
        
        corrected_role = {
            '一级指标': {}
        }
        
        yi_ji_zhi_biao = role_data.get('一级指标', {})
        role_total = 0
        
        for yi_ji_name, yi_ji_content in yi_ji_zhi_biao.items():
            corrected_yi_ji = {
                '二级指标': {}
            }
            
            er_ji_zhi_biao = yi_ji_content.get('二级指标', {})
            yi_ji_total = 0
            
            for er_ji_name, er_ji_content in er_ji_zhi_biao.items():
                san_ji_list = er_ji_content.get('三级指标得分', [])
                
                # 重新计算二级指标总分（三级指标之和）
                er_ji_calculated = sum(item.get('得分', 0) for item in san_ji_list)
                
                corrected_yi_ji['二级指标'][er_ji_name] = {
                    '二级指标总分': er_ji_calculated,
                    '三级指标得分': san_ji_list
                }
                
                yi_ji_total += er_ji_calculated
            
            # 重新计算一级指标总分（二级指标之和）
            corrected_yi_ji['一级指标总分'] = yi_ji_total
            corrected_role['一级指标'][yi_ji_name] = corrected_yi_ji
            role_total += yi_ji_total
        
        # 重新计算总分（一级指标之和）
        corrected_role['总分'] = role_total
        corrected_data[role_name] = corrected_role
    
    return corrected_data


def write_evaluation_to_csv(
    file_path: str,
    evaluation_data: Dict[str, Any],
    model_names: Dict[str, str]
) -> None:
    """
    将评分数据写入CSV文件
    
    Args:
        file_path: CSV文件路径
        evaluation_data: 评分数据字典
        model_names: 模型名称字典 {'plaintiff': 'qwen3-max', 'defendant': '...', 'judge': '...'}
    """
    # 确保目录存在
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    
    # 重新计算分数，确保各级指标一致
    print("⚡ 正在计算评分总分...")
    corrected_evaluation_data = recalculate_scores(evaluation_data)
    
    # 输出计算结果
    for role_name in ['原告律师评分', '被告律师评分']:
        if role_name in corrected_evaluation_data:
            total = corrected_evaluation_data[role_name].get('总分', 0)
            print(f"  ✅ {role_name}：{total}分")
    
    evaluation_data = corrected_evaluation_data
    
    rows = []
    
    # 添加模型配置信息
    rows.append(['模型配置'])
    rows.append(['角色', '模型名称'])
    rows.append(['原告律师', model_names.get('plaintiff', '未知')])
    rows.append(['被告律师', model_names.get('defendant', '未知')])
    rows.append(['法官', model_names.get('judge', '未知')])
    rows.append([])  # 空行分隔
    
    # 处理评分数据
    for role_name, role_data in evaluation_data.items():
        # 跳过非评分数据字段
        if role_name in ['最佳辩手', '评选理由', '模型配置']:
            continue
        
        # 确保 role_data 是字典类型
        if not isinstance(role_data, dict):
            continue
            
        rows.append([f'{role_name}评分'])
        rows.append([])
        
        # 一级指标
        total_score = role_data.get('总分', 0)
        rows.append(['总分', total_score])
        rows.append([])
        
        yi_ji_zhi_biao = role_data.get('一级指标', {})
        
        for yi_ji_name, yi_ji_content in yi_ji_zhi_biao.items():
            rows.append(['一级指标', yi_ji_name])
            yi_ji_score = yi_ji_content.get('一级指标总分', 0)
            rows.append(['一级指标总分', yi_ji_score])
            rows.append([])
            
            # 二级指标
            er_ji_zhi_biao = yi_ji_content.get('二级指标', {})
            
            for er_ji_name, er_ji_content in er_ji_zhi_biao.items():
                rows.append(['', '二级指标', er_ji_name])
                er_ji_score = er_ji_content.get('二级指标总分', 0)
                rows.append(['', '二级指标总分', er_ji_score])
                rows.append([])
                
                # 三级指标
                san_ji_list = er_ji_content.get('三级指标得分', [])
                
                if san_ji_list:
                    rows.append(['', '', '三级指标', '得分', '评价'])
                    
                    for san_ji_item in san_ji_list:
                        zhi_biao = san_ji_item.get('指标', '')
                        de_fen = san_ji_item.get('得分', 0)
                        ping_jia = san_ji_item.get('评价', '')
                        rows.append(['', '', zhi_biao, de_fen, ping_jia])
                    
                    rows.append([])
            
            rows.append([])
    
    # 最佳辩手
    best_debater = evaluation_data.get('最佳辩手', '未评选')
    rows.append(['最佳辩手', best_debater])
    
    # 写入CSV文件
    with open(file_path, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerows(rows)
    
    print(f"✓ 评分详情CSV已保存到: {file_path}")


def write_evaluation_to_csv_v2(
     file_path: str,
     evaluation_data: Dict[str, Any],
     model_names: Dict[str, str]
 ) -> None:
     """
     将新版评分数据（过程评估 + 结果评估）写入CSV文件
     
     Args:
         file_path: CSV文件路径
         evaluation_data: 评分数据字典（包含过程评估、结果评估、综合得分）
         model_names: 模型名称字典
     """
     # 确保目录存在
     os.makedirs(os.path.dirname(file_path), exist_ok=True)
     
     rows = []
     
     # 添加模型配置信息
     rows.append(['模型配置'])
     rows.append(['角色', '模型名称'])
     rows.append(['原告律师', model_names.get('plaintiff', '未知')])
     rows.append(['被告律师', model_names.get('defendant', '未知')])
     rows.append(['法官', model_names.get('judge', '未知')])
     rows.append([])  # 空行分隔
     
     # 综合得分概况
     rows.append(['综合得分概况'])
     rows.append([])
     
     综合得分 = evaluation_data.get('综合得分', {})
     原告综合 = 综合得分.get('原告律师', {})
     被告综合 = 综合得分.get('被告律师', {})
     
     rows.append(['角色', '过程评估', '结果评估', '综合得分'])
     rows.append([
         '原告律师',
         原告综合.get('过程评估得分', 0),
         原告综合.get('结果评估得分', 0),
         f"{(原告综合.get('综合得分', 0)):.2f}"
     ])
     rows.append([
         '被告律师',
         被告综合.get('过程评估得分', 0),
         被告综合.get('结果评估得分', 0),
         f"{(被告综合.get('综合得分', 0)):.2f}"
     ])
     rows.append([])
     
     # 过程评估详情
     rows.append(['过程评估详情'])
     rows.append([])
     
     process_eval = evaluation_data.get('过程评估', {})
     for role_name in ['原告律师评分', '被告律师评分']:
         role_data = process_eval.get(role_name, {})
         if not isinstance(role_data, dict):
             continue
         
         rows.append([role_name])
         total_score = role_data.get('总分', 0)
         rows.append(['总分', total_score])
         rows.append([])
         
         yi_ji_zhi_biao = role_data.get('一级指标', {})
         
         for yi_ji_name, yi_ji_content in yi_ji_zhi_biao.items():
             rows.append(['一级指标', yi_ji_name])
             yi_ji_score = yi_ji_content.get('一级指标总分', 0)
             rows.append(['一级指标总分', yi_ji_score])
             rows.append([])
             
             er_ji_zhi_biao = yi_ji_content.get('二级指标', {})
             
             for er_ji_name, er_ji_content in er_ji_zhi_biao.items():
                 rows.append(['', '二级指标', er_ji_name])
                 er_ji_score = er_ji_content.get('二级指标总分', 0)
                 rows.append(['', '二级指标总分', er_ji_score])
                 rows.append([])
                 
                 san_ji_list = er_ji_content.get('三级指标得分', [])
                 
                 if san_ji_list:
                     rows.append(['', '', '三级指标', '得分', '评价'])
                     
                     for san_ji_item in san_ji_list:
                         zhi_biao = san_ji_item.get('指标', '')
                         de_fen = san_ji_item.get('得分', 0)
                         ping_jia = san_ji_item.get('评价', '')
                         rows.append(['', '', zhi_biao, de_fen, ping_jia])
                     
                     rows.append([])
             
             rows.append([])
         
         rows.append([])
     
     # 结果评估详情
     rows.append(['结果评估详情（得分点）'])
     rows.append([])
     
     result_eval = evaluation_data.get('结果评估', {})
     
     # 原告得分点
     rows.append(['原告律师得分点评估'])
     plaintiff_total = result_eval.get('原告律师总分', 0)
     rows.append(['总分', plaintiff_total])
     rows.append([])
     
     plaintiff_points = result_eval.get('原告律师得分点评估', [])
     if plaintiff_points:
         rows.append(['得分点', '分值', '得分', '评价'])
         for point in plaintiff_points:
             rows.append([
                 point.get('得分点', ''),
                 point.get('分值', 0),
                 point.get('得分', 0),
                 point.get('评价', '')
             ])
     rows.append([])
     rows.append([])
     
     # 被告得分点
     rows.append(['被告律师得分点评估'])
     defendant_total = result_eval.get('被告律师总分', 0)
     rows.append(['总分', defendant_total])
     rows.append([])
     
     defendant_points = result_eval.get('被告律师得分点评估', [])
     if defendant_points:
         rows.append(['得分点', '分值', '得分', '评价'])
         for point in defendant_points:
             rows.append([
                 point.get('得分点', ''),
                 point.get('分值', 0),
                 point.get('得分', 0),
                 point.get('评价', '')
             ])
     rows.append([])
     
     # 最佳辩手
     best_debater = evaluation_data.get('最佳辩手', '未评选')
     rows.append(['最佳辩手', best_debater])
     
     # 写入CSV文件
     with open(file_path, 'w', encoding='utf-8-sig', newline='') as f:
         writer = csv.writer(f)
         writer.writerows(rows)
     
     print(f"✓ 评分详情CSV已保存到: {file_path}")
