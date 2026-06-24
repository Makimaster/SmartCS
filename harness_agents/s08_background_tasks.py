#!/usr/bin/env python3
# Harness: background execution -- the model thinks while the harness waits.
"""
s08_background_tasks.py - Background Tasks（后台任务）

解决的核心问题：
  之前所有命令都是"阻塞式"的——模型调用 bash 后必须等命令跑完才能继续。
  如果命令要跑 5 分钟（比如跑测试、编译大项目），模型就干等着，浪费时间。

解决方案：
  让耗时命令在后台线程中运行，模型立即拿到一个 task_id，可以继续做别的事。
  命令完成后，结果被放入"通知队列"，下一次调用 LLM 前自动注入。

    主线程（agent loop）            后台线程
    +-----------------+             +-----------------+
    | agent 循环      |             | 命令在执行...    |
    | 继续做别的事... |             | ...              |
    | [调用LLM前] <---+------------ | 完成！放入通知队列|
    |  ↑ 清空通知队列  |             +-----------------+
    +-----------------+

    时间线：
    Agent ----[启动A]----[启动B]----[做其他事]----[读取结果]----
                 |            |
                 v            v
              [A在跑]      [B在跑]        （并行执行！）
                 |            |
                 +-- 通知队列 --> [结果注入到下一轮对话]

核心思想: "发射即遗忘——agent 不需要阻塞等待命令完成。"

类比理解：
  阻塞式(bash)：你去餐厅点菜，站在厨房门口等菜做好才离开
  后台式(background_run)：你点完菜拿个号，去逛街，手机响了再回来取

  对 agent 来说：
  - 启动一个 5 分钟的测试 → background_run
  - 同时去修另一个 bug → bash
  - 测试跑完了 → 结果自动出现在下一轮对话里
"""

import os
import subprocess
import threading  # Python 线程库，用于并行执行
import uuid       # 生成唯一 ID
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv(override=True)

if os.getenv("ANTHROPIC_BASE_URL"):
    os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)

WORKDIR = Path.cwd()
client = Anthropic(base_url=os.getenv("ANTHROPIC_BASE_URL"))
MODEL = os.environ["MODEL_ID"]

SYSTEM = f"You are a coding agent at {WORKDIR}. Use background_run for long-running commands."


# ============================================================
# BackgroundManager：后台任务管理器
# ============================================================
# 核心组件：
#   1. tasks 字典：存储所有任务的状态和结果
#   2. _notification_queue 列表：已完成任务的通知队列
#   3. _lock 线程锁：防止主线程和后台线程同时操作通知队列
class BackgroundManager:
    def __init__(self):
        self.tasks = {}                # task_id -> {status, result, command}
        self._notification_queue = []  # 已完成任务的结果，等待被主线程读取
        self._lock = threading.Lock()  # 线程锁：保护通知队列的并发安全

    def run(self, command: str) -> str:
        """
        启动后台任务，立即返回 task_id（不等命令跑完）。

        流程：
        1. 生成唯一 task_id（UUID 前 8 位，如 "a3f2b1c4"）
        2. 在 tasks 字典中记录任务状态为 running
        3. 创建一个后台线程去执行命令
        4. 立即返回 task_id 给模型（模型不需要等）
        """
        task_id = str(uuid.uuid4())[:8]
        self.tasks[task_id] = {"status": "running", "result": None, "command": command}

        # daemon=True 表示"守护线程"：主程序退出时，后台线程也自动终止
        thread = threading.Thread(
            target=self._execute, args=(task_id, command), daemon=True
        )
        thread.start()

        # 立即返回！不等命令执行完
        return f"Background task {task_id} started: {command[:80]}"

    def _execute(self, task_id: str, command: str):
        """
        后台线程的执行函数：运行命令，完成后把结果放入通知队列。

        注意：这个函数在后台线程中运行，不在主线程中。
        所以操作通知队列时需要加锁（self._lock），防止并发冲突。
        """
        try:
            r = subprocess.run(
                command, shell=True, cwd=WORKDIR,
                capture_output=True, text=True, timeout=300  # 后台任务超时更长：5 分钟
            )
            output = (r.stdout + r.stderr).strip()[:50000]
            status = "completed"
        except subprocess.TimeoutExpired:
            output = "Error: Timeout (300s)"
            status = "timeout"
        except Exception as e:
            output = f"Error: {e}"
            status = "error"

        # 更新任务状态
        self.tasks[task_id]["status"] = status
        self.tasks[task_id]["result"] = output or "(no output)"

        # 把完成通知放入队列（需要加锁，因为主线程可能同时在读队列）
        with self._lock:
            self._notification_queue.append({
                "task_id": task_id,
                "status": status,
                "command": command[:80],
                "result": (output or "(no output)")[:500],  # 通知只取前 500 字符
            })

    def check(self, task_id: str = None) -> str:
        """
        手动检查任务状态。

        - 传 task_id：查看指定任务的详情
        - 不传：列出所有任务的状态
        """
        if task_id:
            t = self.tasks.get(task_id)
            if not t:
                return f"Error: Unknown task {task_id}"
            return f"[{t['status']}] {t['command'][:60]}\n{t.get('result') or '(running)'}"
        # 列出所有任务
        lines = []
        for tid, t in self.tasks.items():
            lines.append(f"{tid}: [{t['status']}] {t['command'][:60]}")
        return "\n".join(lines) if lines else "No background tasks."

    def drain_notifications(self) -> list:
        """
        清空并返回通知队列中所有已完成的任务结果。

        "drain"（排空）这个命名很形象：
        就像把水池里的水全部放掉——读完就清空，下次不会重复读取。

        加锁保护：因为后台线程可能正在往队列里写，主线程同时在读，
        不加锁可能导致数据损坏。
        """
        with self._lock:
            notifs = list(self._notification_queue)  # 复制一份
            self._notification_queue.clear()          # 清空原队列
        return notifs


# 全局后台任务管理器
BG = BackgroundManager()


# ============================================================
# 基础工具实现（和之前一样）
# ============================================================
def safe_path(p: str) -> Path:
    path = (WORKDIR / p).resolve()
    if not path.is_relative_to(WORKDIR):
        raise ValueError(f"Path escapes workspace: {p}")
    return path

def run_bash(command: str) -> str:
    """阻塞式执行（和 background_run 对比：这个会等命令跑完）"""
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
        c = fp.read_text()
        if old_text not in c:
            return f"Error: Text not found in {path}"
        fp.write_text(c.replace(old_text, new_text, 1))
        return f"Edited {path}"
    except Exception as e:
        return f"Error: {e}"


# ============================================================
# 工具路由表：新增 background_run 和 check_background
# ============================================================
TOOL_HANDLERS = {
    "bash":             lambda **kw: run_bash(kw["command"]),
    "read_file":        lambda **kw: run_read(kw["path"], kw.get("limit")),
    "write_file":       lambda **kw: run_write(kw["path"], kw["content"]),
    "edit_file":        lambda **kw: run_edit(kw["path"], kw["old_text"], kw["new_text"]),
    "background_run":   lambda **kw: BG.run(kw["command"]),       # 后台启动命令
    "check_background": lambda **kw: BG.check(kw.get("task_id")), # 查询任务状态
}

# ============================================================
# 工具定义
# ============================================================
TOOLS = [
    # bash：阻塞式执行（快速命令用这个）
    {"name": "bash", "description": "Run a shell command (blocking).",
     "input_schema": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},
    {"name": "read_file", "description": "Read file contents.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["path"]}},
    {"name": "write_file", "description": "Write content to file.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}},
    {"name": "edit_file", "description": "Replace exact text in file.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}}, "required": ["path", "old_text", "new_text"]}},

    # background_run：后台执行（耗时命令用这个，立即返回 task_id）
    {"name": "background_run", "description": "Run command in background thread. Returns task_id immediately.",
     "input_schema": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},

    # check_background：手动查询后台任务状态（不传 task_id 则列出所有）
    {"name": "check_background", "description": "Check background task status. Omit task_id to list all.",
     "input_schema": {"type": "object", "properties": {"task_id": {"type": "string"}}}},
]


# ============================================================
# Agent 主循环：每轮调用 LLM 前注入后台任务的完成通知
# ============================================================
def agent_loop(messages: list):
    while True:
        # ★ 核心机制：在每次调用 LLM 前，检查后台有没有任务完成了
        # 如果有，把结果注入到消息历史中，让模型知道
        notifs = BG.drain_notifications()
        if notifs and messages:
            # 把所有完成通知格式化为一段文字
            notif_text = "\n".join(
                f"[bg:{n['task_id']}] {n['status']}: {n['result']}" for n in notifs
            )
            # 以 user 消息的形式注入（包裹在 <background-results> 标签中）
            # 这样模型就能"看到"后台任务的结果了
            messages.append({"role": "user", "content": f"<background-results>\n{notif_text}\n</background-results>"})
            # 加一条 assistant 回复保持消息交替（API 要求 user/assistant 交替）
            messages.append({"role": "assistant", "content": "Noted background results."})

        response = client.messages.create(
            model=MODEL, system=SYSTEM, messages=messages,
            tools=TOOLS, max_tokens=8000,
        )
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":
            return

        results = []
        for block in response.content:
            if block.type == "tool_use":
                handler = TOOL_HANDLERS.get(block.name)
                try:
                    output = handler(**block.input) if handler else f"Unknown tool: {block.name}"
                except Exception as e:
                    output = f"Error: {e}"
                print(f"> {block.name}: {str(output)[:200]}")
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(output)})
        messages.append({"role": "user", "content": results})


# ============================================================
# 主程序入口
# ============================================================
if __name__ == "__main__":
    history = []
    while True:
        try:
            query = input("\033[36ms08 >> \033[0m")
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
