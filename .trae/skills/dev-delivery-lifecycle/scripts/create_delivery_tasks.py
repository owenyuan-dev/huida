#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Jira Delivery Lifecycle - 批量创建交付任务脚本

功能:
1. 从JSON配置文件读取任务列表
2. 在Jira父需求下批量创建开发子任务和自测任务
3. 支持工时预估设置
4. 输出创建结果报告

用法:
    python create_delivery_tasks.py \
        --parent SAAS-XXXX \
        --tasks tasks.json \
        --token $JIRA_TOKEN \
        --base-url https://jira.example.com

依赖:
    requests >= 2.28.0
"""

import argparse
import io
import sys

# Windows UTF-8 输出修复
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
import json
import sys
import os
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Optional


class JiraDeliveryTaskCreator:
    """Jira交付任务创建器"""
    
    def __init__(self, base_url: str, token: str):
        """
        初始化Jira客户端
        
        Args:
            base_url: Jira服务地址 (如 https://jira.example.com)
            token: Bearer Token
        """
        self.base_url = base_url.rstrip('/')
        self.headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
        
        # 验证连接
        try:
            import requests
            response = requests.get(
                f'{self.base_url}/rest/api/2/myself',
                headers=self.headers,
                timeout=10
            )
            if response.status_code == 200:
                user_info = response.json()
                print(f"✅ Jira连接成功! 当前用户: {user_info.get('displayName', 'Unknown')}")
            else:
                print(f"⚠️ Jira返回状态码: {response.status_code}")
        except ImportError:
            print("❌ 缺少requests库，请执行: pip install requests")
            sys.exit(1)
        except Exception as e:
            print(f"❌ Jira连接失败: {e}")
            sys.exit(1)
    
    def get_parent_issue(self, issue_key: str) -> Dict[str, Any]:
        """
        获取父需求详情
        
        Args:
            issue_key: 需求编号 (如 SAAS-XXXX)
            
        Returns:
            需求详情字典
        """
        import requests
        
        response = requests.get(
            f'{self.base_url}/rest/api/2/issue/{issue_key}', headers=self.headers, timeout=30)
        
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            raise ValueError(f"需求 {issue_key} 不存在")
        else:
            raise RuntimeError(f"获取需求失败: {response.status_code} - {response.text}")
    
    def create_subtask(
        self,
        parent_key: str,
        summary: str,
        description: str,
        issue_type: str = "开发子任务",
        priority: Optional[str] = None,
        original_estimate: Optional[str] = None,
        assignee: Optional[str] = None,
        labels: Optional[List[str]] = None,
        components: Optional[List[str]] = None,
        role: Optional[str] = None  # 新增：角色标识（前端/后端/全栈等）
    ) -> Dict[str, Any]:
        """
        创建子任务

        Args:
            parent_key: 父需求编号
            summary: 任务标题
            description: 任务描述 (支持Jira文本格式)
            issue_type: 问题类型 (Sub-task / Bug / Task等)
            priority: 优先级 (Highest/High/Medium/Low/Lowest)
            original_estimate: 原始预估工时 (如 "2h", "1d 2h")
            assignee: 指派人 (用户名或邮箱)
            labels: 标签列表
            components: 组件列表
            role: 角色标识 (前端/后端/全栈/设计/测试等)，会自动添加到标题前

        Returns:
            创建的任务信息
        """
        import requests

        # 如果提供了 role，在标题前添加 [角色] 标识
        if role and not summary.startswith('['):
            summary = f"[{role}] {summary}"
        
        # 构建任务数据（只添加非空字段，适配不同 Jira 屏幕方案）
        payload = {
            'fields': {
                'project': {'key': parent_key.split('-')[0]},
                'parent': {'key': parent_key},
                'summary': summary,
                'description': description,
                'issuetype': {'name': issue_type},
            }
        }

        # 可选字段：只在提供时才添加
        if priority:
            payload['fields']['priority'] = {'name': priority}
        
        if labels:
            payload['fields']['labels'] = labels
        
        if components:
            payload['fields']['components'] = [{'name': c} for c in components]
        
        # 设置指派人
        if assignee:
            payload['fields']['assignee'] = {'name': assignee}
        
        # 设置预估工时（可选，部分 Jira 不支持）
        if original_estimate:
            try:
                # 解析工时字符串（支持 "2h", "2.5h", "1d 2h" 等格式）
                hours = float(original_estimate.replace('h', '').replace('d', '').split()[0])
                payload['fields']['timetracking'] = {
                    'originalEstimate': str(int(hours)) + 'h'  # Jira 需要整数
                }
            except (ValueError, IndexError):
                # 工时格式不正确时跳过
                pass
        
        # 发送请求
        url = f'{self.base_url}/rest/api/2/issue'
        response = requests.post(
            url,
            headers=self.headers,
            json=payload,
            timeout=30
        )
        
        if response.status_code == 201:
            task_data = response.json()
            task_key = task_data['key']
            print(f"  ✅ 创建成功: {task_key} - {summary}")
            return task_data
        else:
            error_msg = response.json().get('errors', response.text)
            print(f"  ❌ 创建失败: {error_msg}")
            return {'error': error_msg}
    
    def batch_create_tasks(
        self,
        parent_key: str,
        tasks_config: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        批量创建任务
        
        Args:
            parent_key: 父需求编号
            tasks_config: 任务配置 (从JSON文件加载)
            
        Returns:
            创建结果列表
        """
        results = []
        
        print(f"\n📋 开始为 {parent_key} 创建子任务...")
        print("=" * 60)
        
        # 创建开发任务
        dev_tasks = tasks_config.get('development_tasks', [])
        if dev_tasks:
            print(f"\n🔧 开发任务 ({len(dev_tasks)} 个):")
            print("-" * 40)
            
            for idx, task in enumerate(dev_tasks, 1):
                result = self.create_subtask(
                    parent_key=parent_key,
                    summary=task.get('summary', f'Task-{idx}'),
                    description=task.get('description', ''),
                    issue_type=task.get('type', '开发子任务'),
                    original_estimate=task.get('estimate'),
                    assignee=task.get('assignee'),
                    role=task.get('role')  # 传递角色标识
                )
                result['config'] = task
                results.append(result)
        
        # 创建自测任务
        test_tasks = tasks_config.get('test_tasks', [])
        if test_tasks:
            print(f"\n🧪 自测任务 ({len(test_tasks)} 个):")
            print("-" * 40)
            
            for idx, task in enumerate(test_tasks, 1):
                result = self.create_subtask(
                    parent_key=parent_key,
                    summary=task.get('summary', f'Self-Test-{idx}'),
                    description=task.get('description', ''),
                    issue_type=task.get('type', '测试子任务'),
                    original_estimate=task.get('estimate'),
                    assignee=task.get('assignee'),
                    role=task.get('role')  # 传递角色标识
                )
                result['config'] = task
                results.append(result)
        
        return results
    
    def generate_report(
        self,
        parent_key: str,
        results: List[Dict[str, Any]],
        output_file: Optional[str] = None
    ) -> str:
        """
        生成创建结果报告
        
        Args:
            parent_key: 父需求编号
            results: 创建结果列表
            output_file: 输出文件路径 (可选)
            
        Returns:
            报告内容
        """
        success_count = sum(1 for r in results if 'key' in r and 'error' not in r)
        fail_count = len(results) - success_count
        total_estimate = 0
        for r in results:
            if 'config' in r:
                try:
                    est = r['config'].get('estimate', '0h')
                    hours = float(est.replace('h', '').replace('d', '').split()[0])
                    total_estimate += int(hours)
                except (ValueError, IndexError, AttributeError):
                    pass
        
        report = f"""
# Jira 任务创建报告

**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**父需求**: [{parent_key}]({self.base_url}/browse/{parent_key})

## 统计摘要

| 指标 | 数值 |
|------|------|
| 总任务数 | {len(results)} |
| 成功创建 | {success_count} |
| 创建失败 | {fail_count} |
| 总预估工时 | ~{total_estimate}h |

## 任务清单

### 开发任务

| # | Key | 任务名称 | 预估工时 | 状态 | 链接 |
|---|-----|---------|---------|------|------|
"""
        
        dev_idx = 0
        test_idx = 0
        for r in results:
            if 'error' in r or 'key' not in r:
                continue

            config = r.get('config', {})
            # 从 Jira 返回数据获取 summary，或从 config 获取
            summary = r.get('fields', {}).get('summary', '') or config.get('summary', '')
            # 判断是否为测试任务（通过 key 或 config）
            is_test = 'test' in str(config.get('type', '')).lower() or '自测' in summary

            if is_test:
                test_idx += 1
                report += f"| T{test_idx} | {r['key']} | {summary} | {config.get('estimate', '-')} | ✅ | [查看]({self.base_url}/browse/{r['key']}) |\n"
            else:
                dev_idx += 1
                report += f"| D{dev_idx} | {r['key']} | {summary} | {config.get('estimate', '-')} | ✅ | [查看]({self.base_url}/browse/{r['key']}) |\n"
        
        report += "\n### 自测任务\n\n（见上方清单中T开头项）\n"
        
        if fail_count > 0:
            report += "\n## ⚠️ 失败任务\n\n"
            for r in results:
                if 'error' in r:
                    config = r.get('config', {})
                    report += f"- **{config.get('summary', 'Unknown')}**: {r['error']}\n"
        
        report += f"\n---\n*由 jt-delivery-lifecycle 技能自动生成*\n"
        
        # 写入文件
        if output_file:
            Path(output_file).write_text(report, encoding='utf-8')
            print(f"\n📄 报告已保存到: {output_file}")
        
        return report


def load_tasks_from_json(json_path: str) -> Dict[str, Any]:
    """从JSON文件加载任务配置"""
    if not os.path.exists(json_path):
        raise FileNotFoundError(f"任务配置文件不存在: {json_path}")
    
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='Jira Delivery Lifecycle - 批量创建交付任务',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python create_delivery_tasks.py \\
      --parent SAAS-4902 \\
      --tasks local/delivery_tasks.json \\
      --token your-jira-token \\
      --base-url https://jira.example.com

任务配置文件格式 (delivery_tasks.json):
{
  "development_tasks": [
    {
      "summary": "订单列表页开发",
      "description": "{panel:title=任务描述}\\n# 订单列表页\\n...",
      "type": "Sub-task",
      "priority": "High",
      "estimate": "2h",
      "assignee": "developer1",
      "role": "前端",
      "components": ["frontend"],
      "labels": ["development", "order"]
    },
    {
      "summary": "订单分配接口开发",
      "description": "...",
      "type": "Sub-task",
      "priority": "High",
      "estimate": "3h",
      "role": "后端"
    }
  ],
  "test_tasks": [
    {
      "summary": "订单功能自测",
      "description": "...",
      "type": "Task",
      "priority": "Medium",
      "estimate": "1h",
      "assignee": "developer1",
      "labels": ["self-test"]
    }
  ]
}

role 字段可选值: 前端 | 后端 | 全栈 | 设计 | 测试 | 其他
设置后自动在标题前添加标识，如 "[前端] 订单列表页开发"
        """
    )
    
    parser.add_argument('--parent', required=True, help='父需求编号 (如 SAAS-XXXX)')
    parser.add_argument('--tasks', required=True, help='任务配置JSON文件路径')
    parser.add_argument('--token', required=True, help='Jira Bearer Token (或使用环境变量 JIRA_TOKEN)')
    parser.add_argument('--base-url', required=True, help='Jira服务地址')
    parser.add_argument('--output', '-o', help='输出报告文件路径 (可选)', default=None)
    parser.add_argument('--dry-run', action='store_true', help='仅预览，不实际创建任务')
    
    args = parser.parse_args()
    
    # 从环境变量获取Token（如果未通过参数提供）
    token = args.token if args.token != '${JIRA_TOKEN}' else os.environ.get('JIRA_TOKEN', '')
    if not token:
        print("❌ 错误: 请提供 Jira Token (--token 或环境变量 JIRA_TOKEN)")
        sys.exit(1)
    
    try:
        # 加载任务配置
        print(f"📂 加载任务配置: {args.tasks}")
        tasks_config = load_tasks_from_json(args.tasks)
        print(f"   - 开发任务: {len(tasks_config.get('development_tasks', []))} 个")
        print(f"   - 自测任务: {len(tasks_config.get('test_tasks', []))} 个")
        
        if args.dry_run:
            print("\n🔍 Dry Run模式 - 不创建实际任务")
            print("\n任务预览:")
            for t in tasks_config.get('development_tasks', []):
                role_prefix = f"[{t.get('role', '')}] " if t.get('role') else ''
                print(f"  🔧 {role_prefix}{t.get('summary')} ({t.get('estimate', '?')})")
            for t in tasks_config.get('test_tasks', []):
                role_prefix = f"[{t.get('role', '')}] " if t.get('role') else ''
                print(f"  🧪 {role_prefix}{t.get('summary')} ({t.get('estimate', '?')})")
            return
        
        # 创建Jira客户端
        creator = JiraDeliveryTaskCreator(args.base_url, token)
        
        # 获取父需求信息
        print(f"\n📋 获取父需求信息: {args.parent}")
        parent = creator.get_parent_issue(args.parent)
        print(f"   标题: {parent['fields'].get('summary', '')}")
        print(f"   状态: {parent['fields']['status']['name']}")
        
        # 批量创建任务
        results = creator.batch_create_tasks(args.parent, tasks_config)
        
        # 生成报告（输出到 local/ 目录，git 忽略）
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = args.output or f'local/delivery_report_{args.parent}_{timestamp}.md'
        os.makedirs(os.path.dirname(output_file) or '.', exist_ok=True)
        report = creator.generate_report(args.parent, results, output_file)
        
        # 打印摘要
        success_count = sum(1 for r in results if 'key' in r and 'error' not in r)
        print(f"\n{'='*60}")
        print(f"✅ 完成! 成功创建 {success_count}/{len(results)} 个任务")
        print(f"📄 报告已生成: {output_file}")
        
    except FileNotFoundError as e:
        print(f"❌ 文件错误: {e}")
        sys.exit(1)
    except ValueError as e:
        print(f"❌ 参数错误: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 执行错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
