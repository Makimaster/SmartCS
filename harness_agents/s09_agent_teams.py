#!/usr/bin/env python3
# Harness: team mailboxes -- multiple models, coordinated through files.
"""
s09_agent_teams.py - Agent Teams（多代理团队协作）

解决的核心问题：
  s04 的子代理是"一次性的"——派遣出去干完活就销毁了，无法持续协作。
  真实项目中，你可能需要多个角色长期协作：
  一个负责写代码、一个负责写测试、一个负责审查代码。
  它们需要互相沟通、分工合作。

解决方案：
  创建持久化的"队友"（teammate），每个队友在自己的线程中运行，
  通过文件系统的"收件箱"（inbox）互相发消息。

    s04 子代理 vs s09 队友：
    子代理 (s04):  派遣 → 执行 → 返回摘要 → 销毁（一次性的）
    队友   (s09):  派遣 → 工作 → 空闲 → 工作 → ... → 关闭（持久的）

架构图：

    .team/config.json                   .team/inbox/
    +----------------------------+      +------------------+
    | {"team_name": "default",   |      | alice.jsonl      |  ← alice 的收件箱
    |  "members": [              |      | bob.jsonl        |  ← bob 的收件箱
    |    {"name":"alice",        |      | lead.jsonl       |  ← 领导的收件箱
    |     "role":"coder",        |      +------------------+
    |     "status":"idle"}       |
    |  ]}                        |      发消息 send_message("alice", "修个 bug"):
    +----------------------------+        → 往 alice.jsonl 末尾追加一行 JSON

                                        读收件箱 read_inbox("alice"):
                                          → 读取 alice.jsonl 所有行，然后清空文件

    线程结构：
    主线程: 领导（lead）         工作线程: alice        工作线程: bob
    +------------------+        +------------------+   +------------------+
    | agent_loop       |        | agent_loop       |   | agent_loop       |
    | 派遣任务         |        | 状态: 工作中      |   | 状态: 空闲       |
    | 收发消息         |        | ... 执行工具      |   | ... 等待消息     |
    +------------------+        +------------------+   +------------------+
           ↕ 消息通过文件收件箱传递 ↕                         ↕

    5 种消息类型：
    +-------------------------+-----------------------------------+
    | message                 | 普通文本消息                       |
    | broadcast               | 广播给所有队友                     |
    | shutdown_request        | 请求关闭（s10 用到）               |
    | shutdown_response       | 批准/拒绝关闭（s10 用到）          |
    | plan_approval_response  | 批准/拒绝计划（s10 用到）          |
    +-------------------------+-----------------------------------+

核心思想: "能互相通信的队友。"

类比理解：
  s04 子代理 = 叫外卖（下单 → 等送到 → 骑手走了）
  s09 队友   = 组建团队（招人 → 分工 → 互相沟通 → 长期合作）
"""

import json
import os
import subprocess
import threading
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

# 团队配置和收件箱存放目录
TEAM_DIR = WORKDIR / ".team"
INBOX_DIR = TEAM_DIR / "inbox"

# 领导的系统提示词：可以派遣队友并通过收件箱通信
SYSTEM = f"You are a team lead at {WORKDIR}. Spawn teammates and communicate via inboxes."

# 合法的消息类型
VALID_MSG_TYPES = {
    "message",                # 普通消息
    "broadcast",              # 广播（发给所有人）
    "shutdown_request",       # 请求关闭
    "shutdown_response",      # 关闭回复
    "plan_approval_response", # 计划审批回复
}


# ============================================================
# MessageBus：基于 JSONL 文件的消息总线
# ============================================================
# 每个队友有一个 .jsonl 文件作为收件箱（JSONL = 每行一个 JSON）
# 发消息 = 往对方的文件末尾追加一行
# 读收件箱 = 读取所有行，然后清空文件（读完就没了，类似消息队列）
class MessageBus:
    def __init__(self, inbox_dir: Path):
        self.dir = inbox_dir
        self.dir.mkdir(parents=True, exist_ok=True)

    def send(self, sender: str, to: str, content: str,
             msg_type: str = "message", extra: dict = None) -> str:
        """
        给某个队友发消息。

        实现方式：往 to.jsonl 文件末尾追加一行 JSON。

        消息格式示例：
        {"type": "message", "from": "lead", "content": "帮我修个 bug", "timestamp": 1711700000}
        """
        if msg_type not in VALID_MSG_TYPES:
            return f"Error: Invalid type '{msg_type}'. Valid: {VALID_MSG_TYPES}"
        msg = {
            "type": msg_type,
            "from": sender,
            "content": content,
            "timestamp": time.time(),
        }
        if extra:
            msg.update(extra)
        inbox_path = self.dir / f"{to}.jsonl"
        # "a" 模式 = append（追加），不会覆盖已有内容
        with open(inbox_path, "a") as f:
            f.write(json.dumps(msg) + "\n")
        return f"Sent {msg_type} to {to}"

    def read_inbox(self, name: str) -> list:
        """
        读取并清空某个队友的收件箱。

        关键设计："drain"模式（读完即清空）
        读取 → 返回所有消息 → 清空文件
        这样同一条消息不会被读两次。
        """
        inbox_path = self.dir / f"{name}.jsonl"
        if not inbox_path.exists():
            return []
        messages = []
        for line in inbox_path.read_text().strip().splitlines():
            if line:
                messages.append(json.loads(line))
        # 清空收件箱（写入空字符串）
        inbox_path.write_text("")
        return messages

    def broadcast(self, sender: str, content: str, teammates: list) -> str:
        """
        广播消息给所有队友（除了发送者自己）。
        本质上就是循环调用 send。
        """
        count = 0
        for name in teammates:
            if name != sender:  # 不给自己发
                self.send(sender, name, content, "broadcast")
                count += 1
        return f"Broadcast to {count} teammates"


# 全局消息总线
BUS = MessageBus(INBOX_DIR)


# ============================================================
# TeammateManager：队友管理器（创建、运行、追踪队友）
# ============================================================
class TeammateManager:
    def __init__(self, team_dir: Path):
        self.dir = team_dir
        self.dir.mkdir(exist_ok=True)
        self.config_path = self.dir / "config.json"  # 团队配置文件
        self.config = self._load_config()             # 加载已有配置
        self.threads = {}                             # 存储每个队友的线程

    def _load_config(self) -> dict:
        """加载团队配置（如果有的话）"""
        if self.config_path.exists():
            return json.loads(self.config_path.read_text())
        return {"team_name": "default", "members": []}

    def _save_config(self):
        """保存团队配置到磁盘"""
        self.config_path.write_text(json.dumps(self.config, indent=2))

    def _find_member(self, name: str) -> dict:
        """根据名字查找队友"""
        for m in self.config["members"]:
            if m["name"] == name:
                return m
        return None

    def spawn(self, name: str, role: str, prompt: str) -> str:
        """
        创建并启动一个队友。

        参数：
          name:   队友名字，如 "alice"
          role:   角色描述，如 "coder"、"tester"
          prompt: 初始任务，如 "帮我写登录接口的单元测试"

        流程：
        1. 在 config.json 中注册队友信息
        2. 启动一个独立线程运行队友的 agent loop
        3. 立即返回（不等队友完成）

        队友状态流转：idle → working → idle → working → ... → shutdown
        """
        member = self._find_member(name)
        if member:
            # 已存在的队友，只有空闲或已关闭状态才能重新启动
            if member["status"] not in ("idle", "shutdown"):
                return f"Error: '{name}' is currently {member['status']}"
            member["status"] = "working"
            member["role"] = role
        else:
            # 新队友，添加到团队配置
            member = {"name": name, "role": role, "status": "working"}
            self.config["members"].append(member)
        self._save_config()

        # 启动独立线程运行队友的 agent loop
        thread = threading.Thread(
            target=self._teammate_loop,
            args=(name, role, prompt),
            daemon=True,  # 主程序退出时自动终止
        )
        self.threads[name] = thread
        thread.start()
        return f"Spawned '{name}' (role: {role})"

    def _teammate_loop(self, name: str, role: str, prompt: str):
        """
        队友的 agent 循环（在独立线程中运行）。

        和主循环的区别：
        1. 有自己独立的消息历史（messages）
        2. 有自己的系统提示词（包含名字和角色）
        3. 每轮循环前会检查收件箱，把新消息加入对话
        4. 有 send_message 和 read_inbox 工具来和其他队友通信
        5. 没有 spawn_teammate 工具（队友不能再创建队友，只有领导能）
        """
        sys_prompt = (
            f"You are '{name}', role: {role}, at {WORKDIR}. "
            f"Use send_message to communicate. Complete your task."
        )
        messages = [{"role": "user", "content": prompt}]
        tools = self._teammate_tools()

        # 最多运行 50 轮，防止死循环
        for _ in range(50):
            # ★ 每轮开始前检查收件箱
            # 如果有新消息（比如领导发来的指令），加入到对话中
            inbox = BUS.read_inbox(name)
            for msg in inbox:
                messages.append({"role": "user", "content": json.dumps(msg)})

            try:
                response = client.messages.create(
                    model=MODEL,
                    system=sys_prompt,
                    messages=messages,
                    tools=tools,
                    max_tokens=8000,
                )
            except Exception:
                break

            messages.append({"role": "assistant", "content": response.content})

            # 如果没有工具调用，队友完成了任务，退出循环
            if response.stop_reason != "tool_use":
                break

            # 执行工具调用
            results = []
            for block in response.content:
                if block.type == "tool_use":
                    output = self._exec(name, block.name, block.input)
                    print(f"  [{name}] {block.name}: {str(output)[:120]}")
                    results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(output),
                    })
            messages.append({"role": "user", "content": results})

        # 循环结束，队友进入空闲状态
        member = self._find_member(name)
        if member and member["status"] != "shutdown":
            member["status"] = "idle"
            self._save_config()

    def _exec(self, sender: str, tool_name: str, args: dict) -> str:
        """
        队友的工具执行函数。

        注意 sender 参数：用于标识消息的发送者。
        比如 alice 调用 send_message，sender 就是 "alice"，
        这样 bob 收到消息时能看到是 alice 发的。
        """
        if tool_name == "bash":
            return _run_bash(args["command"])
        if tool_name == "read_file":
            return _run_read(args["path"])
        if tool_name == "write_file":
            return _run_write(args["path"], args["content"])
        if tool_name == "edit_file":
            return _run_edit(args["path"], args["old_text"], args["new_text"])
        if tool_name == "send_message":
            # sender 是当前队友的名字，自动填入消息的 from 字段
            return BUS.send(sender, args["to"], args["content"], args.get("msg_type", "message"))
        if tool_name == "read_inbox":
            return json.dumps(BUS.read_inbox(sender), indent=2)
        return f"Unknown tool: {tool_name}"

    def _teammate_tools(self) -> list:
        """
        队友可用的工具列表。

        和领导的工具对比：
        - 队友有：bash, read_file, write_file, edit_file, send_message, read_inbox
        - 领导有：上述全部 + spawn_teammate, list_teammates, broadcast

        关键区别：
        - 队友不能创建新队友（没有 spawn_teammate）
        - 队友不能广播（没有 broadcast）
        - 队友可以收发消息（send_message + read_inbox）
        """
        return [
            {"name": "bash", "description": "Run a shell command.",
             "input_schema": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},
            {"name": "read_file", "description": "Read file contents.",
             "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
            {"name": "write_file", "description": "Write content to file.",
             "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}},
            {"name": "edit_file", "description": "Replace exact text in file.",
             "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}}, "required": ["path", "old_text", "new_text"]}},
            # 发消息：队友之间互相通信的核心工具
            {"name": "send_message", "description": "Send message to a teammate.",
             "input_schema": {"type": "object", "properties": {"to": {"type": "string"}, "content": {"type": "string"}, "msg_type": {"type": "string", "enum": list(VALID_MSG_TYPES)}}, "required": ["to", "content"]}},
            # 读收件箱：读取发给自己的消息
            {"name": "read_inbox", "description": "Read and drain your inbox.",
             "input_schema": {"type": "object", "properties": {}}},
        ]

    def list_all(self) -> str:
        """列出所有队友的状态"""
        if not self.config["members"]:
            return "No teammates."
        lines = [f"Team: {self.config['team_name']}"]
        for m in self.config["members"]:
            lines.append(f"  {m['name']} ({m['role']}): {m['status']}")
        return "\n".join(lines)

    def member_names(self) -> list:
        """返回所有队友的名字列表（用于广播）"""
        return [m["name"] for m in self.config["members"]]


# 全局队友管理器
TEAM = TeammateManager(TEAM_DIR)


# ============================================================
# 基础工具实现（和之前一样）
# ============================================================
def _safe_path(p: str) -> Path:
    path = (WORKDIR / p).resolve()
    if not path.is_relative_to(WORKDIR):
        raise ValueError(f"Path escapes workspace: {p}")
    return path

def _run_bash(command: str) -> str:
    dangerous = ["rm -rf /", "sudo", "shutdown", "reboot"]
    if any(d in command for d in dangerous):
        return "Error: Dangerous command blocked"
    try:
        r = subprocess.run(
            command, shell=True, cwd=WORKDIR,
            capture_output=True, text=True, timeout=120,
        )
        out = (r.stdout + r.stderr).strip()
        return out[:50000] if out else "(no output)"
    except subprocess.TimeoutExpired:
        return "Error: Timeout (120s)"

def _run_read(path: str, limit: int = None) -> str:
    try:
        lines = _safe_path(path).read_text().splitlines()
        if limit and limit < len(lines):
            lines = lines[:limit] + [f"... ({len(lines) - limit} more)"]
        return "\n".join(lines)[:50000]
    except Exception as e:
        return f"Error: {e}"

def _run_write(path: str, content: str) -> str:
    try:
        fp = _safe_path(path)
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content)
        return f"Wrote {len(content)} bytes"
    except Exception as e:
        return f"Error: {e}"

def _run_edit(path: str, old_text: str, new_text: str) -> str:
    try:
        fp = _safe_path(path)
        c = fp.read_text()
        if old_text not in c:
            return f"Error: Text not found in {path}"
        fp.write_text(c.replace(old_text, new_text, 1))
        return f"Edited {path}"
    except Exception as e:
        return f"Error: {e}"


# ============================================================
# 领导（lead）的工具路由表：9 个工具
# ============================================================
# 领导比队友多了 3 个管理工具：spawn_teammate, list_teammates, broadcast
TOOL_HANDLERS = {
    # 基础工具（和队友一样）
    "bash":            lambda **kw: _run_bash(kw["command"]),
    "read_file":       lambda **kw: _run_read(kw["path"], kw.get("limit")),
    "write_file":      lambda **kw: _run_write(kw["path"], kw["content"]),
    "edit_file":       lambda **kw: _run_edit(kw["path"], kw["old_text"], kw["new_text"]),

    # 领导专属的管理工具
    "spawn_teammate":  lambda **kw: TEAM.spawn(kw["name"], kw["role"], kw["prompt"]),
    "list_teammates":  lambda **kw: TEAM.list_all(),

    # 通信工具（领导的发送者固定为 "lead"）
    "send_message":    lambda **kw: BUS.send("lead", kw["to"], kw["content"], kw.get("msg_type", "message")),
    "read_inbox":      lambda **kw: json.dumps(BUS.read_inbox("lead"), indent=2),
    "broadcast":       lambda **kw: BUS.broadcast("lead", kw["content"], TEAM.member_names()),
}

# ============================================================
# 领导的工具定义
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

    # 创建队友：指定名字、角色、初始任务
    {"name": "spawn_teammate", "description": "Spawn a persistent teammate that runs in its own thread.",
     "input_schema": {"type": "object", "properties": {"name": {"type": "string"}, "role": {"type": "string"}, "prompt": {"type": "string"}}, "required": ["name", "role", "prompt"]}},

    # 查看团队状态
    {"name": "list_teammates", "description": "List all teammates with name, role, status.",
     "input_schema": {"type": "object", "properties": {}}},

    # 给队友发消息
    {"name": "send_message", "description": "Send a message to a teammate's inbox.",
     "input_schema": {"type": "object", "properties": {"to": {"type": "string"}, "content": {"type": "string"}, "msg_type": {"type": "string", "enum": list(VALID_MSG_TYPES)}}, "required": ["to", "content"]}},

    # 读自己的收件箱
    {"name": "read_inbox", "description": "Read and drain the lead's inbox.",
     "input_schema": {"type": "object", "properties": {}}},

    # 广播给所有队友
    {"name": "broadcast", "description": "Send a message to all teammates.",
     "input_schema": {"type": "object", "properties": {"content": {"type": "string"}}, "required": ["content"]}},
]


# ============================================================
# 领导的 Agent 主循环
# ============================================================
def agent_loop(messages: list):
    while True:
        # ★ 每轮开始前检查领导的收件箱
        # 队友可能通过 send_message 给领导发了消息（比如汇报进度）
        inbox = BUS.read_inbox("lead")
        if inbox:
            messages.append({
                "role": "user",
                "content": f"<inbox>{json.dumps(inbox, indent=2)}</inbox>",
            })
            # 保持消息交替
            messages.append({
                "role": "assistant",
                "content": "Noted inbox messages.",
            })

        response = client.messages.create(
            model=MODEL,
            system=SYSTEM,
            messages=messages,
            tools=TOOLS,
            max_tokens=8000,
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
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(output),
                })
        messages.append({"role": "user", "content": results})


# ============================================================
# 主程序入口
# ============================================================
if __name__ == "__main__":
    history = []
    while True:
        try:
            query = input("\033[36ms09 >> \033[0m")
        except (EOFError, KeyboardInterrupt):
            break
        if query.strip().lower() in ("q", "exit", ""):
            break
        # 特殊命令：查看团队状态
        if query.strip() == "/team":
            print(TEAM.list_all())
            continue
        # 特殊命令：查看领导的收件箱
        if query.strip() == "/inbox":
            print(json.dumps(BUS.read_inbox("lead"), indent=2))
            continue
        history.append({"role": "user", "content": query})
        agent_loop(history)
        response_content = history[-1]["content"]
        if isinstance(response_content, list):
            for block in response_content:
                if hasattr(block, "text"):
                    print(block.text)
        print()
