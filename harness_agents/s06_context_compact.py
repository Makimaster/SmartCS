#!/usr/bin/env python3
# Harness: compression -- clean memory for infinite sessions.
"""
s06_context_compact.py - Compact（上下文压缩）

解决的核心问题：
  LLM 的上下文窗口是有限的（比如 200k token）。
  当 agent 工作很久后，消息历史会越来越长，最终撑爆上下文窗口。
  怎么让 agent "永远"工作下去？答案是：有策略地遗忘。

解决方案：三层压缩流水线

    每一轮对话都会经过：

    +------------------+
    | 工具调用结果      |
    +------------------+
            |
            v
    [第一层: micro_compact]           （静默执行，每一轮都触发）
      把 3 轮之前的工具结果替换为占位符
      比如 "[Previous: used bash]"
      → 省掉大量旧的命令输出，但保留最近 3 次的完整结果
            |
            v
    [检查: token 数 > 50000?]
       |               |
       否              是
       |               |
       v               v
    继续执行    [第二层: auto_compact]   （自动触发）
                  保存完整对话记录到磁盘
                  让 LLM 生成对话摘要
                  用摘要替换所有历史消息
                  → 相当于"读完一本书，只保留笔记"
                        |
                        v
                [第三层: compact 工具]    （模型主动触发）
                  模型觉得上下文太乱了，自己调用 compact
                  效果和第二层一样，但由模型主动发起

核心思想: "agent 可以有策略地遗忘，从而永远工作下去。"

类比理解：
  第一层 = 你做笔记时，只详细记最近 3 页，之前的只写"参考了 XX"
  第二层 = 笔记本快写满了，把之前所有内容总结成一页摘要，翻开新本子
  第三层 = 你自己觉得笔记太乱了，主动做一次整理
"""

import json
import os
import subprocess
import time
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv(override=True)

if os.getenv("ANTHROPIC_BASE_URL"):
    os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)

WORKDIR = Path.cwd()
client = Anthropic(base_url=os.getenv("ANTHROPIC_BASE_URL"))
MODEL = os.environ["MODEL_ID"]

SYSTEM = f"You are a coding agent at {WORKDIR}. Use tools to solve tasks."

# 当估算 token 数超过这个阈值时，自动触发第二层压缩
THRESHOLD = 50000

# 完整对话记录的保存目录
TRANSCRIPT_DIR = WORKDIR / ".transcripts"

# 第一层压缩时，保留最近几次工具结果的完整内容
KEEP_RECENT = 3


# ============================================================
# 辅助函数：粗略估算 token 数
# ============================================================
def estimate_tokens(messages: list) -> int:
    """
    粗略估算消息历史的 token 数。
    经验法则：平均每 4 个字符约等于 1 个 token。
    不需要精确，只要能判断"是否快超限了"就行。
    """
    return len(str(messages)) // 4


# ============================================================
# 第一层压缩：micro_compact（每轮静默执行）
# ============================================================
def micro_compact(messages: list) -> list:
    """
    把旧的工具执行结果替换为简短的占位符，只保留最近 3 次的完整结果。

    压缩前：
      messages = [
        user: "帮我分析代码",
        assistant: [tool_use: bash "find . -name '*.py'"],
        user: [tool_result: "a.py\nb.py\nc.py\nd.py...（很长的输出）"],  ← 会被压缩
        assistant: [tool_use: bash "wc -l a.py"],
        user: [tool_result: "150 a.py"],                                 ← 会被压缩
        assistant: [tool_use: bash "cat a.py"],
        user: [tool_result: "（a.py 的完整内容）"],                       ← 保留（最近3次之一）
        assistant: [tool_use: bash "cat b.py"],
        user: [tool_result: "（b.py 的完整内容）"],                       ← 保留
        assistant: [tool_use: bash "cat c.py"],
        user: [tool_result: "（c.py 的完整内容）"],                       ← 保留
      ]

    压缩后：
      前两个 tool_result 变成：
        "[Previous: used bash]"
      最近 3 个保持不变。

    为什么这样设计？
      旧的工具输出通常已经"被模型消化了"（模型已经根据输出做了决策），
      不需要保留完整内容，一个占位符足够让模型知道"之前做过什么"。
    """
    # 第一步：收集所有 tool_result 的位置
    # tool_result 存在于 role="user" 的消息中（API 要求 tool_result 以 user 身份发送）
    tool_results = []
    for msg_idx, msg in enumerate(messages):
        if msg["role"] == "user" and isinstance(msg.get("content"), list):
            for part_idx, part in enumerate(msg["content"]):
                # 将result进行压缩
                if isinstance(part, dict) and part.get("type") == "tool_result":
                    tool_results.append((msg_idx, part_idx, part))

    # 如果 tool_result 总数不超过 KEEP_RECENT，不需要压缩
    if len(tool_results) <= KEEP_RECENT:
        return messages

    # 第二步：建立 tool_use_id → tool_name 的映射
    # 目的：压缩后的占位符能显示工具名，比如 "[Previous: used bash]"
    # 需要从 assistant 消息中找到每个 tool_use 的 id 和 name 的对应关系
    tool_name_map = {}
    for msg in messages:
        if msg["role"] == "assistant":
            content = msg.get("content", [])
            if isinstance(content, list):
                for block in content:
                    # block 可能是 SDK 对象（有 .type 属性）
                    if hasattr(block, "type") and block.type == "tool_use":
                        tool_name_map[block.id] = block.name

    # 第三步：压缩旧的 tool_result（保留最近 KEEP_RECENT 个）
    to_clear = tool_results[:-KEEP_RECENT]  # 除了最近3个之外的所有结果
    for _, _, result in to_clear:
        # 只压缩内容超过 100 字符的结果（太短的没必要压缩）
        if isinstance(result.get("content"), str) and len(result["content"]) > 100:
            tool_id = result.get("tool_use_id", "")
            tool_name = tool_name_map.get(tool_id, "unknown")
            # 用占位符替换完整内容
            result["content"] = f"[Previous: used {tool_name}]"

    return messages


# ============================================================
# 第二层压缩：auto_compact（token 超限时自动触发）
# ============================================================
def auto_compact(messages: list) -> list:
    """
    当消息历史太长时，执行完整的上下文压缩：
    1. 把完整对话保存到磁盘（备份，防止信息永久丢失）
    2. 让 LLM 生成对话摘要
    3. 用摘要替换所有历史消息

    压缩前 messages 可能有 50 条消息（占 50000+ token）
    压缩后 messages 只有 2 条消息：摘要 + 确认（可能只占 1000 token）
    """
    # 第一步：保存完整对话记录到磁盘
    # 文件名用时间戳命名，方便事后回溯
    TRANSCRIPT_DIR.mkdir(exist_ok=True)
    transcript_path = TRANSCRIPT_DIR / f"transcript_{int(time.time())}.jsonl"
    with open(transcript_path, "w") as f:
        for msg in messages:
            # 每条消息一行 JSON（jsonl 格式），default=str 处理不可序列化的对象
            f.write(json.dumps(msg, default=str) + "\n")
    print(f"[transcript saved: {transcript_path}]")

    # 第二步：让 LLM 生成对话摘要
    # 把对话历史截断到 80000 字符（防止摘要请求本身就超限）
    conversation_text = json.dumps(messages, default=str)[:80000]
    response = client.messages.create(
        model=MODEL,
        messages=[{"role": "user", "content":
            "Summarize this conversation for continuity. Include: "
            "1) What was accomplished, 2) Current state, 3) Key decisions made. "
            "Be concise but preserve critical details.\n\n" + conversation_text}],
        max_tokens=2000,
    )
    summary = response.content[0].text

    # 第三步：用摘要替换所有消息
    # 注意返回的是一个 user + assistant 的配对（API 要求消息必须交替）
    return [
        {"role": "user", "content": f"[Conversation compressed. Transcript: {transcript_path}]\n\n{summary}"},
        {"role": "assistant", "content": "Understood. I have the context from the summary. Continuing."},
    ]


# ============================================================
# 工具实现（和之前一样的基础工具）
# ============================================================
def safe_path(p: str) -> Path:
    path = (WORKDIR / p).resolve()
    if not path.is_relative_to(WORKDIR):
        raise ValueError(f"Path escapes workspace: {p}")
    return path

def run_bash(command: str) -> str:
    dangerous = ["rm -rf /", "sudo", "shutdown", "reboot", "> /dev/"]
    if any(d in command for d in dangerous):
        return "Error: Dangerous command blocked"
    try:
        r = subprocess.run(command, shell=True, cwd=WORKDIR,
                           capture_output=True, text=True, timeout=120)
        out = (r.stdout + r.stderr).strip()
        return out[:50000] if out else "(no output)"
    except subprocess.TimeoutExpired:
        return "Error: Timeout (120s)"

def run_read(path: str, limit: int = None) -> str:
    try:
        lines = safe_path(path).read_text().splitlines()
        if limit and limit < len(lines):
            lines = lines[:limit] + [f"... ({len(lines) - limit} more)"]
        return "\n".join(lines)[:50000]
    except Exception as e:
        return f"Error: {e}"

def run_write(path: str, content: str) -> str:
    try:
        fp = safe_path(path)
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content)
        return f"Wrote {len(content)} bytes"
    except Exception as e:
        return f"Error: {e}"

def run_edit(path: str, old_text: str, new_text: str) -> str:
    try:
        fp = safe_path(path)
        content = fp.read_text()
        if old_text not in content:
            return f"Error: Text not found in {path}"
        fp.write_text(content.replace(old_text, new_text, 1))
        return f"Edited {path}"
    except Exception as e:
        return f"Error: {e}"


# ============================================================
# 工具路由表：多了一个 compact 工具
# ============================================================
TOOL_HANDLERS = {
    "bash":       lambda **kw: run_bash(kw["command"]),
    "read_file":  lambda **kw: run_read(kw["path"], kw.get("limit")),
    "write_file": lambda **kw: run_write(kw["path"], kw["content"]),
    "edit_file":  lambda **kw: run_edit(kw["path"], kw["old_text"], kw["new_text"]),
    # compact 工具的 handler 只返回一个提示文字
    # 真正的压缩逻辑在 agent_loop 里通过 manual_compact 标志触发
    "compact":    lambda **kw: "Manual compression requested.",
}

# ============================================================
# 工具定义
# ============================================================
TOOLS = [
    {"name": "bash", "description": "Run a shell command.",
     "input_schema": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},
    {"name": "read_file", "description": "Read file contents.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["path"]}},
    {"name": "write_file", "description": "Write content to file.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}},
    {"name": "edit_file", "description": "Replace exact text in file.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}}, "required": ["path", "old_text", "new_text"]}},

    # compact 工具：让模型可以主动触发压缩（第三层）
    # focus 参数让模型告诉压缩器"保留什么重点"（目前代码没用到，留作扩展）
    {"name": "compact", "description": "Trigger manual conversation compression.",
     "input_schema": {"type": "object", "properties": {"focus": {"type": "string", "description": "What to preserve in the summary"}}}},
]


# ============================================================
# Agent 主循环：集成了三层压缩机制
# ============================================================
def agent_loop(messages: list):
    while True:
        # ★ 第一层：每轮调用前都执行 micro_compact
        # 把旧的工具结果替换为占位符，保持上下文精简
        micro_compact(messages)

        # ★ 第二层：如果 token 数超过阈值，自动触发完整压缩
        if estimate_tokens(messages) > THRESHOLD:
            print("[auto_compact triggered]")
            # messages[:] = ... 是"原地替换列表内容"的写法
            # 不能写 messages = auto_compact(messages)，因为那样只是改了局部变量
            # 用 [:] 才能真正修改外部传入的 list 对象
            messages[:] = auto_compact(messages)

        # 调用 LLM
        response = client.messages.create(
            model=MODEL, system=SYSTEM, messages=messages,
            tools=TOOLS, max_tokens=8000,
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            return

        # 执行工具调用
        results = []
        manual_compact = False  # 标记模型是否主动调用了 compact 工具

        for block in response.content:
            if block.type == "tool_use":
                if block.name == "compact":
                    # ★ 第三层：模型主动请求压缩
                    manual_compact = True
                    output = "Compressing..."
                else:
                    handler = TOOL_HANDLERS.get(block.name)
                    try:
                        output = handler(**block.input) if handler else f"Unknown tool: {block.name}"
                    except Exception as e:
                        output = f"Error: {e}"
                print(f"> {block.name}: {str(output)[:200]}")
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(output)})

        messages.append({"role": "user", "content": results})

        # ★ 第三层执行：如果模型调用了 compact，立即执行压缩
        if manual_compact:
            print("[manual compact]")
            messages[:] = auto_compact(messages)


# ============================================================
# 主程序入口
# ============================================================
if __name__ == "__main__":
    history = []
    while True:
        try:
            query = input("\033[36ms06 >> \033[0m")
        except (EOFError, KeyboardInterrupt):
            break
        if query.strip().lower() in ("q", "exit", ""):
            break
        history.append({"role": "user", "content": query})
        agent_loop(history)
        response_content = history[-1]["content"]
        if isinstance(response_content, list):
            for block in response_content:
                if hasattr(block, "text"):
                    print(block.text)
        print()
