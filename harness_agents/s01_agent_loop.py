#!/usr/bin/env python3
# Harness: the loop -- the model's first connection to the real world.
"""
s01_agent_loop.py - The Agent Loop（Agent 核心循环）

这是整个系列的第一课，也是最重要的一课。

AI coding agent 的全部秘密就在一个模式里：

    while stop_reason == "tool_use":     # 只要模型还想调用工具
        response = LLM(messages, tools)  # 就继续调用 LLM
        execute tools                    # 执行工具
        append results                   # 把结果加入消息历史

流程图：
    +----------+      +-------+      +---------+
    |   用户   | ---> |  LLM  | ---> |  工具   |
    |  输入    |      |       |      |  执行   |
    +----------+      +---+---+      +----+----+
                          ^               |
                          |   tool_result |
                          +---------------+
                          (循环继续，直到模型决定停止)

这就是核心循环：把工具执行结果反馈给模型，
直到模型决定不再调用工具为止。
后续的生产级 agent 都是在这个循环之上叠加各种策略和控制。
"""

import os
import subprocess  # Python 标准库，用于在代码中执行系统命令（如 ls、git 等）

from anthropic import Anthropic          # Anthropic 官方 SDK
from dotenv import load_dotenv           # 从 .env 文件加载环境变量

# 加载 .env 文件中的配置（API Key、模型名等）
# override=True 表示 .env 中的值会覆盖已有的环境变量
load_dotenv(override=True)

# 如果使用了第三方代理服务（设置了 ANTHROPIC_BASE_URL），
# 就移除官方的 AUTH_TOKEN，因为代理服务不认识它，
# SDK 会优先使用 AUTH_TOKEN 导致认证失败
if os.getenv("ANTHROPIC_BASE_URL"):
    os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)

# 创建 Anthropic 客户端
# 如果设了 BASE_URL 就走代理，否则走官方 API
client = Anthropic(base_url=os.getenv("ANTHROPIC_BASE_URL"))

# 从环境变量读取模型 ID，比如 "claude-sonnet-4-20250514"
MODEL = os.environ["MODEL_ID"]

# 系统提示词：告诉模型它是什么角色、在哪个目录、怎么工作
# "Act, don't explain" = 直接执行，不要解释
SYSTEM = f"You are a coding agent at {os.getcwd()}. Use bash to solve tasks. Act, don't explain."

# 工具定义：告诉模型有哪些工具可用
# 这里只有一个 bash 工具，模型看到这个"说明书"后就知道怎么调用
TOOLS = [{
    "name": "bash",                              # 工具名
    "description": "Run a shell command.",        # 告诉模型这个工具干嘛的
    "input_schema": {                            # 描述工具接受什么参数
        "type": "object",                        # 参数是一个对象（字典）
        "properties": {"command": {"type": "string"}},  # 有一个 command 字段，类型是字符串
        "required": ["command"],                 # command 是必填的
    },
}]


def run_bash(command: str) -> str:
    """
    执行一条 shell 命令并返回输出。

    安全措施：
    1. 危险命令检测（rm -rf /、sudo 等）
    2. 超时限制（120 秒）
    3. 输出长度限制（50000 字符）
    """
    # 拦截危险命令
    dangerous = ["rm -rf /", "sudo", "shutdown", "reboot", "> /dev/"]
    if any(d in command for d in dangerous):
        return "Error: Dangerous command blocked"
    try:
        # subprocess.run 执行命令并等待完成
        # shell=True: 通过 shell 解释命令（支持管道、通配符等）
        # cwd: 在当前工作目录中执行
        # capture_output=True: 捕获标准输出和标准错误
        # text=True: 以文本模式返回（不是字节）
        # timeout=120: 超过 120 秒自动终止
        r = subprocess.run(command, shell=True, cwd=os.getcwd(),
                           capture_output=True, text=True, timeout=120,
                           encoding="utf-8", errors="replace")
        out = (r.stdout + r.stderr).strip()
        # 限制输出长度，防止超长输出撑爆上下文窗口
        return out[:50000] if out else "(no output)"
    except Exception as e:
        return "Error: {}".format(e)


# ============================================================
# 核心模式：一个 while 循环，不断调用工具直到模型决定停止
# ============================================================
def agent_loop(messages: list):
    """
    Agent 的核心循环。

    参数 messages 是完整的对话历史，格式如：
    [
        {"role": "user", "content": "帮我看看当前目录有什么文件"},
        {"role": "assistant", "content": [...]},  # 模型的回复（可能包含工具调用）
        {"role": "user", "content": [...]},        # 工具执行结果
        ...
    ]
    """
    while True:
        # 第一步：把消息历史发给 LLM，获取回复
        response = client.messages.create(
            model=MODEL,       # 使用哪个模型
            system=SYSTEM,     # 系统提示词
            messages=messages,  # 完整的对话历史
            tools=TOOLS,       # 可用的工具列表
            max_tokens=8000,   # 最大输出 token 数
        )

        # 第二步：把模型的回复加入消息历史
        # response.content 是一个列表，可能包含 text 块和 tool_use 块
        messages.append({"role": "assistant", "content": response.content})

        # 第三步：检查模型是否还想调用工具
        # stop_reason == "tool_use" → 模型想调用工具，继续循环
        # stop_reason == "end_turn" → 模型说完了，退出循环
        if response.stop_reason != "tool_use":
            return

        # 第四步：遍历回复中的所有工具调用，逐个执行
        results = []
        for block in response.content:
            if block.type == "tool_use":
                # 打印命令（黄色，\033[33m 是终端颜色代码）
                print(f"\033[33m$ {block.input['command']}\033[0m")
                # 执行命令
                output = run_bash(block.input["command"])
                # 打印输出（只显示前 200 字符）
                print(output[:200])
                # 收集工具结果
                # tool_use_id 必须和模型返回的 block.id 对应，API 用它来匹配请求和结果
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": output})

        # 第五步：把工具结果作为 user 消息加入历史
        # API 要求 tool_result 必须以 user 角色发送
        messages.append({"role": "user", "content": results})
        # 然后回到 while True 的开头，进入下一轮循环


# ============================================================
# 主程序入口：交互式命令行（REPL）
# ============================================================
if __name__ == "__main__":
    history = []  # 完整的消息历史，跨轮次保持上下文

    while True:
        try:
            # 显示蓝色提示符，等待用户输入
            # \033[36m 是青色，\033[0m 是重置颜色
            query = input("\033[36ms01 >> \033[0m")
        except (EOFError, KeyboardInterrupt):
            break  # Ctrl+C 或 Ctrl+D 退出

        # 输入 q、exit 或空行退出
        if query.strip().lower() in ("q", "exit", ""):
            break

        # 把用户输入加入消息历史
        history.append({"role": "user", "content": query})

        # 运行 agent 循环（模型会自动调用工具，直到任务完成）
        agent_loop(history)

        # 打印模型最后的文字回复
        # history[-1] 是最后一条消息（assistant 的回复）
        # 它的 content 可能是 SDK 对象列表，需要遍历找文字块
        response_content = history[-1]["content"]
        if isinstance(response_content, list):
            for block in response_content:
                if hasattr(block, "text"):  # 只打印文字块，跳过 tool_use 块
                    print(block.text)
        print()
