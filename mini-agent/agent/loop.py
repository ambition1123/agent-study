"""
agent 循环核心 —— 整个项目最重要的一个函数。

一次 run_turn 处理"用户说一句话 → agent 反复思考+用工具 → 给出最终答复"的全过程。
内部就是不断地：调模型 → 若要求用工具则执行并回填 → 再调模型 …… 直到模型不再用工具。
"""

import os
import json
from openai import OpenAI

from . import config, tools, reviewer, tool_loader

client = OpenAI(
    api_key=os.environ.get("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com"
)

# 全局工具注册表
_tool_registry = None


def _init_tools():
    """初始化工具注册表，加载所有可用的工具"""
    global _tool_registry

    if _tool_registry is not None:
        return _tool_registry

    _tool_registry = tool_loader.get_registry()

    # 注册核心工具
    try:
        _tool_registry.register_local_tools("core", "agent.tools")
    except Exception:
        pass  # 静默失败

    # 注册天气工具
    try:
        _tool_registry.register_local_tools("weather", "agent.weather_tools")
    except Exception:
        pass  # 静默失败

    # 注册示例工具
    try:
        _tool_registry.register_local_tools("examples", "agent.example_tools")
    except Exception:
        pass  # 静默失败

    return _tool_registry


def _get_all_tools():
    """获取所有已注册的工具"""
    registry = _init_tools()
    all_tools = registry.get_all_tools()
    # 如果注册表为空，回退到原始的核心工具
    if not all_tools:
        return tools.TOOLS
    return all_tools


def _execute_tool(tool_name: str, tool_input: dict):
    """执行工具"""
    registry = _init_tools()
    try:
        return registry.execute_tool(tool_name, tool_input)
    except:
        # 回退到原始工具系统
        return tools.execute(tool_name, tool_input)


def _convert_tools_to_openai_format(anthropic_tools):
    """把 Anthropic 格式的工具定义转换为 OpenAI 格式。"""
    openai_tools = []
    for tool in anthropic_tools:
        openai_tools.append({
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["input_schema"],
            }
        })
    return openai_tools


def run_turn(messages: list, approve, on_event, enable_planning=False) -> dict:
    """
    推进一轮对话，直到 agent 给出不含工具调用的最终回复。

    参数：
      messages : 对话历史（会被就地追加）。跨轮复用同一个 list，agent 就有了"记忆"。
      approve  : 回调 approve(name, tool_input) -> bool，决定某个工具是否放行执行。
      on_event : 回调 on_event(kind, payload)，用于把过程展示给用户（文本 / 工具调用 / 结果）。
      enable_planning : 如果为 True，当调用 create_execution_plan 时返回计划而不是继续执行。

    返回：
      dict: {'has_plan': bool, 'plan_data': dict or None}
    """
    # 获取所有可用的工具
    all_tools = _get_all_tools()
    openai_tools = _convert_tools_to_openai_format(all_tools)

    result = {"has_plan": False, "plan_data": None}

    while True:
        # 1) 调用模型。带上系统提示词、工具定义、完整历史。
        # OpenAI 格式需要把系统提示词作为第一条消息
        api_messages = [{"role": "system", "content": config.SYSTEM_PROMPT}] + messages

        # 使用流式输出：stream=True，边生成边显示
        with client.chat.completions.create(
            model=config.MODEL,
            max_tokens=config.MAX_TOKENS,
            tools=openai_tools,
            messages=api_messages,
            stream=True,  # ← 启用流式输出
        ) as stream:
            # 2) 累积完整回复（包括文本和工具调用）
            full_text = ""
            tool_calls_data = {}
            current_tool_id = None
            current_tool_name = None
            current_tool_args = ""

            for event in stream:
                if event.choices[0].delta.content:
                    # 文本流 → 实时显示
                    chunk = event.choices[0].delta.content
                    full_text += chunk
                    on_event("text", chunk)

                if event.choices[0].delta.tool_calls:
                    # 工具调用信息
                    for tc_delta in event.choices[0].delta.tool_calls:
                        if tc_delta.id:
                            current_tool_id = tc_delta.id
                        if tc_delta.function.name:
                            current_tool_name = tc_delta.function.name
                        if tc_delta.function.arguments:
                            current_tool_args += tc_delta.function.arguments

                        if current_tool_id:
                            tool_calls_data[current_tool_id] = {
                                "id": current_tool_id,
                                "name": current_tool_name,
                                "arguments": current_tool_args,
                            }

            # 3) 构造完整的 assistant 消息存入历史
            assistant_message = {"role": "assistant", "content": full_text if full_text else ""}

            if tool_calls_data:
                assistant_message["tool_calls"] = [
                    {
                        "id": data["id"],
                        "type": "function",
                        "function": {
                            "name": data["name"],
                            "arguments": data["arguments"]
                        }
                    }
                    for data in tool_calls_data.values()
                ]
            messages.append(assistant_message)

            # 4) 如果没有工具调用 → 结束本轮
            if not tool_calls_data:
                return result

            # 5) 处理工具调用
            for tool_id, tool_data in tool_calls_data.items():
                tool_name = tool_data["name"]
                tool_input = json.loads(tool_data["arguments"])

                on_event("tool_use", (tool_name, tool_input))

                # 规划工具的特殊处理
                if enable_planning and tool_name == "create_execution_plan":
                    output, is_error = _execute_tool(tool_name, tool_input)
                    plan_dict = json.loads(output)
                    result["has_plan"] = True
                    result["plan_data"] = plan_dict
                    on_event("tool_result", (output, False))
                    return result

                # 第一层：自动验证工具参数
                is_valid, validation_msg = reviewer.ToolValidator.validate_tool_input(tool_name, tool_input)
                if not is_valid:
                    # 参数不合理，让 agent 重新考虑
                    on_event("tool_result", (validation_msg, True))
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_id,
                        "content": validation_msg + "\n请重新考虑这个工具调用，使用合理的参数。",
                    })
                    continue

                # 权限门控：有副作用的工具先问用户。
                if tool_name in tools.REQUIRES_APPROVAL and not approve(tool_name, tool_input):
                    output, is_error = "用户拒绝了这次操作。", True
                else:
                    output, is_error = _execute_tool(tool_name, tool_input)

                on_event("tool_result", (output, is_error))
                # OpenAI 格式：工具结果作为 role: "tool" 的消息
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_id,
                    "content": output,
                })
