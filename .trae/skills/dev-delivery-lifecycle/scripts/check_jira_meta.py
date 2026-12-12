"""查询 Jira 项目配置

使用 jira_config 模块读取个人令牌（env/.env.local），不再硬编码令牌。
"""
import requests
from jira_config import get_jira_config

cfg = get_jira_config()
if not cfg:
    print('❌ 未配置 Jira 令牌')
    print('   请创建 env/.jira.local 文件（参考 env/.jira.local.example）')
    exit(1)

print(f'连接: {cfg.base_url} (项目: {cfg.project_key})')
print()

print('=== 项目信息 ===')
r = requests.get(f'{cfg.base_url}/rest/api/2/project/{cfg.project_key}', headers=cfg.headers, timeout=10)
if r.status_code == 200:
    proj = r.json()
    print(f'项目Key: {proj["key"]}')
    print(f'项目名: {proj["name"]}')
    print('IssueTypes:')
    for it in proj.get('issueTypes', []):
        print(f'  - {it["name"]} (id={it["id"]}, subtask={it.get("subtask", False)})')
else:
    print(f'获取项目信息失败: HTTP {r.status_code}')

print()
print('=== 创建元数据 ===')
r2 = requests.get(
    f'{cfg.base_url}/rest/api/2/issue/createmeta?projectKeys={cfg.project_key}&expand=projects.issuetypes.fields',
    headers=cfg.headers,
    timeout=10,
)
if r2.status_code == 200:
    meta = r2.json()
    for p in meta.get('projects', []):
        for it in p.get('issuetypes', []):
            fields = it.get('fields', {})
            required = [v['name'] for k, v in fields.items() if v.get('required')]
            print(f'{it["name"]}: 必填字段={required}')
else:
    print(f'获取创建元数据失败: HTTP {r2.status_code}')
