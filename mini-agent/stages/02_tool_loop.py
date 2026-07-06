"""
阶段 2：加一个工具 + agent 循环
======================================

这是"agent"和"聊天"的分界线。核心变化：
  1. 我们给模型定义了一个工具（calculator）
  2. 模型可以「要求调用工具」而不是直接回答
  3. 我们本地执行工具，把结果塞回对话，再问一次 —— 这就是循环

对话流是这样的：
  user:      "123456 * 789 等于多少？"
  assistant: [tool_use] 我要调用 calculator(expression="123456*789")   ← stop_reason="tool_use"
  user:      [tool_result] 97406784                                    ← 我们本地算完塞回去
  assistant: "结果是 97406784。"                                        ← stop_reason="end_turn"，循环结束

运行： python stages/02_tool_loop.py "一个圆半径 7.5，面积是多少？"
"""

import sys
import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()

# --- 1. 工具定义 ---------------------------------------------------------
# 这就是告诉模型"你有哪些工具、每个工具接收什么参数"。
# input_schema 是标准 JSON Schema。描述写得越清楚，模型用得越准。
TOOLS = [
    {
        "name": "calculator",
        "description": "计算一个数学表达式的值。当你需要做精确算术时使用，不要自己心算。",
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "一个合法的 Python 数学表达式，例如 '3.14 * 7.5 ** 2'",
                }
            },
            "required": ["expression"],
        },
    }
]


# --- 2. 工具的本地实现 ---------------------------------------------------
def run_calculator(expression: str) -> str:
    """真正执行计算。注意：eval 有安全风险，这里仅作教学演示。"""
    # 只允许数学相关的内置名字，稍微收一下口
    allowed = {"__builtins__": {}}
    result = eval(expression, allowed, {})  # noqa: S307 教学用途
    return str(result)


# --- 3. agent 循环 -------------------------------------------------------
def main():
    user_input = " ".join(sys.argv[1:]) or "半径 7.5 的圆面积是多少？取 pi=3.14159"

    # messages 是可变的对话历史，循环里会不断往里 append
    messages = [{"role": "user", "content": user_input}]

    while True:
        response = client.messages.create(
            model="claude-opus-4-8",
            max_tokens=2048,
            tools=TOOLS,          # ← 把工具定义带上
            messages=messages,
        )

        # 关键一步：把模型这一轮的完整回复原样存进历史。
        # 这里必须存 response.content（内容块列表），而不是只存文本，
        # 否则下一轮模型看不到自己刚才发起的 tool_use，会报错。
        messages.append({"role": "assistant", "content": response.content})

        # 如果模型没有要求调用工具，说明它已经给出最终答案，跳出循环
        if response.stop_reason != "tool_use":
            for block in response.content:
                if block.type == "text":
                    print(block.text)
            break

        # 否则：执行它要求的每一个工具，收集结果
        tool_results = []
        for block in response.content:
            if block.type == "text":
                # 模型有时会在调用工具前先说一句话
                print(f"[模型] {block.text}")
            elif block.type == "tool_use":
                print(f"[调用工具] {block.name}({block.input})")
                try:
                    output = run_calculator(**block.input)
                    is_error = False
                except Exception as e:  # 工具失败也要如实回报，模型会尝试补救
                    output = f"错误：{e}"
                    is_error = True
                print(f"[工具结果] {output}")

                # tool_result 必须带上对应 tool_use 的 id
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": output,
                    "is_error": is_error,
                })

        # 把所有工具结果作为一条 user 消息塞回去，进入下一轮循环
        messages.append({"role": "user", "content": tool_results})


if __name__ == "__main__":
    main()
