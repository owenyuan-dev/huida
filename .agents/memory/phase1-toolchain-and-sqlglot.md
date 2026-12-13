# Phase 1 工具链与 sqlglot 30.40 关键踩坑记录

- **Python 3.12 环境同步**：本机 PATH 残留不兼容 Apple Silicon 的 `/Library/Frameworks/Python.framework/Versions/2.7/bin/python`，且 `src/huida/providers/retry.py` 使用 Python 3.12 PEP 695 泛型语法；同步环境务必使用 `uv sync --python 3.12 --python-preference only-managed`。
- **`sqlglot 30.40` AST 防绕过要点**：
  1. `VERSION()` 在 `sqlglot 30.40` 中解析为 `exp.CurrentVersion`（`sql_name = CURRENT_VERSION`），函数黑名单需同时比对 `sql_name()` / `name` / `key`，并按前缀拦截 `pg_*`、`lo_*`、`dblink*` 及 `*_to_xml*`；
  2. 括号包裹 JOIN（`FROM (orders JOIN products ON ...)`）在 `sqlglot 30.40` 中会将 `Join` 挂在 `exp.Table.args["joins"]` 下而非外层 `exp.Select.args["joins"]`，因此权限注入必须递归展开 `Table.args["joins"]` 并做 Fail-Closed 全表覆盖校验；
  3. 必须禁止 CTE 别名与白名单业务表重名，防止 `WITH orders AS (SELECT * FROM public.orders)` 遮蔽绕过权限过滤。
- **Java 17/21 兼容**：本地 JDK 为 17.0.12 LTS，Docker 镜像为 Temurin 21；`gateway-java/pom.xml` 保持 `<java.version>17</java.version>` 可同时在本地与容器无感编译运行。
