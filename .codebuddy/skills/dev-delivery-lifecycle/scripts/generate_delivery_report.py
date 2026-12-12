#!/usr/bin/env python3
"""
Jira Delivery Lifecycle - 交付报告生成器

功能:
1. 收集任务完成情况、质量指标、变更文件等信息
2. 生成标准化的交付报告(Markdown格式)
3. 包含人工自测指引模板
4. 支持命令行交互式填写

用法:
    python generate_delivery_report.py \
        --parent SAAS-XXXX \
        --tasks-json tasks_result.json \
        --cr-report code_review.md \
        --output delivery_report.md

依赖:
    无额外依赖（仅Python标准库）
"""

import argparse
import json
import os
import sys
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Optional


class DeliveryReportGenerator:
    """交付报告生成器"""
    
    def __init__(self, parent_key: str, developer: str = ""):
        self.parent_key = parent_key
        self.developer = developer or os.environ.get('USER', 'Developer')
        self.delivery_date = datetime.now().strftime('%Y-%m-%d')
        self.report_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # 数据容器
        self.tasks: List[Dict[str, Any]] = []
        self.cr_summary: Dict[str, Any] = {}
        self.changed_files: List[Dict[str, str]] = []
        self.risks: List[Dict[str, str]] = []
        self.test_results: Dict[str, Any] = {}
    
    def load_tasks_data(self, tasks_json_path: str):
        """加载任务数据（来自create_delivery_tasks.py的输出）"""
        if not os.path.exists(tasks_json_path):
            print(f"⚠️ 任务数据文件不存在: {tasks_json_path}")
            return
        
        with open(tasks_json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if isinstance(data, list):
            self.tasks = data
        elif isinstance(data, dict):
            self.tasks = data.get('tasks', data.get('results', []))
        
        print(f"✅ 已加载 {len(self.tasks)} 条任务数据")
    
    def load_cr_report(self, cr_report_path: str):
        """加载Code Review报告"""
        if not os.path.exists(cr_report_path):
            print(f"⚠️ Code Review报告不存在: {cr_report_path}")
            return
        
        with open(cr_report_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 简单解析CR报告（假设是Markdown格式）
        self.cr_summary = {
            'raw_content': content,
            'path': cr_report_path
        }
        
        # 尝试提取关键指标
        import re
        critical_match = re.search(r'\[CRITICAL\].*?(\d+)', content)
        major_match = re.search(r'\[MAJOR\].*?(\d+)', content)
        
        if critical_match:
            self.cr_summary['critical'] = int(critical_match.group(1))
        if major_match:
            self.cr_summary['major'] = int(major_match.group(1))
        
        print(f"✅ 已加载Code Review报告")
    
    def add_changed_file(self, path: str, risk_level: str = "normal", description: str = ""):
        """添加变更文件"""
        self.changed_files.append({
            'path': path,
            'risk_level': risk_level,  # high / normal
            'description': description
        })
    
    def add_risk(self, risk_id: str, description: str, impact: str, mitigation: str, status: str = "待观察"):
        """添加风险"""
        self.risks.append({
            'id': risk_id,
            'description': description,
            'impact': impact,
            'mitigation': mitigation,
            'status': status
        })
    
    def set_test_results(self, p0_total: int, p0_passed: int, p1_total: int = 0, p1_passed: int = 0):
        """设置测试结果"""
        self.test_results = {
            'p0': {'total': p0_total, 'passed': p0_passed},
            'p1': {'total': p1_total, 'passed': p1_passed}
        }
    
    def calculate_metrics(self) -> Dict[str, Any]:
        """计算质量指标"""
        total_tasks = len(self.tasks)
        completed_tasks = sum(1 for t in self.tasks if t.get('status') in ['Done', 'Closed', 'done', 'closed'])
        
        critical_issues = self.cr_summary.get('critical', 0)
        major_issues = self.cr_summary.get('major', 0)
        
        p0_total = self.test_results.get('p0', {}).get('total', 0)
        p0_passed = self.test_results.get('p0', {}).get('passed', 0)
        p1_total = self.test_results.get('p1', {}).get('total', 0)
        p1_passed = self.test_results.get('p1', {}).get('passed', 0)
        
        total_tests = p0_total + p1_total
        total_passed = p0_passed + p1_passed
        
        return {
            'task_completion_rate': round(completed_tasks / total_tasks * 100, 1) if total_tasks > 0 else 0,
            'total_tasks': total_tasks,
            'completed_tasks': completed_tasks,
            'critical_issues': critical_issues,
            'major_issues': major_issues,
            'test_pass_rate': round(total_passed / total_tests * 100, 1) if total_tests > 0 else 0,
            'total_tests': total_tests,
            'passed_tests': total_passed,
            'high_risk_files': len([f for f in self.changed_files if f['risk_level'] == 'high'])
        }
    
    def can_deliver(self) -> tuple:
        """判断是否满足交付条件"""
        metrics = self.calculate_metrics()
        issues = []
        
        # 检查准入条件
        if metrics['task_completion_rate'] < 100:
            issues.append(f"任务完成率 {metrics['task_completion_rate']}% < 100%")
        
        if metrics['critical_issues'] > 0:
            issues.append(f"存在 {metrics['critical_issues']} 个CRITICAL问题")
        
        if metrics['major_issues'] >= 5:
            issues.append(f"MAJOR问题数 {metrics['major_issues']} >= 5")
        
        p0_pass_rate = 0
        if self.test_results.get('p0', {}).get('total', 0) > 0:
            p0_total = self.test_results['p0']['total']
            p0_passed = self.test_results['p0']['passed']
            p0_pass_rate = round(p0_passed / p0_total * 100, 1)
            if p0_pass_rate < 100:
                issues.append(f"P0自测通过率 {p0_pass_rate}% < 100%")
        
        return len(issues) == 0, issues
    
    def generate_report(self) -> str:
        """生成交付报告"""
        metrics = self.calculate_metrics()
        can_deliver, block_issues = self.can_deliver()
        
        # 开始构建报告
        lines = []
        lines.append("# 需求交付报告\n")
        
        # 基本信息
        lines.append("## 基本信息\n")
        lines.append(f"- **需求编号**: {self.parent_key}")
        lines.append(f"- **交付日期**: {self.delivery_date}")
        lines.append(f"- **开发者**: @{self.developer}")
        lines.append(f"- **生成时间**: {self.report_time}\n")
        
        # 交付概览
        lines.append("---\n")
        lines.append("## 交付概览\n")
        lines.append("| 指标 | 目标 | 实际 | 状态 |")
        lines.append("|------|------|------|------|")
        
        # 任务完成率
        task_status = "✅" if metrics['task_completion_rate'] >= 100 else "❌"
        lines.append(f"| 任务完成率 | 100% | {metrics['task_completion_rate']}% | {task_status} |")
        
        # CRITICAL问题
        critical_status = "✅" if metrics['critical_issues'] == 0 else "❌"
        lines.append(f"| CRITICAL问题 | 0 | {metrics['critical_issues']} | {critical_status} |")
        
        # MAJOR问题
        major_status = "✅" if metrics['major_issues'] < 5 else "❌"
        lines.append(f"| MAJOR问题 | <5 | {metrics['major_issues']} | {major_status} |")
        
        # 自测通过率
        test_status = "✅" if metrics['test_pass_rate'] >= 90 else "⚠️"
        lines.append(f"| 自测通过率 | >90% | {metrics['test_pass_rate']}% | {test_status} |")
        
        lines.append("")
        
        # 判定结论
        if can_deliver:
            lines.append(f"> ✅ **交付判定: 通过** - 满足所有准入条件\n")
        else:
            lines.append(f"> ❌ **交付判定: 不通过** - 存在阻塞性问题:\n")
            for issue in block_issues:
                lines.append(f"> - {issue}\n")
        lines.append("")
        
        # 任务完成情况
        if self.tasks:
            lines.append("---\n")
            lines.append("## 任务完成情况\n")
            lines.append("| 任务Key | 任务名称 | 预估工时 | 状态 | 备注 |")
            lines.append("|---------|---------|---------|------|------|")
            
            for task in self.tasks:
                key = task.get('key', task.get('id', '-'))
                summary = task.get('summary', task.get('name', '-'))
                estimate = task.get('estimate', task.get('originalEstimate', '-'))
                status = task.get('status', '-')
                remark = task.get('remark', '')
                lines.append(f"| {key} | {summary} | {estimate} | {status} | {remark} |")
            
            lines.append("")
        
        # 变更文件清单
        if self.changed_files:
            lines.append("---\n")
            lines.append("## 变更文件清单\n")
            
            high_risk_files = [f for f in self.changed_files if f['risk_level'] == 'high']
            normal_files = [f for f in self.changed_files if f['risk_level'] != 'high']
            
            if high_risk_files:
                lines.append("### ⚠️ 高风险文件（需人工复核）\n")
                lines.append("| 文件路径 | 变更说明 |")
                lines.append("|---------|---------|")
                for f in high_risk_files:
                    lines.append(f"| `{f['path']}` | {f['description']} |")
                lines.append("")
            
            if normal_files:
                lines.append("### 一般变更文件\n")
                lines.append("| 文件路径 | 变更说明 |")
                lines.append("|---------|---------|")
                for f in normal_files:
                    lines.append(f"| `{f['path']}` | {f['description']} |")
                lines.append("")
        
        # Code Review摘要
        if self.cr_summary:
            lines.append("---\n")
            lines.append("## Code Review摘要\n")
            lines.append(f"- **CRITICAL**: {metrics['critical_issues']} 个")
            lines.append(f"- **MAJOR**: {metrics['major_issues']} 个")
            if self.cr_summary.get('path'):
                lines.append(f"- **详细报告**: [{os.path.basename(self.cr_summary['path'])}]({self.cr_summary['path']})")
            lines.append("")
        
        # 已知风险
        if self.risks:
            lines.append("---\n")
            lines.append("## 已知风险与限制\n")
            lines.append("| RiskID | 风险描述 | 影响范围 | 缓解措施 | 状态 |")
            lines.append("|--------|---------|---------|---------|------|")
            for risk in self.risks:
                lines.append(f"| {risk['id']} | {risk['description']} | {risk['impact']} | {risk['mitigation']} | {risk['status']} |")
            lines.append("")
        
        # 人工自测指引
        lines.append("---\n")
        lines.append("## 人工自测指引\n")
        lines.append("详见下方「人工自测指引」章节\n")
        
        # 生成人工自测指引
        lines.append(self._generate_self_test_guide())
        
        # 结尾
        lines.append("---\n")
        lines.append("*由 jt-delivery-lifecycle 技能自动生成*\n")
        
        return '\n'.join(lines)
    
    def _generate_self_test_guide(self) -> str:
        """生成人工自测指引"""
        lines = []
        lines.append("\n# 人工自测指引\n")
        lines.append(f"**需求**: {self.parent_key}\n")
        lines.append(f"**预计耗时**: 20-30分钟\n")
        
        lines.append("## 测试前准备\n")
        lines.append("- [ ] 测试环境已部署最新代码\n")
        lines.append("- [ ] 测试账号已准备（管理员/普通用户）\n")
        lines.append("- [ ] 测试数据已准备（如需要）\n")
        
        # P0必测场景
        lines.append("\n---\n")
        lines.append("## P0 必测场景（阻塞交付）\n")
        
        # 根据任务生成基础测试场景
        p0_scenarios = [
            ("主流程走通", "进入相关页面，执行核心业务流程", "流程正常完成，无报错"),
            ("数据正确展示", "查看各列表/详情页数据", "数据准确，无undefined"),
            ("表单提交验证", "填写表单并提交（含正常+异常数据）", "正常提交成功，异常有友好提示"),
            ("权限校验验证", "用不同权限账号访问", "权限控制正确"),
        ]
        
        for i, (name, steps, expected) in enumerate(p0_scenarios, 1):
            lines.append(f"\n### 场景{i}: {name}\n")
            lines.append(f"**优先级**: P0 | **预估**: 3分钟\n")
            lines.append("**操作步骤**:\n")
            lines.append(f"1. {steps}\n")
            lines.append(f"\n**预期结果**:\n")
            lines.append(f"- [ ] {expected}\n")
            lines.append(f"\n**实际结果**: ☐ 通过 / ❌ 不通过\n")
        
        # P1重要场景
        lines.append("\n---\n")
        lines.append("## P1 重要场景（强烈建议）\n")
        
        p1_scenarios = [
            ("网络异常处理", "断网状态下操作", "显示友好提示，恢复后可重试"),
            ("空数据处理", "清空数据或模拟空响应", "显示空状态占位图"),
            ("边界值测试", "输入最大/最小长度、特殊字符", "正确处理，不崩溃"),
        ]
        
        for i, (name, steps, expected) in enumerate(p1_scenarios, len(p0_scenarios)+1):
            lines.append(f"\n### 场景{i}: {name}\n")
            lines.append(f"**优先级**: P1 | **预估**: 2分钟\n")
            lines.append(f"**操作步骤**: {steps}\n")
            lines.append(f"\n**预期结果**: {expected}\n")
            lines.append(f"\n**实际结果**: ☐ 通过 / ❌ 不通过\n")
        
        # 结果汇总模板
        lines.append("\n---\n")
        lines.append("## 自测结果汇总\n")
        lines.append("\n| 优先级 | 总用例 | 通过 | 不通过 | 通过率 |")
        lines.append("|--------|--------|------|--------|--------|")
        lines.append("| P0 | 4 | 4 | 0 | 100% |")
        lines.append("| P1 | 3 | 3 | 0 | 100% |")
        lines.append("| **总计** | **7** | **7** | **0** | **100%** |\n")
        
        lines.append("## 发现的问题\n")
        lines.append("\n| # | 问题描述 | 严重程度 | 复现步骤 | 截图 | 状态 |")
        lines.append("|---|---------|---------|---------|------|------|")
        lines.append("|   |         |         |         |      | 待修复 |\n")
        
        lines.append("\n## 自测结论\n")
        lines.append("\n☐ **通过** - 可以交付  ")
        lines.append("☐ **有条件通过** - 存在已知问题但不阻塞交付  ")
        lines.append("☐ **不通过** - 存在阻塞性问题，需修复后重新自测\n")
        lines.append("\n**自测人**: @___________  ")
        lines.append("**日期**: ____-__-__\n")
        
        return '\n'.join(lines)
    
    def save_report(self, output_path: str):
        """保存报告到文件"""
        report = self.generate_report()
        
        Path(output_path).write_text(report, encoding='utf-8')
        
        print(f"✅ 交付报告已保存到: {output_path}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='Jira Delivery Lifecycle - 交付报告生成器',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python generate_delivery_report.py \\
      --parent SAAS-4902 \\
      --tasks-json tasks_result.json \\
      --cr-report code_review.md \\
      --changed-files changed_files.json \\
      --output delivery_report.md

交互模式:
  python generate_delivery_report.py --parent SAAS-4902 --interactive
        """
    )
    
    parser.add_argument('--parent', required=True, help='需求编号 (SAAS-XXXX)')
    parser.add_argument('--developer', '-d', help='开发者姓名', default='')
    parser.add_argument('--tasks-json', help='任务数据JSON文件')
    parser.add_argument('--cr-report', help='Code Review报告文件')
    parser.add_argument('--changed-files', help='变更文件列表JSON')
    parser.add_argument('--output', '-o', help='输出文件路径', 
                       default='delivery_report.md')
    parser.add_argument('--interactive', '-i', action='store_true', help='交互模式')
    
    args = parser.parse_args()
    
    try:
        generator = DeliveryReportGenerator(args.parent, args.developer)
        
        # 加载数据
        if args.tasks_json:
            generator.load_tasks_data(args.tasks_json)
        
        if args.cr_report:
            generator.load_cr_report(args.cr_report)
        
        if args.changed_files and os.path.exists(args.changed_files):
            with open(args.changed_files, 'r', encoding='utf-8') as f:
                files_data = json.load(f)
            if isinstance(files_data, list):
                for file_info in files_data:
                    generator.add_changed_file(
                        file_info.get('path', ''),
                        file_info.get('risk_level', 'normal'),
                        file_info.get('description', '')
                    )
        
        # 交互模式补充信息
        if args.interactive:
            print("\n📝 交互模式 - 补充交付信息\n")
            
            # 添加变更文件
            print("添加变更文件 (输入空行结束):")
            while True:
                path = input("  文件路径: ").strip()
                if not path:
                    break
                risk = input("  风险级别 (high/normal) [normal]: ").strip() or 'normal'
                desc = input("  变更说明: ").strip()
                generator.add_changed_file(path, risk, desc)
            
            # 添加风险
            add_risk = input("\n是否添加风险? (y/n) [n]: ").strip().lower()
            if add_risk == 'y':
                while True:
                    rid = input("  RiskID: ").strip()
                    if not rid:
                        break
                    desc = input("  描述: ").strip()
                    impact = input("  影响: ").strip()
                    mitigation = input("  缓解措施: ").strip()
                    generator.add_risk(rid, desc, impact, mitigation)
            
            # 测试结果
            print("\n测试结果:")
            p0_total = int(input("  P0总用例数 [4]: ") or "4")
            p0_passed = int(input("  P0通过数 [4]: ") or "4")
            p1_total = int(input("  P1总用例数 [3]: ") or "3")
            p1_passed = int(input("  P1通过数 [3]: ") or "3")
            generator.set_test_results(p0_total, p0_passed, p1_total, p1_passed)
        
        # 生成并保存报告
        generator.save_report(args.output)
        
        # 输出判定结果
        can_deliver, issues = generator.can_deliver()
        metrics = generator.calculate_metrics()
        
        print(f"\n{'='*50}")
        print(f"📊 交付统计:")
        print(f"   任务完成率: {metrics['task_completion_rate']}%")
        print(f"   CRITICAL: {metrics['critical_issues']}")
        print(f"   MAJOR: {metrics['major_issues']}")
        print(f"   自测通过率: {metrics['test_pass_rate']}%")
        print(f"   高风险文件: {metrics['high_risk_files']}")
        print(f"\n{'='*50}")
        
        if can_deliver:
            print("✅ 满足交付条件!")
        else:
            print("❌ 不满足交付条件:")
            for issue in issues:
                print(f"   - {issue}")
        
    except Exception as e:
        print(f"❌ 生成失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
