#!/usr/bin/env python3
# Harness: persistent tasks -- goals that outlive any single conversation.
"""
s07_task_system.py - Tasks（持久化任务系统）

解决的核心问题：
  s03 的 TodoManager 把任务存在内存里，一旦上下文被压缩（s06），任务就丢了。
  s06 压缩后，模型只剩一段摘要，它不知道之前规划了哪些任务、做到哪一步了。

解决方案：
  把任务存成 JSON 文件在磁盘上（.tasks/ 目录）。
  即使上下文被压缩、甚至程序重启，任务依然在。
  模型随时可以用 task_list 工具读取当前所有任务的状态。

文件结构：
    .tasks/
      task_1.json  {"id":1, "subject":"...", "status":"completed", ...}
      task_2.json  {"id":2, "blockedBy":[1], "status":"pending", ...}
      task_3.json  {"id":3, "blockedBy":[2], "blocks":[], ...}

依赖关系图（这是和 s03 最大的区别）：
    +----------+     +----------+     +----------+
    | task 1   | --> | task 2   | --> | task 3   |
    | 已完成   |     | 被1阻塞  |     | 被2阻塞  |
    +----------+     +----------+     +----------+
         |                ^
         +--- 当 task 1 完成时，自动从 task 2 的 blockedBy 中移除

    这确保了任务按正确的顺序执行：
    比如"写测试"必须在"写代码"之后，"部署"必须在"测试通过"之后。

核心思想: "状态存在对话之外，就不怕对话被压缩。"

和 s03 TodoManager 的对比：
  s03: 任务存内存 → 压缩后丢失 → 适合短任务
  s07: 任务存磁盘 → 压缩后依然在 → 适合长期复杂项目
"""

import json
import os
import subprocess
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv(override=True)

if os.getenv("ANTHROPIC_BASE_URL"):
    os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)

WORKDIR = Path.cwd()
client = Anthropic(base_url=os.getenv("ANTHROPIC_BASE_URL"))
MODEL = os.environ["MODEL_ID"]

# 任务文件存放目录
TASKS_DIR = WORKDIR / ".tasks"

SYSTEM = f"You are a coding agent at {WORKDIR}. Use task tools to plan and track work."


# ============================================================
# TaskManager：基于文件的任务管理器，带依赖关系图
# ============================================================
class TaskManager:
    def __init__(self, tasks_dir: Path):
        self.dir = tasks_dir
        self.dir.mkdir(exist_ok=True)  # 确保 .tasks/ 目录存在
        # 读取现有任务的最大 ID，新任务从 max_id + 1 开始
        self._next_id = self._max_id() + 1

    def _max_id(self) -> int:
        """
        扫描 .tasks/ 目录，找到当前最大的任务 ID。
        文件名格式：task_1.json, task_2.json, ...
        """
        ids = [int(f.stem.split("_")[1]) for f in self.dir.glob("task_*.json")]
        return max(ids) if ids else 0

    def _load(self, task_id: int) -> dict:
        """从磁盘读取一个任务的 JSON"""
        path = self.dir / f"task_{task_id}.json"
        if not path.exists():
            raise ValueError(f"Task {task_id} not found")
        return json.loads(path.read_text())

    def _save(self, task: dict):
        """把一个任务的 JSON 写回磁盘"""
        path = self.dir / f"task_{task['id']}.json"
        path.write_text(json.dumps(task, indent=2))

    def create(self, subject: str, description: str = "") -> str:
        """
        创建新任务。

        一个任务的完整结构：
        {
            "id": 1,                 # 唯一 ID，自增
            "subject": "写登录接口",  # 简短标题
            "description": "...",     # 详细描述
            "status": "pending",      # 状态：pending / in_progress / completed
            "blockedBy": [],          # 依赖：哪些任务必须先完成
            "blocks": [],             # 反向依赖：我完成后谁被解锁
            "owner": "",              # 负责人（子代理场景下有用）
        }
        """
        task = {
            "id": self._next_id, "subject": subject, "description": description,
            "status": "pending", "blockedBy": [], "blocks": [], "owner": "",
        }
        self._save(task)
        self._next_id += 1
        return json.dumps(task, indent=2)

    def get(self, task_id: int) -> str:
        """获取单个任务的完整详情"""
        return json.dumps(self._load(task_id), indent=2)

    def update(self, task_id: int, status: str = None,
               add_blocked_by: list = None, add_blocks: list = None) -> str:
        """
        更新任务状态或依赖关系。

        关键逻辑：当一个任务被标记为 completed 时，
        自动从其他所有任务的 blockedBy 列表中移除它。

        示例：
          task_1 (status=pending)
          task_2 (blockedBy=[1])  ← task_2 依赖 task_1

          update(task_id=1, status="completed")
          → task_1 变成 completed
          → task_2 的 blockedBy 自动从 [1] 变成 []（被解锁了！）
        """
        task = self._load(task_id)

        if status:
            if status not in ("pending", "in_progress", "completed"):
                raise ValueError(f"Invalid status: {status}")
            task["status"] = status

            # ★ 核心机制：完成任务时，自动解除依赖
            if status == "completed":
                self._clear_dependency(task_id)

        # 添加"我依赖谁"
        if add_blocked_by:
            # 用 set 去重后转回 list
            task["blockedBy"] = list(set(task["blockedBy"] + add_blocked_by))

        # 添加"谁依赖我"（双向更新）
        if add_blocks:
            task["blocks"] = list(set(task["blocks"] + add_blocks))
            # 双向维护：同时更新被阻塞任务的 blockedBy 列表
            # 比如我说"task_1 blocks task_2"，那 task_2 的 blockedBy 也要加上 1
            for blocked_id in add_blocks:
                try:
                    blocked = self._load(blocked_id)
                    if task_id not in blocked["blockedBy"]:
                        blocked["blockedBy"].append(task_id)
                        self._save(blocked)
                except ValueError:
                    pass  # 被阻塞的任务不存在，跳过

        self._save(task)
        return json.dumps(task, indent=2)

    def _clear_dependency(self, completed_id: int):
        """
        当任务完成时，从所有其他任务的 blockedBy 中移除它。

        比如 task_2 的 blockedBy=[1, 3]，当 task_1 完成时：
        task_2 的 blockedBy 变成 [3]

        这样当 task_3 也完成后，task_2 的 blockedBy 就变成空的了，
        模型就知道可以开始做 task_2 了。
        """
        for f in self.dir.glob("task_*.json"):
            task = json.loads(f.read_text())
            if completed_id in task.get("blockedBy", []):
                task["blockedBy"].remove(completed_id)
                self._save(task)

    def list_all(self) -> str:
        """
        列出所有任务的状态摘要。

        输出示例：
          [x] #1: 搭建项目框架
          [>] #2: 写登录接口
          [ ] #3: 写测试 (blocked by: [2])
          [ ] #4: 部署 (blocked by: [2, 3])
        """
        tasks = []
        for f in sorted(self.dir.glob("task_*.json")):
            tasks.append(json.loads(f.read_text()))
        if not tasks:
            return "No tasks."
        lines = []
        for t in tasks:
            marker = {"pending": "[ ]", "in_progress": "[>]", "completed": "[x]"}.get(t["status"], "[?]")
            blocked = f" (blocked by: {t['blockedBy']})" if t.get("blockedBy") else ""
            lines.append(f"{marker} #{t['id']}: {t['subject']}{blocked}")
        return "\n".join(lines)


# 创建全局 TaskManager 实例
TASKS = TaskManager(TASKS_DIR)


# ============================================================
# 基础工具实现（和之前一样）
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
        c = fp.read_text()
        if old_text not in c:
            return f"Error: Text not found in {path}"
        fp.write_text(c.replace(old_text, new_text, 1))
        return f"Edited {path}"
    except Exception as e:
        return f"Error: {e}"


# ============================================================
# 工具路由表：新增 4 个任务管理工具
# ============================================================
TOOL_HANDLERS = {
    # 基础工具
    "bash":        lambda **kw: run_bash(kw["command"]),
    "read_file":   lambda **kw: run_read(kw["path"], kw.get("limit")),
    "write_file":  lambda **kw: run_write(kw["path"], kw["content"]),
    "edit_file":   lambda **kw: run_edit(kw["path"], kw["old_text"], kw["new_text"]),

    # 任务管理工具
    "task_create": lambda **kw: TASKS.create(kw["subject"], kw.get("description", "")),
    "task_update": lambda **kw: TASKS.update(kw["task_id"], kw.get("status"), kw.get("addBlockedBy"), kw.get("addBlocks")),
    "task_list":   lambda **kw: TASKS.list_all(),
    "task_get":    lambda **kw: TASKS.get(kw["task_id"]),
}

# ============================================================
# 工具定义
# ============================================================
TOOLS = [
    # 基础工具
    {"name": "bash", "description": "Run a shell command.",
     "input_schema": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},
    {"name": "read_file", "description": "Read file contents.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["path"]}},
    {"name": "write_file", "description": "Write content to file.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}},
    {"name": "edit_file", "description": "Replace exact text in file.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}}, "required": ["path", "old_text", "new_text"]}},

    # 任务创建：模型用来规划要做哪些事
    {"name": "task_create", "description": "Create a new task.",
     "input_schema": {"type": "object", "properties": {"subject": {"type": "string"}, "description": {"type": "string"}}, "required": ["subject"]}},

    # 任务更新：改状态、加依赖关系
    # addBlockedBy: 添加"我依赖谁"，比如 [1] 表示依赖 task_1
    # addBlocks: 添加"谁依赖我"，比如 [3] 表示 task_3 依赖我
    {"name": "task_update", "description": "Update a task's status or dependencies.",
     "input_schema": {"type": "object", "properties": {
         "task_id": {"type": "integer"},
         "status": {"type": "string", "enum": ["pending", "in_progress", "completed"]},
         "addBlockedBy": {"type": "array", "items": {"type": "integer"}},
         "addBlocks": {"type": "array", "items": {"type": "integer"}},
     }, "required": ["task_id"]}},

    # 任务列表：查看所有任务的状态概览
    {"name": "task_list", "description": "List all tasks with status summary.",
     "input_schema": {"type": "object", "properties": {}}},

    # 任务详情：查看单个任务的完整信息
    {"name": "task_get", "description": "Get full details of a task by ID.",
     "input_schema": {"type": "object", "properties": {"task_id": {"type": "integer"}}, "required": ["task_id"]}},
]


# ============================================================
# Agent 主循环（标准结构，没有特殊逻辑）
# ============================================================
def agent_loop(messages: list):
    while True:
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
            query = input("\033[36ms07 >> \033[0m")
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
