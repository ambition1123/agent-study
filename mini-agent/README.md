# mini-agent

从零手写一个 agent，用来学习 agent 开发是怎么回事。**不套 LangChain 之类的框架**——因为 agent 的本质其实很简单，框架反而把关键机制藏起来了。

## agent 的本质

一个 agent 就是把「一次 LLM 调用」放进一个循环里，中间插入「工具执行」：

```
1. 把 [系统提示 + 工具定义 + 对话历史] 发给模型
2. 模型要么直接回答，要么要求调用某个工具（stop_reason == "tool_use"）
3. 若要求调用工具 → 本地执行 → 把结果塞回对话 → 回到第 1 步
4. 若直接回答 → 结束
```

就这么点东西。本仓库把它拆成三个递进的、可运行的例子。

## 准备

```bash
pip install -r requirements.txt
cp .env.example .env          # 然后在 .env 里填入你的 ANTHROPIC_API_KEY
```

Key 从 https://console.anthropic.com 获取。默认模型是 `claude-opus-4-8`，可在 `.env` 里用 `AGENT_MODEL` 改成别的（如 `claude-sonnet-5`）。

## 三个阶段（建议按顺序读代码 + 运行）

### 阶段 1 — 裸调用
一次对话，没有循环没有工具。理解"消息进、回复出"这个最小单元。
```bash
python stages/01_bare_chat.py "用一句话解释什么是 agent"
```

### 阶段 2 — 加工具 + 循环
给模型一个计算器工具，让它学会"要求调用工具"。这是**聊天和 agent 的分界线**。代码里详细注释了 `tool_use` / `tool_result` 的一来一回。
```bash
python stages/02_tool_loop.py "半径 7.5 的圆面积是多少？取 pi=3.14159"
```

### 阶段 3 — 迷你编码 agent（`agent/` 目录）
一个可交互的 mini 版 Claude Code：能读文件、写文件、列目录、跑命令，有对话记忆，危险操作前会向你确认。
```bash
python -m agent.main            # 逐个确认工具（安全）
python -m agent.main --auto     # 自动放行工具（省事但更危险）
```
试试对它说：`在 workspace 里写一个 Python 快排并跑一下测试`。

## 代码结构

```
stages/
  01_bare_chat.py     裸调用：一次 messages.create
  02_tool_loop.py     agent 循环 + 一个计算器工具（自包含单文件）
agent/                完整的迷你编码 agent
  config.py           模型、上限、系统提示词、沙箱工作目录
  tools.py            工具的 schema（给模型看）+ 本地实现（我们执行）
  loop.py             ★ agent 循环核心，整个项目最该读的一个文件
  main.py             命令行 REPL + 工具确认 + 输出美化
```

## 几个关键概念（读代码时留意）

- **内容块（content blocks）**：模型的回复不是一个字符串，而是一个块列表，可能包含 `text` 块和 `tool_use` 块。把整个 `response.content` 原样存回历史，是循环能继续的前提。
- **stop_reason**：模型为什么停下。`"tool_use"` = 要用工具（继续循环）；`"end_turn"` = 说完了（结束）；`"max_tokens"` = 被上限截断。
- **tool_result 要配对 id**：每个工具结果必须带上对应 `tool_use` 的 `id`，模型才知道这是哪次调用的结果。
- **记忆 = 复用同一个 messages 列表**：API 本身是无状态的，"记忆"就是每次把完整历史再发一遍。
- **权限门控**：`write_file` / `run_bash` 这类有副作用的工具在执行前交给人确认——这是 agent 安全的核心手段。

## 沙箱

`agent/` 的所有文件操作都被限制在 `workspace/` 目录内（`config.py` 里的 `WORKSPACE`），`tools.py` 里的 `_safe_path` 会拦截任何试图跑出沙箱的路径。`run_bash` 也在这个目录下执行。

## 想继续练手？（留给你自己扩展）

- 加一个 `edit_file` 工具（字符串替换，而不是整文件覆盖），体会"专用工具"比"通用 bash"好在哪。
- 打开流式输出（`client.messages.stream`），边生成边显示。
- 打开自适应思考（`thinking={"type": "adaptive"}`），观察模型的推理过程。
- 加子 agent：让主 agent 能把一个子任务派给另一个 agent。
- 接入 MCP，用别人写好的工具服务器。
```
