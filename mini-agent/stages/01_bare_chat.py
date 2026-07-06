"""
阶段 1：裸调用 —— 最简单的一次对话
======================================

这一步没有 agent，没有工具，没有循环。只是：
  把消息发给模型 → 拿到回复 → 打印。

理解这一步是理解 agent 的前提：agent 本质上就是把这次调用放进一个循环里，
并在中间插入"工具执行"。

运行： python stages/01_bare_chat.py "帮我用 Python 写个快排"
"""

import sys
import anthropic
from dotenv import load_dotenv

load_dotenv()  # 从 .env 读取 ANTHROPIC_API_KEY

# 客户端会自动从环境变量读取 ANTHROPIC_API_KEY
client = anthropic.Anthropic()


def main():
    # 用户输入（命令行参数，或用默认问题）
    user_input = " ".join(sys.argv[1:]) or "用一句话解释什么是 agent"

    # 核心：一次 messages.create 调用
    # - model:     用哪个模型
    # - max_tokens: 回复最多多少 token（防止无限生成）
    # - messages:  对话历史，这里只有一条 user 消息
    response = client.messages.create(
        model="claude-opus-4-8",
        max_tokens=2048,
        messages=[
            {"role": "user", "content": user_input},
        ],
    )

    # response.content 是一个「内容块」列表，不是一个字符串。
    # 纯文本回复里通常只有一个 type=="text" 的块。
    for block in response.content:
        if block.type == "text":
            print(block.text)

    # stop_reason 告诉你模型为什么停下来：
    #   "end_turn"  —— 正常说完了
    #   "max_tokens" —— 撞到 max_tokens 上限被截断了
    print(f"\n[stop_reason={response.stop_reason}, "
          f"tokens: in={response.usage.input_tokens} out={response.usage.output_tokens}]")


if __name__ == "__main__":
    main()
