#!/usr/bin/env python3
# Harness: planning -- keeping the model on course without scripting the route.
"""
s03_todo_write.py - TodoWrite

相比 s01 只有 bash 工具，这个版本增加了：
1. 多个工具（bash、read_file、write_file、edit_file、todo）
2. TodoManager —— 让模型自己管理任务进度
3. "催促机制" —— 如果模型连续 3 轮没更新 todo，自动注入提醒

整体流程图：

    +----------+      +-------+      +---------+
    |   User   | ---> |  LLM  | ---> | Tools   |
    |  prompt  |      |       |      | + todo  |
    +----------+      +---+---+      +----+----+
                          ^               |
                          |   tool_result |
                          +---------------+
                                |
                    +-----------+-----------+
                    | TodoManager state     |
                    | [ ] task A            |  <-- 待办
                    | [>] task B <- doing   |  <-- 正在做
                    | [x] task C            |  <-- 已完成
                    +-----------------------+
                                |
                    if rounds_since_todo >= 3:
                      inject <reminder>        <-- 催促模型更新进度

核心思想: "模型自己跟踪进度，我（用户）也能看到它在做什么。"
"""

import os
import subprocess
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

# 加载 .env 文件中的环境变量（API Key、模型名等）
load_dotenv(override=True)

# 如果使用了第三方代理（ANTHROPIC_BASE_URL），就移除官方的 AUTH_TOKEN
# 因为代理服务不认识这个 token，会导致认证失败
if os.getenv("ANTHROPIC_BASE_URL"):
    os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)

# 工作目录：所有文件操作都限制在这个目录内，防止越权访问
WORKDIR = Path.cwd()

# 创建 Anthropic 客户端（如果设了 BASE_URL 就走代理，否则走官方）
client = Anthropic(base_url=os.getenv("ANTHROPIC_BASE_URL"))

# 从环境变量读取模型 ID，比如 "claude-sonnet-4-20250514"
MODEL = os.environ["MODEL_ID"]

# 系统提示词：告诉模型它是一个编程 agent，要用 todo 工具来规划多步骤任务
SYSTEM = f"""You are a coding agent at {WORKDIR}.
Use the todo tool to plan multi-step tasks. Mark in_progress before starting, completed when done.
Prefer tools over prose."""


# ============================================================
# TodoManager: 让模型自己管理一个任务列表
# ============================================================
# 这不是给人用的 todo app，而是给 AI 模型用的"进度跟踪器"
# 模型通过调用 todo 工具来更新任务状态，用户可以看到模型的计划和进度
class TodoManager:
    def __init__(self):
        self.items = []  # 存储所有任务

    def update(self, items: list) -> str:
        """
        模型每次调用 todo 工具时，会传入完整的任务列表来替换旧列表。

        参数 items 示例：
        [
            {"id": "1", "text": "读取配置文件", "status": "completed"},
            {"id": "2", "text": "修改数据库连接", "status": "in_progress"},
            {"id": "3", "text": "运行测试", "status": "pending"},
        ]
        """
        # 限制最多 20 个任务，防止模型乱来
        if len(items) > 20:
            raise ValueError("Max 20 todos allowed")

        validated = []
        in_progress_count = 0

        for i, item in enumerate(items):
            text = str(item.get("text", "")).strip()
            status = str(item.get("status", "pending")).lower()
            item_id = str(item.get("id", str(i + 1)))

            # 校验：任务描述不能为空
            if not text:
                raise ValueError(f"Item {item_id}: text required")

            # 校验：状态只能是这三种
            if status not in ("pending", "in_progress", "completed"):
                raise ValueError(f"Item {item_id}: invalid status '{status}'")

            if status == "in_progress":
                in_progress_count += 1

            validated.append({"id": item_id, "text": text, "status": status})

        # 同一时间只能有一个任务处于"进行中"，强制模型专注
        if in_progress_count > 1:
            raise ValueError("Only one task can be in_progress at a time")

        self.items = validated
        # 返回渲染后的文本，模型会看到当前任务状态
        return self.render()

    def render(self) -> str:
        """
        把任务列表渲染成可读的文本格式，返回给模型看：

        [ ] #1: 读取配置文件          <-- pending（待办）
        [>] #2: 修改数据库连接        <-- in_progress（进行中）
        [x] #3: 写单元测试            <-- completed（已完成）

        (1/3 completed)
        """
        if not self.items:
            return "No todos."
        lines = []
        for item in self.items:
            # 根据状态选择不同的标记符号
            marker = {"pending": "[ ]", "in_progress": "[>]", "completed": "[x]"}[item["status"]]
            lines.append(f"{marker} #{item['id']}: {item['text']}")
        # 显示完成进度
        done = sum(1 for t in self.items if t["status"] == "completed")
        lines.append(f"\n({done}/{len(self.items)} completed)")
        return "\n".join(lines)


# 全局的 TodoManager 实例，整个会话共享
TODO = TodoManager()


# ============================================================
# 工具实现：每个函数对应模型可以调用的一个工具
# ============================================================

def safe_path(p: str) -> Path:
    """
    安全路径检查：确保模型操作的文件不会超出工作目录。
    比如模型试图读取 "../../etc/passwd" 会被拦截。
    """
    path = (WORKDIR / p).resolve()
    if not path.is_relative_to(WORKDIR):
        raise ValueError(f"Path escapes workspace: {p}")
    return path

def run_bash(command: str) -> str:
    """执行 shell 命令，带安全检查和超时限制"""
    # 拦截危险命令
    dangerous = ["rm -rf /", "sudo", "shutdown", "reboot", "> /dev/"]
    if any(d in command for d in dangerous):
        return "Error: Dangerous command blocked"
    try:
        r = subprocess.run(command, shell=True, cwd=WORKDIR,
                           capture_output=True, text=True, timeout=120)
        out = (r.stdout + r.stderr).strip()
        # 限制输出长度为 50000 字符，防止超长输出撑爆上下文
        return out[:50000] if out else "(no output)"
    except subprocess.TimeoutExpired:
        return "Error: Timeout (120s)"

def run_read(path: str, limit: int = None) -> str:
    """读取文件内容，可选限制行数"""
    try:
        lines = safe_path(path).read_text().splitlines()
        if limit and limit < len(lines):
            lines = lines[:limit] + [f"... ({len(lines) - limit} more)"]
        return "\n".join(lines)[:50000]
    except Exception as e:
        return f"Error: {e}"

def run_write(path: str, content: str) -> str:
    """写入文件（会覆盖原内容）"""
    try:
        fp = safe_path(path)
        fp.parent.mkdir(parents=True, exist_ok=True)  # 自动创建父目录
        fp.write_text(content)
        return f"Wrote {len(content)} bytes"
    except Exception as e:
        return f"Error: {e}"

def run_edit(path: str, old_text: str, new_text: str) -> str:
    """精确替换文件中的文本（只替换第一次出现的）"""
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
# 工具路由表：工具名 -> 处理函数
# ============================================================
# 当模型调用某个工具时，根据工具名找到对应的处理函数来执行
TOOL_HANDLERS = {
    "bash":       lambda **kw: run_bash(kw["command"]),
    "read_file":  lambda **kw: run_read(kw["path"], kw.get("limit")),
    "write_file": lambda **kw: run_write(kw["path"], kw["content"]),
    "edit_file":  lambda **kw: run_edit(kw["path"], kw["old_text"], kw["new_text"]),
    "todo":       lambda **kw: TODO.update(kw["items"]),
}

# ============================================================
# 工具定义：告诉模型有哪些工具可用，每个工具接受什么参数
# ============================================================
# 这些定义会发送给 API，模型根据这些"说明书"来决定调用哪个工具、传什么参数
TOOLS = [
    # bash 工具：执行终端命令
    {"name": "bash", "description": "Run a shell command.",
     "input_schema": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},

    # read_file 工具：读取文件，可选 limit 限制行数
    {"name": "read_file", "description": "Read file contents.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["path"]}},

    # write_file 工具：写入文件
    {"name": "write_file", "description": "Write content to file.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}},

    # edit_file 工具：精确替换文件中的文本
    {"name": "edit_file", "description": "Replace exact text in file.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}}, "required": ["path", "old_text", "new_text"]}},

    # todo 工具：模型用来管理自己的任务列表
    {"name": "todo", "description": "Update task list. Track progress on multi-step tasks.",
     "input_schema": {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {"id": {"type": "string"}, "text": {"type": "string"}, "status": {"type": "string", "enum": ["pending", "in_progress", "completed"]}}, "required": ["id", "text", "status"]}}}, "required": ["items"]}},
]


# ============================================================
# Agent 主循环：带"催促机制"的工具调用循环
# ============================================================
def agent_loop(messages: list):
    # 记录模型已经多少轮没有更新 todo 了
    rounds_since_todo = 0

    while True:
        # 第一步：把消息历史发给模型，获取回复
        response = client.messages.create(
            model=MODEL, system=SYSTEM, messages=messages,
            tools=TOOLS, max_tokens=8000,
        )

        # 第二步：把模型的回复加入消息历史
        # 关键：把 SDK 对象转成纯字典，否则代理服务可能无法正确匹配 tool_use_id
        serialized_content = []
        for block in response.content:
            if block.type == "text":
                serialized_content.append({"type": "text", "text": block.text})
            elif block.type == "tool_use":
                serialized_content.append({"type": "tool_use", "id": block.id, "name": block.name, "input": block.input})
        messages.append({"role": "assistant", "content": serialized_content})

        # 第三步：如果模型没有调用工具（stop_reason 不是 "tool_use"），说明任务完成
        if response.stop_reason != "tool_use":
            return

        # 第四步：遍历回复中的所有工具调用，逐个执行
        results = []
        used_todo = False  # 标记这一轮是否使用了 todo 工具

        for block in response.content:
            # 调试：打印每个 block 的类型和内容，排查 ID 不匹配问题
            print(f"[DEBUG] block type={block.type}, id={getattr(block, 'id', 'N/A')}, name={getattr(block, 'name', 'N/A')}")
            if block.type == "tool_use":
                # 根据工具名找到对应的处理函数
                handler = TOOL_HANDLERS.get(block.name)
                try:
                    # block.input 就是模型传的参数，比如 {"command": "ls -la"}
                    # **block.input 把字典展开为关键字参数
                    output = handler(**block.input) if handler else f"Unknown tool: {block.name}"
                except Exception as e:
                    output = f"Error: {e}"

                # 打印执行结果（只显示前 200 字符）
                print(f"> {block.name}: {str(output)[:200]}")

                # 收集工具执行结果，稍后一起返回给模型
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(output)})

                # 检查是否使用了 todo 工具
                if block.name == "todo":
                    used_todo = True

        # 第五步：更新"催促计数器"
        # 如果这一轮用了 todo，计数器归零；否则 +1
        rounds_since_todo = 0 if used_todo else rounds_since_todo + 1

        # 第六步：催促机制！
        # 如果模型连续 3 轮都没更新 todo，在结果前面插入一条提醒
        # 这条提醒以 user 消息的形式注入，模型会"看到"并（通常）去更新 todo
        if rounds_since_todo >= 3:
            results.insert(0, {"type": "text", "text": "<reminder>Update your todos.</reminder>"})

        # 第七步：把工具执行结果作为 user 消息加入历史，进入下一轮循环
        # （API 要求 tool_result 必须以 user 角色发送）
        messages.append({"role": "user", "content": results})


# ============================================================
# 主程序入口：交互式命令行
# ============================================================
if __name__ == "__main__":
    history = []  # 完整的消息历史，跨轮次保持上下文

    while True:
        try:
            # 显示蓝色提示符，等待用户输入
            query = input("\033[36ms03 >> \033[0m")
        except (EOFError, KeyboardInterrupt):
            break

        # 输入 q、exit 或空行退出
        if query.strip().lower() in ("q", "exit", ""):
            break

        # 把用户输入加入消息历史
        history.append({"role": "user", "content": query})

        # 运行 agent 循环（模型会自动调用工具、更新 todo，直到任务完成）
        agent_loop(history)

        # 打印模型最后的文字回复
        # history[-1] 是最后一条 assistant 消息，它的 content 可能包含多个 block
        response_content = history[-1]["content"]
        if isinstance(response_content, list):
            for block in response_content:
                if hasattr(block, "text"):  # 只打印文字块，跳过 tool_use 块
                    print(block.text)
        print()
