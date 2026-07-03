# 项目分析

## 1. 项目定位

本项目是一个面向代码仓库的 AI 分析助手。它以 FastAPI 作为后端入口，支持导入 GitHub 仓库或本地仓库，自动生成目录树、技术栈、代码价值地图、符号索引、Markdown 报告，并通过 LangGraph 工作流提供基于仓库证据的问答能力。

当前实现同时覆盖两类使用方式：

- Web UI：`app/static` 提供单页操作界面，适合手动分析、查看结构图、配置模型和监控任务。
- API/MCP：`app/api` 暴露 HTTP 接口，`app/mcp` 暴露 FastMCP 工具，适合被外部系统或智能体调用。

## 2. 技术栈

- Web 后端：FastAPI、Uvicorn。
- 数据建模：Pydantic、SQLModel。
- 数据库：SQLite，默认位置为 `data/app.db`。
- 仓库导入：GitPython、`git clone` 命令、GitHub ZIP fallback。
- 智能体流程：LangGraph。
- 模型调用：OpenAI 兼容 Chat Completions 与 Embeddings。
- RAG 检索：FAISS、NumPy。
- 前端：原生 HTML/CSS/JavaScript 单页应用。
- MCP：FastMCP。

## 3. 目录结构

- `app/main.py`：应用入口，负责创建 FastAPI 实例、注册路由、挂载静态资源、健康检查和异常处理。
- `app/api`：HTTP API 层，将请求转换为服务层调用。
- `app/services`：核心业务层，包含仓库导入、扫描、技术栈检测、代码地图、向量索引、报告、配置、任务和 Trace 服务。
- `app/agent`：LangGraph 智能体节点、状态和路由规则。
- `app/tools`：对服务层的轻量封装，供智能体工具调用。
- `app/mcp`：把仓库分析能力注册为 MCP 工具。
- `app/schemas`：API 请求、响应和分析结果的数据结构。
- `app/storage`：数据库模型、初始化和会话管理。
- `app/static`：Web UI。
- `scripts`：Windows PowerShell 启动、安装、测试和演示脚本。
- `data`：运行时数据、报告、索引、分析产物和被导入仓库，不属于核心源码。

## 4. 核心流程

### 4.1 仓库分析流程

`AnalysisWorkflowService.run()` 是完整分析流程的主线，节点顺序如下：

1. `repo_prepare`：导入 GitHub 或本地仓库，并写入仓库记录。
2. `scan_tree`：生成过滤后的目录树、核心目录和架构线索。
3. `detect_tech`：根据依赖文件、配置文件和源码导入识别技术栈。
4. `build_code_map`：解析源码，提取文件职责、类、函数、方法和符号。
5. `persist_symbols`：保存可搜索符号索引。
6. `optional_vector_index`：在 Embedding 配置可用时构建 FAISS 向量索引。
7. `generate_report_summary`：生成 Markdown 分析报告。
8. `write_manifest`：写入产物清单和本次工作流运行记录。

该流程会把主要产物写入 `data/artifacts/{repo_id}`，报告写入 `data/reports/{repo_id}`。

### 4.2 问答流程

`app/agent` 中的 LangGraph 流程负责仓库问答：

1. `planner_node`：根据问题识别任务类型。
2. `router_node`：选择需要调用的工具。
3. `tool_executor_node`：读取技术栈、README、配置文件、搜索结果、RAG 召回或报告片段。
4. `reflector_node`：判断证据是否足够。
5. `answer_node`：如果配置了 LLM，则基于工具结果生成回答；否则返回确定性的本地分析结果。

这条链路的关键设计是“不在没有证据时让 LLM 猜测”，能降低幻觉风险。

## 5. 设计优点

- 分层清晰：API、服务、智能体、工具、存储、前端职责基本独立。
- 基础能力可离线运行：目录扫描、技术栈检测、代码地图和报告不强依赖 LLM。
- 产物持久化明确：目录树、技术栈、代码地图、符号、向量索引和运行记录都有独立 JSON 文件。
- 路径安全意识较强：文件读取和 ZIP 解压都有仓库边界校验。
- 降级策略友好：未配置 LLM 或 Embedding 时仍能提供静态分析能力。
- 可观测性较好：有后台任务状态、节点耗时、LLM Trace 和运行记录。

## 6. 主要风险

- `data/` 目录运行产物很多，容易混入源码统计、搜索和备份。建议保持 `.gitignore` 覆盖运行数据。
- 前端仍是单个较大的 `app/static/app.js`，长期维护时会变难。后续可按 Overview、Structure、CodeMap、Config、Monitor 拆分。
- `JobService` 使用内存字典保存任务状态，服务重启后正在运行或已完成任务的即时状态会丢失。数据库里已有工作流记录，但任务队列状态还不是持久化队列。
- RAG 索引依赖 FAISS 和 Embedding 配置，部署环境不完整时相关能力会降级。
- 技术栈识别和代码地图主要基于规则和 AST，优点是稳定可控，缺点是对复杂框架约定、动态导入和大型多语言仓库的理解有限。

## 7. 改进建议

- 为 `app/static/app.js` 做模块化拆分，降低单文件复杂度。
- 为后台任务引入持久化队列或至少在启动时恢复最近运行记录。
- 为服务层增加更细粒度单元测试，尤其是 ZIP 解压安全、repo_id 生成、代码地图解析、技术栈识别和配置写入。
- 对 `data/` 运行目录增加清理脚本或保留策略，避免长期使用后体积膨胀。
- 在报告中加入“证据来源”字段，把每个结论映射到文件、行号或产物路径。

## 8. 本次注释覆盖

本次已为 `app` 下 Python 源码补充中文模块、类、函数 docstring，并为前端 HTML、CSS、JavaScript 增加中文文件级、区域级和函数级注释。注释目标是解释模块职责、核心流程和交互意图，不改变运行逻辑。
