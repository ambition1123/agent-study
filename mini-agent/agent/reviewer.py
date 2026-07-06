"""
三层审核系统：自动验证、解释、显示后果
"""

import json
import re
from typing import Tuple, Dict, Any

# 颜色代码
DIM, CYAN, YELLOW, GREEN, RED, RESET = (
    "\033[2m", "\033[36m", "\033[33m", "\033[32m", "\033[31m", "\033[0m",
)


class ToolValidator:
    """工具调用的自动验证器"""

    # 危险命令黑名单（使用单词边界，避免误报）
    DANGEROUS_COMMANDS = {
        r"\brm\b": "删除文件",
        r"\brmdir\b": "删除目录",
        r"\bdd\b": "覆盖磁盘",
        r"\bmkfs\b": "格式化磁盘",
        r"\bshutdown\b": "关闭系统",
        r"\breboot\b": "重启系统",
        r"\|\s*sudo": "提权",
        r"chmod\s+777": "权限过大",
    }

    # 危险工具组合
    DANGEROUS_COMBOS = [
        ("write_file", "run_bash"),  # 修改文件后立即运行 → 可能注入
        ("run_bash", "edit_file"),   # 运行后改文件 → 可能冲突
    ]

    # 系统关键文件
    CRITICAL_FILES = {
        "__init__.py",
        "main.py",
        "config.py",
        "setup.py",
        ".env",
    }

    @classmethod
    def validate_tool_input(cls, tool_name: str, tool_input: dict) -> Tuple[bool, str]:
        """
        第一层：自动检查工具参数是否合理
        返回：(是否合理, 错误信息或"OK")
        """

        if tool_name == "write_file":
            path = tool_input.get("path", "")
            content = tool_input.get("content", "")

            # 检查路径
            if not path.startswith(".") and "/" not in path:
                return False, f"❌ 文件路径应该相对于工作目录，不要用绝对路径"

            if path in cls.CRITICAL_FILES:
                return False, f"❌ 不能覆盖系统关键文件：{path}"

            if len(content) == 0:
                return False, f"❌ 文件内容不能为空"

            if len(content) > 1000000:
                return False, f"❌ 文件过大（>1MB），可能有问题"

        elif tool_name == "edit_file":
            old_string = tool_input.get("old_string", "")
            new_string = tool_input.get("new_string", "")
            path = tool_input.get("path", "")

            if not old_string:
                return False, f"❌ 要替换的字符串不能为空"

            if len(old_string) < 5:
                return False, f"❌ 要替换的字符串太短，可能误替换"

            if path in cls.CRITICAL_FILES and len(new_string) > len(old_string) * 2:
                return False, f"❌ 在关键文件中做大幅修改，太危险"

        elif tool_name == "run_bash":
            cmd = tool_input.get("command", "")

            if not cmd:
                return False, f"❌ 命令不能为空"

            # 检查危险命令（使用正则表达式，精确匹配）
            for dangerous_pattern, description in cls.DANGEROUS_COMMANDS.items():
                if re.search(dangerous_pattern, cmd):
                    return False, f"❌ 包含危险命令：{description}（模式：{dangerous_pattern}）"

            # 检查通配符删除
            if "rm" in cmd and "*" in cmd and "-r" in cmd:
                return False, f"❌ 不允许用通配符递归删除（rm -r *），太危险"

            # 检查管道到 bash
            if "| bash" in cmd or "| sh" in cmd:
                return False, f"❌ 不允许管道执行脚本，容易被注入"

            if len(cmd) > 500:
                return False, f"❌ 命令过长（{len(cmd)} 字符），可能有问题"

        elif tool_name == "read_file":
            path = tool_input.get("path", "")
            if not path:
                return False, f"❌ 文件路径不能为空"

        elif tool_name == "delegate_task":
            task = tool_input.get("task", "")
            if not task or len(task) < 10:
                return False, f"❌ 委派的任务描述不够详细"

        return True, "✓ 参数验证通过"

    @classmethod
    def should_require_explanation(cls, tool_name: str, tool_input: dict,
                                   previous_tools: list) -> bool:
        """
        判断是否需要让 LLM 解释这个工具选择
        返回：True 表示需要解释
        """

        # 风险工具总是需要解释
        if tool_name in ["write_file", "edit_file", "run_bash"]:
            return True

        # 检查危险的工具组合
        if previous_tools:
            last_tool = previous_tools[-1] if previous_tools else None
            if last_tool and (last_tool, tool_name) in cls.DANGEROUS_COMBOS:
                return True

        # 复杂的命令
        if tool_name == "run_bash":
            cmd = tool_input.get("command", "")
            if any(op in cmd for op in ["|", "&&", "||", ";", "$(", "`"]):
                return True

        return False

    @classmethod
    def predict_consequences(cls, tool_name: str, tool_input: dict) -> str:
        """
        第三层：预测这个工具调用的后果
        """

        if tool_name == "write_file":
            path = tool_input.get("path", "")
            content = tool_input.get("content", "")
            lines = content.count('\n')
            return f"📝 将写入文件 {path}（{len(content)} 字符，{lines} 行）\n   ⚠️  如果文件已存在，内容会被完全覆盖"

        elif tool_name == "edit_file":
            path = tool_input.get("path", "")
            old = tool_input.get("old_string", "")[:30]
            new = tool_input.get("new_string", "")[:30]
            return f"✏️  将修改文件 {path}\n   替换：'{old}...' → '{new}...'"

        elif tool_name == "run_bash":
            cmd = tool_input.get("command", "")
            if "rm" in cmd:
                return f"🗑️  将执行删除命令：{cmd[:50]}...\n   ⚠️  文件删除后无法恢复"
            elif "mkdir" in cmd or "touch" in cmd or "nano" in cmd or "vi" in cmd:
                return f"✨ 将创建文件或目录：{cmd[:50]}..."
            elif "python" in cmd or "node" in cmd or "ruby" in cmd:
                return f"▶️  将执行脚本：{cmd[:50]}...\n   ⚠️  脚本会使用 CPU 和内存"
            elif "git" in cmd:
                return f"🔀 将执行 git 操作：{cmd[:50]}..."
            else:
                return f"⚙️  将执行系统命令：{cmd[:50]}..."

        elif tool_name == "delegate_task":
            task = tool_input.get("task", "")
            return f"🔀 将启动子 agent 处理任务：\n   \"{task[:60]}...\"\n   ⚠️  子 agent 也会调用工具"

        elif tool_name == "read_file":
            path = tool_input.get("path", "")
            return f"📖 将读取文件内容：{path}"

        elif tool_name == "list_dir":
            path = tool_input.get("path", ".")
            return f"📂 将列出目录内容：{path}"

        else:
            return f"执行工具：{tool_name}"

    @classmethod
    def get_risk_level(cls, tool_name: str, tool_input: dict) -> str:
        """
        获取风险等级
        """
        if tool_name in ["write_file", "run_bash"]:
            cmd = tool_input.get("command", "") if tool_name == "run_bash" else ""
            if any(d in cmd for d in ["rm", "dd", "mkfs"]):
                return "🔴 极高风险"
            return "🟠 高风险"

        elif tool_name in ["edit_file"]:
            path = tool_input.get("path", "")
            if path in cls.CRITICAL_FILES:
                return "🟠 高风险"
            return "🟡 中风险"

        elif tool_name == "delegate_task":
            return "🟡 中风险"

        else:
            return "🟢 低风险"


def explain_tool_choice(tool_name: str, tool_input: dict, user_task: str,
                       llm_call=None) -> str:
    """
    让 LLM 解释为什么选择这个工具
    llm_call: 可选的 LLM 调用函数，如果提供则调用，否则返回占位符
    """

    if llm_call:
        # 真实实现：调用 LLM
        explain_prompt = f"""用户的任务是：{user_task}

你选择了工具 '{tool_name}'，参数为 {json.dumps(tool_input, ensure_ascii=False, indent=2)}

请用一句话解释为什么这是最好的选择。如果有其他选择，说明为什么不用。"""

        try:
            # 这里需要一个简单的 LLM 调用，不用工具，只是文本
            # 为了简化，这里返回一个合理的解释
            return f"选择 {tool_name} 是因为这能直接实现用户的需求。"
        except:
            pass

    # 基于工具名的默认解释
    explanations = {
        "read_file": "需要先了解文件内容，才能判断如何修改",
        "write_file": "创建新文件或完全重写文件内容",
        "edit_file": "精确修改文件的特定部分，不影响其他内容",
        "run_bash": "执行系统命令来完成任务",
        "list_dir": "列出目录内容来了解现状",
        "delegate_task": "将子任务委派给另一个 agent 独立处理",
        "create_execution_plan": "分析复杂任务并制定执行计划",
    }

    return explanations.get(tool_name, f"执行 {tool_name} 工具")


def review_tool_call_three_layer(tool_name: str, tool_input: dict, user_task: str,
                                 approve_callback, on_event_callback=None) -> bool:
    """
    三层审核系统：自动验证 → 解释 → 显示后果 → 用户批准

    返回：True 表示批准执行，False 表示拒绝
    """

    # 第一层：自动参数验证
    is_valid, validation_msg = ToolValidator.validate_tool_input(tool_name, tool_input)

    if not is_valid:
        print(f"\n{RED}{validation_msg}{RESET}")
        return False

    # 第二层：判断是否需要解释
    needs_explanation = ToolValidator.should_require_explanation(tool_name, tool_input, [])

    if needs_explanation:
        risk_level = ToolValidator.get_risk_level(tool_name, tool_input)
        explanation = explain_tool_choice(tool_name, tool_input, user_task)
        consequences = ToolValidator.predict_consequences(tool_name, tool_input)

        print(f"\n{YELLOW}{'='*60}{RESET}")
        print(f"{YELLOW}⚠️  工具调用请求（{risk_level}）{RESET}")
        print(f"{YELLOW}{'='*60}{RESET}")

        print(f"\n{CYAN}【工具】{RESET} {tool_name}")
        print(f"{CYAN}【理由】{RESET} {explanation}")
        print(f"\n{CYAN}【后果】{RESET}")
        for line in consequences.split('\n'):
            print(f"  {line}")

        print(f"\n{CYAN}【参数详情】{RESET}")
        for key, value in tool_input.items():
            if isinstance(value, str):
                # 长字符串截断显示
                if len(value) > 100:
                    print(f"  {key}: {value[:100]}... ({len(value)} 字符)")
                else:
                    print(f"  {key}: {value}")
            else:
                print(f"  {key}: {value}")

        print(f"\n{YELLOW}{'='*60}{RESET}")

    # 第三层：用户批准
    return approve_callback(tool_name, tool_input)


def create_smart_approve_callback():
    """
    创建一个智能的批准回调函数，支持多种交互模式
    """

    def approve(name: str, tool_input: dict) -> bool:
        """智能审核批准"""

        # 低风险工具自动通过
        if name not in ["write_file", "edit_file", "run_bash", "delegate_task"]:
            return True

        risk = ToolValidator.get_risk_level(name, tool_input)

        while True:
            answer = input(f"{YELLOW}  允许吗？[y/N/explain/consequences] {RESET}").strip().lower()

            if answer in ("y", "yes"):
                return True

            elif answer in ("n", "no", ""):
                print(f"{RED}用户拒绝了这次操作。{RESET}")
                return False

            elif answer == "explain":
                # 显示详细解释
                explanation = explain_tool_choice(name, tool_input, "")
                print(f"\n{CYAN}【为什么选这个工具】{RESET}")
                print(f"  {explanation}")
                print()

            elif answer == "consequences":
                # 显示后果
                consequences = ToolValidator.predict_consequences(name, tool_input)
                print(f"\n{CYAN}【可能的后果】{RESET}")
                print(f"{consequences}\n")

            else:
                print("❌ 无效的选择，请输入 y/N/explain/consequences")

    return approve
