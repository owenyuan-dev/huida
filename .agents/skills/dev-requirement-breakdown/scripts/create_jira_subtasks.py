# -*- coding: utf-8 -*-
"""
Jira 子任务批量创建脚本

用法:
  1. 直接在代码中修改 CONFIG 和 TASKS 后运行
  2. 或通过命令行参数调用

  python create_jira_subtasks.py --jira-url http://192.168.0.69:8080 \
    --token YOUR_TOKEN --parent SAAS-4902 --project SAAS \
    --issuetype-id 10200 --tasks-json tasks.json

tasks.json 格式:
  [
    {
      "summary": "[前端] 任务标题",
      "description": "h3. 需求描述\n...",
      "originalEstimate": "2h"
    },
    ...
  ]
"""

import json
import sys
import argparse
import http.client
from urllib.parse import urlsplit


def _http(jira_url, method, path, token=None, payload=None, timeout=15):
    """按 jira_url 的 scheme/host 显式建连并完成一次请求。

    不经 urllib 通用下载入口，避免动态 URL 被按任意协议/主机打开；
    path 仅为 API 路径（不含主机），主机来自显式配置的 jira_url。
    """
    parts = urlsplit(jira_url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError(f"非法 Jira 地址: {jira_url!r}")
    if parts.scheme == "https":
        conn = http.client.HTTPSConnection(parts.hostname, parts.port or 443, timeout=timeout)
    else:
        conn = http.client.HTTPConnection(parts.hostname, parts.port or 80, timeout=timeout)
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
    try:
        conn.request(method, path, body=payload, headers=headers)
        resp = conn.getresponse()
        return conn, resp, resp.read().decode("utf-8", errors="replace")
    except Exception:
        conn.close()
        raise


def create_subtask(jira_url, token, project_key, parent_key, issuetype_id,
                   summary, description, original_estimate=None):
    """创建单个 Jira 子任务"""
    fields = {
        "project": {"key": project_key},
        "parent": {"key": parent_key},
        "issuetype": {"id": str(issuetype_id)},
        "summary": summary,
        "description": description,
    }

    if original_estimate:
        fields["timetracking"] = {"originalEstimate": original_estimate}

    payload = json.dumps({"fields": fields}, ensure_ascii=False).encode("utf-8")

    try:
        conn, resp, body = _http(jira_url, "POST", "/rest/api/2/issue", token, payload)
        try:
            if resp.status >= 400:
                return False, None, f"HTTP {resp.status}: {body}"
            result = json.loads(body)
            return True, result["key"], None
        finally:
            conn.close()
    except Exception as e:
        return False, None, str(e)


def set_estimate(jira_url, token, issue_key, hours):
    """设置预估工时"""
    payload = json.dumps(
        {"fields": {"timetracking": {"originalEstimate": f"{hours}h"}}},
        ensure_ascii=False
    ).encode("utf-8")

    try:
        conn, resp, body = _http(jira_url, "PUT", f"/rest/api/2/issue/{issue_key}", token, payload)
        try:
            if resp.status >= 400:
                return False, f"HTTP {resp.status}: {body}"
            return True, None
        finally:
            conn.close()
    except Exception as e:
        return False, str(e)


def delete_issue(jira_url, token, issue_key):
    """删除 Issue（用于清理重复创建的任务）"""
    try:
        conn, resp, body = _http(jira_url, "DELETE", f"/rest/api/2/issue/{issue_key}", token)
        try:
            if resp.status >= 400:
                return False, f"HTTP {resp.status}: {body}"
            return True, None
        finally:
            conn.close()
    except Exception as e:
        return False, str(e)


def list_subtasks(jira_url, token, parent_key):
    """查询父任务下的所有子任务"""
    try:
        conn, resp, body = _http(
            jira_url, "GET", f"/rest/api/2/issue/{parent_key}?fields=subtasks", token)
        try:
            if resp.status >= 400:
                return False, None, f"HTTP {resp.status}: {body}"
            data = json.loads(body)
            subs = data.get("fields", {}).get("subtasks", [])
            return True, subs, None
        finally:
            conn.close()
    except Exception as e:
        return False, None, str(e)


def get_project_issue_types(jira_url, token, project_key):
    """查询项目的 Issue 类型列表"""
    try:
        conn, resp, body = _http(jira_url, "GET", f"/rest/api/2/project/{project_key}", token)
        try:
            if resp.status >= 400:
                return False, None, f"HTTP {resp.status}: {body}"
            data = json.loads(body)
            types = data.get("issueTypes", [])
            return True, types, None
        finally:
            conn.close()
    except Exception as e:
        return False, None, str(e)


def main():
    parser = argparse.ArgumentParser(description="批量创建 Jira 子任务")
    parser.add_argument("--jira-url", required=True, help="Jira 服务地址")
    parser.add_argument("--token", required=True, help="Jira Bearer Token")
    parser.add_argument("--parent", required=True, help="父任务 key (如 SAAS-4902)")
    parser.add_argument("--project", required=True, help="项目 key (如 SAAS)")
    parser.add_argument("--issuetype-id", required=True, help="Issue 类型 ID")
    parser.add_argument("--tasks-json", help="任务 JSON 文件路径")
    args = parser.parse_args()

    # 读取任务列表
    if args.tasks_json:
        with open(args.tasks_json, "r", encoding="utf-8") as f:
            tasks = json.load(f)
    else:
        print("请通过 --tasks-json 提供任务列表文件")
        sys.exit(1)

    print(f"开始创建 {len(tasks)} 个子任务到 {args.parent}...\n")

    results = []
    for i, task in enumerate(tasks):
        success, key, error = create_subtask(
            args.jira_url, args.token, args.project, args.parent,
            args.issuetype_id, task["summary"], task["description"],
            task.get("originalEstimate")
        )

        if success:
            results.append(f"  [{i+1}/{len(tasks)}] {key} - {task['summary']}")
        else:
            results.append(f"  [{i+1}/{len(tasks)}] FAILED - {task['summary']} - {error}")

    print("\n".join(results))

    # 验证子任务列表
    print(f"\n验证 {args.parent} 子任务列表:")
    success, subs, error = list_subtasks(args.jira_url, args.token, args.parent)
    if success:
        print(f"  共 {len(subs)} 个子任务:")
        for s in subs:
            print(f"    {s['key']} - {s['fields']['summary']}")
    else:
        print(f"  查询失败: {error}")


if __name__ == "__main__":
    main()
