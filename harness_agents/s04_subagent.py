#!/usr/bin/env python3
# Harness: context isolation -- protecting the model's clarity of thought.
"""
s04_subagent.py - Subagents（子代理）

相比 s03，这个版本的核心升级是：引入了"子代理"机制。

问题背景：
  当一个 agent 处理复杂任务时，消息历史会越来越长。
  比如你让它"分析项目结构并重构"，它可能先花 20 轮去探索文件，
  这些探索细节会塞满上下文窗口，导致后续真正要做重构时"记不住"重要信息。

解决方案：
  把"探索"这种子任务交给一个全新的子代理去做。
  子代理有自己独立的、干净的消息历史，做完后只返回一个摘要给父代理。
  父代理的上下文保持干净，不会被子任务的细节污染。

    父代理（Parent）                  子代理（Subagent）
    +------------------+             +------------------+
    | messages=[...]   |             | messages=[]      |  <-- 全新的空历史
    |                  |  派遣任务    |                  |
    | tool: task       | ----------> | while tool_use:  |
    |   prompt="..."   |             |   调用工具       |
    |   description="" |             |   收集结果       |
    |                  |  只返回摘要  |                  |
    |   result = "..." | <---------- | return 最后的文字 |
    +------------------+             +------------------+
              |
    父代理的上下文保持干净。
    子代理的上下文在完成后被丢弃。

核心思想: "进程隔离天然带来上下文隔离。"

类比理解：
  就像公司里老板（父代理）把调研任务交给实习生（子代理），
  实习生自己去查资料、跑数据，最后只交一份报告给老板。
  老板不需要知道实习生中间查了哪些网页、试了哪些方法。
"""

import os
import subprocess
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

# 加载环境变量
load_dotenv(override=True)

# 使用代理时移除官方 token（和之前一样的兼容处理）
if os.getenv("ANTHROPIC_BASE_URL"):
    os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)

WORKDIR = Path.cwd()
client = Anthropic(base_url=os.getenv("ANTHROPIC_BASE_URL"))
MODEL = os.environ["MODEL_ID"]

# 父代理的系统提示词：告诉它可以用 task 工具来派遣子代理
SYSTEM = f"You are a coding agent at {WORKDIR}. Use the task tool to delegate exploration or subtasks."

# 子代理的系统提示词：告诉它完成任务后要总结发现
SUBAGENT_SYSTEM = f"You are a coding subagent at {WORKDIR}. Complete the given task, then summarize your findings."


# ============================================================
# 工具实现（父代理和子代理共用这些基础工具）
# ============================================================

def safe_path(p: str) -> Path:
    """安全路径检查，防止访问工作目录之外的文件"""
    path = (WORKDIR / p).resolve()
    if not path.is_relative_to(WORKDIR):
        raise ValueError(f"Path escapes workspace: {p}")
    return path

def run_bash(command: str) -> str:
    """执行 shell 命令"""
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
    """读取文件"""
    try:
        lines = safe_path(path).read_text().splitlines()
        if limit and limit < len(lines):
            lines = lines[:limit] + [f"... ({len(lines) - limit} more)"]
        return "\n".join(lines)[:50000]
    except Exception as e:
        return f"Error: {e}"

def run_write(path: str, content: str) -> str:
    """写入文件"""
    try:
        fp = safe_path(path)
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content)
        return f"Wrote {len(content)} bytes"
    except Exception as e:
        return f"Error: {e}"

def run_edit(path: str, old_text: str, new_text: str) -> str:
    """精确替换文件中的文本"""
    try:
        fp = safe_path(path)
        content = fp.read_text()
        if old_text not in content:
            return f"Error: Text not found in {path}"
        fp.write_text(content.replace(old_text, new_text, 1))
        return f"Edited {path}"
    except Exception as e:
        return f"Error: {e}"


# 工具路由表
TOOL_HANDLERS = {
    "bash":       lambda **kw: run_bash(kw["command"]),
    "read_file":  lambda **kw: run_read(kw["path"], kw.get("limit")),
    "write_file": lambda **kw: run_write(kw["path"], kw["content"]),
    "edit_file":  lambda **kw: run_edit(kw["path"], kw["old_text"], kw["new_text"]),
}

# ============================================================
# 子代理的工具列表：只有基础工具，没有 task 工具
# ============================================================
# 关键设计：子代理不能再派遣子代理（没有 task 工具）
# 这防止了无限递归：父 → 子 → 孙 → 曾孙... 永远不停
CHILD_TOOLS = [
    {"name": "bash", "description": "Run a shell command.",
     "input_schema": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},
    {"name": "read_file", "description": "Read file contents.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["path"]}},
    {"name": "write_file", "description": "Write content to file.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}},
    {"name": "edit_file", "description": "Replace exact text in file.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}}, "required": ["path", "old_text", "new_text"]}},
]


# ============================================================
# 子代理的执行函数：这是整个文件最核心的部分
# ============================================================
def run_subagent(prompt: str) -> str:
    """
    启动一个子代理来执行任务。

    关键特点：
    1. messages=[] —— 全新的消息历史，不继承父代理的任何上下文
    2. 只有基础工具 —— 不能再派遣子代理（防止递归）
    3. 只返回摘要 —— 子代理的完整对话历史在函数结束后被丢弃

    参数:
        prompt: 父代理派遣的任务描述，比如 "列出项目中所有 Python 文件并统计行数"

    返回:
        子代理最后一轮回复中的文字内容（摘要）
    """
    # 全新的消息历史！这就是"上下文隔离"的关键
    # 子代理只看到这一条任务指令，不知道父代理之前做了什么
    sub_messages = [{"role": "user", "content": prompt}]

    # 安全限制：最多循环 30 轮，防止子代理死循环
    for _ in range(30):
        # 子代理调用 API，使用自己的系统提示词和工具列表
        response = client.messages.create(
            model=MODEL, system=SUBAGENT_SYSTEM, messages=sub_messages,
            tools=CHILD_TOOLS, max_tokens=8000,
        )
        sub_messages.append({"role": "assistant", "content": response.content})

        # 如果子代理没有调用工具，说明它完成了任务，退出循环
        if response.stop_reason != "tool_use":
            break

        # 执行子代理调用的工具，收集结果
        results = []
        for block in response.content:
            if block.type == "tool_use":
                handler = TOOL_HANDLERS.get(block.name)
                output = handler(**block.input) if handler else f"Unknown tool: {block.name}"
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(output)[:50000]})
        sub_messages.append({"role": "user", "content": results})

    # 只提取最后一轮回复中的文字部分作为摘要返回给父代理
    # 子代理中间的所有对话（sub_messages）在这里被丢弃，不会污染父代理的上下文
    return "".join(b.text for b in response.content if hasattr(b, "text")) or "(no summary)"


# ============================================================
# 父代理的工具列表：基础工具 + task 工具（用来派遣子代理）
# ============================================================
# 注意：PARENT_TOOLS = CHILD_TOOLS + [task]
# 父代理比子代理多了一个 task 工具，这就是它能"派遣"子代理的能力
PARENT_TOOLS = CHILD_TOOLS + [
    {
        "name": "task",
        "description": "Spawn a subagent with fresh context. It shares the filesystem but not conversation history.",
        "input_schema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string"},  # 交给子代理的任务描述
                "description": {"type": "string", "description": "Short description of the task"},  # 简短描述（用于日志）
            },
            "required": ["prompt"],
        },
    },
]


# ============================================================
# 父代理的主循环
# ============================================================
def agent_loop(messages: list):
    while True:
        # 父代理调用 API，使用 PARENT_TOOLS（包含 task 工具）
        response = client.messages.create(
            model=MODEL, system=SYSTEM, messages=messages,
            tools=PARENT_TOOLS, max_tokens=8000,
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            return

        results = []
        for block in response.content:
            if block.type == "tool_use":
                # 关键分支：如果模型调用了 task 工具，就启动子代理
                if block.name == "task":
                    desc = block.input.get("description", "subtask")
                    print(f"> task ({desc}): {block.input['prompt'][:80]}")
                    # 启动子代理！子代理会在独立上下文中完成任务，只返回摘要
                    output = run_subagent(block.input["prompt"])
                else:
                    # 普通工具（bash、read_file 等）直接执行
                    handler = TOOL_HANDLERS.get(block.name)
                    output = handler(**block.input) if handler else f"Unknown tool: {block.name}"

                print(f"  {str(output)[:200]}")
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(output)})

        messages.append({"role": "user", "content": results})


# ============================================================
# 主程序入口
# ============================================================
if __name__ == "__main__":
    history = []
    while True:
        try:
            query = input("\033[36ms04 >> \033[0m")
        except (EOFError, KeyboardInterrupt):
            break
        if query.strip().lower() in ("q", "exit", ""):
            break
        history.append({"role": "user", "content": query})
        agent_loop(history)

        # 打印模型最后的文字回复
        response_content = history[-1]["content"]
        if isinstance(response_content, list):
            for block in response_content:
                if hasattr(block, "text"):
                    print(block.text)
        print()
