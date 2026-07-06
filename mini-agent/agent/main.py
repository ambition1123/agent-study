"""
命令行入口 —— 一个可交互的 REPL。

跨轮复用同一个 messages 列表，agent 因此记得整段对话。
负责把过程漂亮地打印出来，并在危险工具执行前向你征求确认。

运行： python -m agent.main
"""

import os
import sys

from dotenv import load_dotenv

load_dotenv()

from . import config, loop, planner, reviewer  # noqa: E402  （必须在 load_dotenv 之后再 import，才能读到 key）

# 终端颜色
DIM, CYAN, YELLOW, GREEN, RED, RESET = (
    "\033[2m", "\033[36m", "\033[33m", "\033[32m", "\033[31m", "\033[0m",
)

# --auto：自动放行所有工具，不再逐个确认（省事但更危险）
AUTO_APPROVE = "--auto" in sys.argv


def approve(name: str, tool_input: dict) -> bool:
    """危险工具的确认回调。使用三层审核系统。"""
    if AUTO_APPROVE:
        return True

    # 低风险工具自动通过（不需要审核）
    if name not in ["write_file", "edit_file", "run_bash", "delegate_task"]:
        return True

    # 高风险工具使用三层审核
    risk = reviewer.ToolValidator.get_risk_level(name, tool_input)

    while True:
        answer = input(f"{YELLOW}  允许吗？[y/N/explain/consequences] {RESET}").strip().lower()

        if answer in ("y", "yes"):
            return True

        elif answer in ("n", "no", ""):
            print(f"{RED}用户拒绝了这次操作。{RESET}")
            return False

        elif answer == "explain":
            explanation = reviewer.explain_tool_choice(name, tool_input, "")
            print(f"\n{CYAN}【为什么选这个工具】{RESET}")
            print(f"  {explanation}")
            print()

        elif answer == "consequences":
            consequences = reviewer.ToolValidator.predict_consequences(name, tool_input)
            print(f"\n{CYAN}【可能的后果】{RESET}")
            print(f"{consequences}\n")

        else:
            print("❌ 无效的选择，请输入 y/N/explain/consequences")


def on_event(kind: str, payload) -> None:
    """把 agent 循环里的各种事件展示给用户。"""
    if kind == "text":
        # 流式输出：每个 chunk 都会调用这个函数，所以不加换行，直接输出
        print(payload, end="", flush=True)
    elif kind == "tool_use":
        name, tool_input = payload
        print(f"\n{CYAN}→ {name}({tool_input}){RESET}")
    elif kind == "tool_result":
        output, is_error = payload
        color = RED if is_error else DIM
        preview = output if len(output) < 800 else output[:800] + " …(截断)"
        print(f"{color}{preview}{RESET}")


def main():
    # 确保沙箱工作目录存在
    os.makedirs(config.WORKSPACE, exist_ok=True)

    print(f"{GREEN}mini-agent{RESET}  模型={config.MODEL}")
    print(f"工作目录（沙箱）：{config.WORKSPACE}")
    print(f"输入任务，或 {DIM}exit{RESET} 退出，{DIM}plan{RESET} 切换规划模式。"
          + (f"  {DIM}(--auto 已开启，工具不再逐个确认){RESET}" if AUTO_APPROVE else ""))

    messages = []  # ← 整个会话共用，这就是 agent 的"记忆"
    use_planning = False  # 默认关闭规划模式

    while True:
        try:
            user_input = input(f"\n{GREEN}你 › {RESET}").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见。")
            break
        if not user_input:
            continue
        if user_input.lower() in ("exit", "quit"):
            break
        if user_input.lower() == "plan":
            use_planning = not use_planning
            status = "启用" if use_planning else "关闭"
            print(f"{CYAN}✓ 规划模式已{status}{RESET}")
            continue

        messages.append({"role": "user", "content": user_input})
        try:
            if use_planning:
                # 规划模式：先生成计划，用户审核，再执行
                _execute_with_planning(user_input, messages, approve, on_event)
            else:
                # 直接执行模式：传统的 tool-use 循环
                loop.run_turn(messages, approve=approve, on_event=on_event, enable_planning=False)
        except KeyboardInterrupt:
            print(f"\n{RED}已中断本轮。{RESET}")
        except Exception as e:
            print(f"{RED}出错：{e}{RESET}")


def _execute_with_planning(user_task: str, messages: list, approve, on_event):
    """带规划的执行流程"""

    print(f"\n{CYAN}分析任务中...{RESET}")

    # 第一步：让 agent 规划任务
    plan_messages = messages.copy()  # 复制消息以便规划
    plan_result = loop.run_turn(plan_messages, approve=approve, on_event=on_event, enable_planning=True)

    if not plan_result.get("has_plan"):
        # 没有生成规划，直接继续原来的流程
        return

    # 第二步：用户审核计划
    plan_data = plan_result["plan_data"]
    plan = planner.ExecutionPlan(plan_data)

    try:
        reviewed_plan = planner.review_plan_interactive(plan, on_event=on_event)
    except KeyboardInterrupt:
        return

    if reviewed_plan is None:
        # 用户要求重新规划，不继续
        print(f"{CYAN}重新分析任务中...{RESET}")
        # 添加反馈给 agent
        messages.append({
            "role": "user",
            "content": "用户认为你的规划需要重新考虑。请重新分析这个任务，提出一个新的分解方案。"
        })
        # 递归调用（会重新规划）
        _execute_with_planning(user_task, messages, approve, on_event)
        return

    # 第三步：执行计划
    print(f"\n{GREEN}【开始执行】{RESET}\n")
    execution_results = planner.execute_plan_step_by_step(
        reviewed_plan, messages, approve, on_event, loop
    )

    # 第四步：显示总结
    summary = planner.reflect_and_summarize(reviewed_plan, execution_results)
    print(summary)


if __name__ == "__main__":
    main()
