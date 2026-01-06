import pandas as pd
import json

df = pd.read_excel('data/prompt1107.xlsx')

prompts = {}
for _, row in df.iterrows():
    role = row['角色']
    stage = row['庭审阶段']
    if role not in prompts:
        prompts[role] = {}
    prompts[role][stage] = {
        '角色设定': row['角色设定'],
        '任务': row['任务'],
        '输出格式要求': row.get('输出格式要求', '')  # Handle possible NaN
    }

with open('data/prompt1107.json', 'w', encoding='utf-8') as f:
    json.dump(prompts, f, ensure_ascii=False, indent=4)
