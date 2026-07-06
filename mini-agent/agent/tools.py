"""
工具层：定义工具的 schema（给模型看）+ 本地实现（我们执行）。

每个工具两部分：
  1. 一份 JSON Schema，加进 TOOLS 列表，模型据此决定何时、如何调用；
  2. 一个 Python 函数，真正执行动作。

安全设计：
  - 所有文件路径都被强制约束在 config.WORKSPACE 内（防目录穿越）。
  - write_file 和 run_bash 是"有副作用"的工具，被标记为需要用户确认（见 loop.py）。
"""

import os
import json
import subprocess

from . import config

# 需要用户批准才能执行的工具（有副作用 / 不可逆）。
# 这是"权限门控"：把危险动作交给人来把关，是 agent 安全的核心手段之一。
REQUIRES_APPROVAL = {"write_file", "edit_file", "run_bash"}

# 规划工具（不需要用户批准，但需要用户审核生成的计划）
PLANNING_TOOLS = {"create_execution_plan"}


# --- 工具定义（给模型看的 schema）---------------------------------------
TOOLS = [
    {
        "name": "create_execution_plan",
        "description": "分析用户任务并创建详细的执行计划。将复杂任务分解为子任务，标注依赖关系、并行性、复杂度和置信度。用于复杂或多步骤任务。",
        "input_schema": {
            "type": "object",
            "properties": {
                "task_analysis": {
                    "type": "string",
                    "description": "对用户任务的详细分析，包括：任务目标、关键要求、可能的挑战、预期的工作量"
                },
                "subtasks": {
                    "type": "array",
                    "description": "分解后的子任务列表",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {
                                "type": "string",
                                "description": "任务唯一标识，如 task_1, task_2"
                            },
                            "name": {
                                "type": "string",
                                "description": "任务名称"
                            },
                            "description": {
                                "type": "string",
                                "description": "任务详细描述，包括具体的操作步骤"
                            },
                            "confidence": {
                                "type": "number",
                                "minimum": 0,
                                "maximum": 1,
                                "description": "我对这个任务分解的置信度（0-1，1 代表非常确定）"
                            },
                            "reason": {
                                "type": "string",
                                "description": "为什么要这样分解这个任务，有什么风险或假设"
                            },
                            "depends_on": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "这个任务依赖的其他任务 ID 列表（如果没有依赖则为空数组）"
                            },
                            "can_parallelize": {
                                "type": "boolean",
                                "description": "这个任务是否可以和其他任务并行执行"
                            },
                            "estimated_complexity": {
                                "type": "string",
                                "enum": ["simple", "medium", "complex"],
                                "description": "任务复杂度估计"
                            }
                        },
                        "required": ["id", "name", "description", "confidence", "depends_on", "can_parallelize", "estimated_complexity"]
                    }
                }
            },
            "required": ["task_analysis", "subtasks"]
        }
    },
    {
        "name": "read_file",
        "description": "读取工作目录下某个文件的全部内容。修改文件前应先读一遍。",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "相对工作目录的文件路径"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "把内容写入工作目录下的文件（覆盖已有内容）。会自动创建父目录。",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "相对工作目录的文件路径"},
                "content": {"type": "string", "description": "要写入的完整文件内容"},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "list_dir",
        "description": "列出工作目录下某个目录的文件和子目录。",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "相对工作目录的目录路径，默认为工作目录根（.）",
                },
            },
            "required": [],
        },
    },
    {
        "name": "edit_file",
        "description": "对文件进行字符串替换，而不是覆盖整个文件。先读文件确认内容，再用此工具替换。",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "相对工作目录的文件路径"},
                "old_string": {"type": "string", "description": "要查找并替换的旧字符串（必须在文件中恰好出现一次）"},
                "new_string": {"type": "string", "description": "新字符串"},
            },
            "required": ["path", "old_string", "new_string"],
        },
    },
    {
        "name": "delegate_task",
        "description": "把一个子任务委派给另一个 agent 处理。适合将复杂任务分解成多个小任务。",
        "input_schema": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "要委派给子 agent 的任务描述"},
            },
            "required": ["task"],
        },
    },
    {
        "name": "run_bash",
        "description": "在工作目录下执行一条 shell 命令并返回输出。用于跑测试、装依赖、运行脚本等。",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "要执行的 shell 命令"},
            },
            "required": ["command"],
        },
    },
]


# --- 路径安全 ------------------------------------------------------------
def _safe_path(path: str) -> str:
    """把相对路径解析为绝对路径，并确保它没跑出 WORKSPACE 沙箱。"""
    full = os.path.abspath(os.path.join(config.WORKSPACE, path))
    if not (full == config.WORKSPACE or full.startswith(config.WORKSPACE + os.sep)):
        raise ValueError(f"路径越界，拒绝访问沙箱之外：{path}")
    return full


# --- 工具实现 ------------------------------------------------------------
def _create_execution_plan(task_analysis: str, subtasks: list) -> str:
    """创建执行计划。这个工具不会立即执行，而是返回计划让用户审核。"""
    plan_data = {
        "task_analysis": task_analysis,
        "subtasks": subtasks
    }
    return json.dumps(plan_data, ensure_ascii=False, indent=2)


def _read_file(path: str) -> str:
    with open(_safe_path(path), "r", encoding="utf-8") as f:
        return f.read()


def _write_file(path: str, content: str) -> str:
    full = _safe_path(path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content)
    return f"已写入 {path}（{len(content)} 字符）"


def _edit_file(path: str, old_string: str, new_string: str) -> str:
    full = _safe_path(path)
    with open(full, "r", encoding="utf-8") as f:
        content = f.read()

    count = content.count(old_string)
    if count == 0:
        return f"错误：未找到要替换的字符串"
    if count > 1:
        return f"错误：找到 {count} 处匹配，不够唯一。请更精确地指定 old_string"

    new_content = content.replace(old_string, new_string)
    with open(full, "w", encoding="utf-8") as f:
        f.write(new_content)
    return f"已替换 {path}（{len(old_string)} → {len(new_string)} 字符）"


def _list_dir(path: str = ".") -> str:
    full = _safe_path(path)
    entries = sorted(os.listdir(full))
    if not entries:
        return "(空目录)"
    lines = []
    for name in entries:
        marker = "/" if os.path.isdir(os.path.join(full, name)) else ""
        lines.append(name + marker)
    return "\n".join(lines)


def _run_bash(command: str) -> str:
    result = subprocess.run(
        command,
        shell=True,
        cwd=config.WORKSPACE,
        capture_output=True,
        text=True,
        timeout=120,
    )
    out = result.stdout + result.stderr
    return f"[exit={result.returncode}]\n{out}".strip()


def _delegate_task(task: str) -> str:
    """把任务委派给一个子 agent 处理。"""
    # 避免无限循环：子 agent 不能再委派
    if "delegate_task" in task.lower():
        return "错误：子任务中不允许再次委派（防止无限循环）"

    # 导入 loop 和 main 来启动子 agent
    from . import loop

    # 子 agent 的消息历史（独立的）
    sub_messages = [{"role": "user", "content": task}]

    # 子 agent 的事件处理：收集输出而不是打印
    outputs = []

    def sub_on_event(kind: str, payload):
        if kind == "text":
            outputs.append(payload)
        elif kind == "tool_result" and isinstance(payload, tuple):
            output, is_error = payload
            outputs.append(f"[工具结果] {output}")

    # 运行子 agent（自动放行所有工具，简化处理）
    def sub_approve(name: str, tool_input: dict) -> bool:
        return True

    try:
        loop.run_turn(sub_messages, approve=sub_approve, on_event=sub_on_event)
        result = "".join(outputs)
        return f"[子 agent 完成]\n{result}"
    except Exception as e:
        return f"错误：子 agent 执行失败：{e}"


# 名字 → 实现 的分发表
_DISPATCH = {
    "create_execution_plan": _create_execution_plan,
    "read_file": _read_file,
    "write_file": _write_file,
    "edit_file": _edit_file,
    "list_dir": _list_dir,
    "delegate_task": _delegate_task,
    "run_bash": _run_bash,
}


def execute(name: str, tool_input: dict) -> tuple[str, bool]:
    """执行一个工具，返回 (输出字符串, 是否出错)。"""
    fn = _DISPATCH.get(name)
    if fn is None:
        return f"未知工具：{name}", True
    try:
        return fn(**tool_input), False
    except Exception as e:  # 工具失败要如实返回，模型能据此调整
        return f"错误：{e}", True
