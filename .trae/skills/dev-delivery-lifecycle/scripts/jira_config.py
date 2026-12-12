"""Jira 配置读取工具

支持多种配置来源（按优先级）：
1. 系统环境变量 JIRA_TOKEN / JIRA_BASE_URL
2. env/.jira.local 文件（个人配置，不提交 Git）
3. env/.env 文件（项目默认配置，不含敏感信息）

注意：使用 .jira.local 而非 .env.local，避免与 Vite 的 envDir 机制冲突。

使用方式：
    from jira_config import get_jira_config
    config = get_jira_config()
    # config.base_url, config.token, config.project_key
"""
import os
from pathlib import Path
from dataclasses import dataclass
from typing import Optional


@dataclass
class JiraConfig:
    """Jira 连接配置"""
    base_url: str
    token: str
    project_key: str = "SAAS"

    @property
    def headers(self) -> dict:
        """返回带认证的请求头"""
        return {
            'Authorization': f'Bearer {self.token}',
            'Accept': 'application/json',
            'Content-Type': 'application/json',
        }


def _parse_env_file(file_path: Path) -> dict:
    """简单解析 .env 文件（不依赖 python-dotenv 库）"""
    if not file_path.exists():
        return {}
    result = {}
    for line in file_path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        # 跳过注释和空行
        if not line or line.startswith('#'):
            continue
        if '=' not in line:
            continue
        key, _, value = line.partition('=')
        result[key.strip()] = value.strip()
    return result


def get_jira_config() -> Optional[JiraConfig]:
    """获取 Jira 配置

    优先级：
    1. 系统环境变量
    2. env/.env.local（个人本地配置）
    3. env/.env（项目默认配置）

    Returns:
        JiraConfig 实例，若未配置 token 则返回 None
    """
    # 定位项目根目录（脚本位于 .agents/skills/jt-delivery-lifecycle/scripts/）
    script_dir = Path(__file__).resolve().parent
    # 向上回溯到项目根：scripts -> jt-delivery-lifecycle -> skills -> .agents -> 项目根
    project_root = script_dir.parents[3]
    env_dir = project_root / 'env'

    # 合并配置：项目默认 < 个人本地 < 系统环境变量
    config = {}
    # 1. 项目默认配置
    config.update(_parse_env_file(env_dir / '.env'))
    # 2. 个人本地配置（优先级更高，使用 .jira.local 避免与 Vite 的 .env.local 冲突）
    config.update(_parse_env_file(env_dir / '.jira.local'))
    # 3. 系统环境变量（最高优先级）
    for key in ('JIRA_BASE_URL', 'JIRA_TOKEN', 'JIRA_PROJECT_KEY'):
        env_val = os.environ.get(key)
        if env_val:
            config[key] = env_val

    token = config.get('JIRA_TOKEN')
    if not token or token == 'your_personal_access_token_here':
        return None

    return JiraConfig(
        base_url=config.get('JIRA_BASE_URL', 'http://192.168.0.69:8080').rstrip('/'),
        token=token,
        project_key=config.get('JIRA_PROJECT_KEY', 'SAAS'),
    )


if __name__ == '__main__':
    cfg = get_jira_config()
    if cfg:
        print(f'✅ Jira 配置加载成功')
        print(f'   Base URL:  {cfg.base_url}')
        print(f'   Token:     {cfg.token[:10]}...{cfg.token[-4:]}')
        print(f'   Project:   {cfg.project_key}')
    else:
        print('❌ 未找到 Jira 配置')
        print('   请创建 env/.jira.local 文件（参考 env/.jira.local.example）')
        print('   或设置环境变量 JIRA_TOKEN')
