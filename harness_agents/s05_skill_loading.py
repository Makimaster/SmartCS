#!/usr/bin/env python3
# Harness: on-demand knowledge -- domain expertise, loaded when the model asks.
"""
s05_skill_loading.py - Skills（技能按需加载）

相比前几个版本，这个版本解决的问题是：
  模型不可能什么都懂。比如你让它处理 PDF，它可能不知道最佳实践。
  你可以把"如何处理 PDF"的专业知识写成一个 skill 文件，
  模型需要时自己去加载，不需要时不占用上下文空间。

核心设计：两层加载机制

  第一层（便宜）：只在系统提示词里放技能的名称和简介（每个约 100 token）
    → 模型知道"有哪些技能可用"，但不知道具体内容

  第二层（按需）：模型调用 load_skill 工具时，才把完整内容返回
    → 只在真正需要时加载，避免系统提示词膨胀

文件结构：
    skills/
      pdf/
        SKILL.md          <-- 技能文件（YAML 前置元数据 + 正文）
      code-review/
        SKILL.md

SKILL.md 文件格式示例：
    ---
    name: pdf
    description: Process PDF files using Python
    tags: file-processing
    ---
    ## 如何处理 PDF
    第一步：安装 PyPDF2 ...
    第二步：...

系统提示词里只放简介（第一层）：
    +--------------------------------------+
    | You are a coding agent.              |
    | Skills available:                    |
    |   - pdf: Process PDF files...        |  <-- 第一层：只有名字和描述
    |   - code-review: Review code...      |
    +--------------------------------------+

当模型调用 load_skill("pdf") 时（第二层）：
    +--------------------------------------+
    | tool_result:                         |
    | <skill name="pdf">                   |
    |   完整的 PDF 处理指南                 |  <-- 第二层：完整内容
    |   第一步：...                         |
    |   第二步：...                         |
    | </skill>                             |
    +--------------------------------------+

核心思想: "不要把所有东西塞进系统提示词，按需加载。"

类比理解：
  就像一本书的目录和正文——
  系统提示词 = 目录（告诉你有哪些章节）
  load_skill = 翻到那一章去读（只在需要时才翻开）
"""

import os
import re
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

# 技能文件存放的目录
SKILLS_DIR = WORKDIR / "skills"


# ============================================================
# SkillLoader：扫描并管理所有技能文件
# ============================================================
class SkillLoader:
    def __init__(self, skills_dir: Path):
        self.skills_dir = skills_dir
        self.skills = {}  # 存储所有技能：{名称: {meta, body, path}}
        self._load_all()  # 启动时一次性扫描所有技能

    def _load_all(self):
        """
        扫描 skills/ 目录下所有的 SKILL.md 文件。

        目录结构示例：
          skills/
            pdf/SKILL.md        → 技能名 "pdf"
            code-review/SKILL.md → 技能名 "code-review"
        """
        if not self.skills_dir.exists():
            return
        # rglob 递归查找所有 SKILL.md 文件
        for f in sorted(self.skills_dir.rglob("SKILL.md")):
            text = f.read_text()
            # 解析 YAML 前置元数据和正文
            meta, body = self._parse_frontmatter(text)
            # 技能名优先用元数据里的 name，否则用文件夹名
            name = meta.get("name", f.parent.name)
            self.skills[name] = {"meta": meta, "body": body, "path": str(f)}

    def _parse_frontmatter(self, text: str) -> tuple:
        """
        解析 SKILL.md 文件的 YAML 前置元数据。

        文件格式：
            ---
            name: pdf
            description: Process PDF files
            tags: file-processing
            ---
            这里是正文内容...

        返回：(meta字典, 正文字符串)
        """
        # 用正则匹配两个 --- 之间的内容作为元数据
        match = re.match(r"^---\n(.*?)\n---\n(.*)", text, re.DOTALL)
        if not match:
            # 没有前置元数据，整个文件都是正文
            return {}, text
        meta = {}
        # 简易 YAML 解析：按行分割，按冒号分割键值对
        for line in match.group(1).strip().splitlines():
            if ":" in line:
                key, val = line.split(":", 1)
                meta[key.strip()] = val.strip()
        return meta, match.group(2).strip()

    def get_descriptions(self) -> str:
        """
        第一层：生成技能简介列表，嵌入到系统提示词中。

        输出示例：
          - pdf: Process PDF files [file-processing]
          - code-review: Review code quality

        这只花约 100 token/技能，很便宜。
        模型看到后知道有哪些技能可用，但还不知道具体怎么做。
        """
        if not self.skills:
            return "(no skills available)"
        lines = []
        for name, skill in self.skills.items():
            desc = skill["meta"].get("description", "No description")
            tags = skill["meta"].get("tags", "")
            line = f"  - {name}: {desc}"
            if tags:
                line += f" [{tags}]"
            lines.append(line)
        return "\n".join(lines)

    def get_content(self, name: str) -> str:
        """
        第二层：返回技能的完整内容。

        当模型调用 load_skill("pdf") 时触发。
        返回完整的技能正文，包裹在 <skill> 标签中。

        返回示例：
          <skill name="pdf">
          ## 如何处理 PDF
          第一步：安装 PyPDF2 ...
          第二步：...
          </skill>
        """
        skill = self.skills.get(name)
        if not skill:
            # 技能不存在，提示可用的技能列表
            return f"Error: Unknown skill '{name}'. Available: {', '.join(self.skills.keys())}"
        return f"<skill name=\"{name}\">\n{skill['body']}\n</skill>"


# 创建全局 SkillLoader 实例（启动时自动扫描 skills/ 目录）
SKILL_LOADER = SkillLoader(SKILLS_DIR)

# ============================================================
# 系统提示词：包含第一层技能简介
# ============================================================
# 注意：这里把 get_descriptions() 的结果嵌入了系统提示词
# 模型每次请求都会看到可用技能列表，但不会看到完整内容（省 token）
SYSTEM = f"""You are a coding agent at {WORKDIR}.
Use load_skill to access specialized knowledge before tackling unfamiliar topics.

Skills available:
{SKILL_LOADER.get_descriptions()}"""


# ============================================================
# 工具实现（和之前一样的基础工具）
# ============================================================
def safe_path(p: str) -> Path:
    """安全路径检查"""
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


# ============================================================
# 工具路由表：多了一个 load_skill
# ============================================================
TOOL_HANDLERS = {
    "bash":       lambda **kw: run_bash(kw["command"]),
    "read_file":  lambda **kw: run_read(kw["path"], kw.get("limit")),
    "write_file": lambda **kw: run_write(kw["path"], kw["content"]),
    "edit_file":  lambda **kw: run_edit(kw["path"], kw["old_text"], kw["new_text"]),
    # 新增：加载技能的完整内容
    "load_skill": lambda **kw: SKILL_LOADER.get_content(kw["name"]),
}

# ============================================================
# 工具定义：比之前多了 load_skill 工具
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

    # 新增工具：模型用来按需加载技能
    # 模型在系统提示词里看到技能列表后，遇到相关任务就会调用这个工具
    {"name": "load_skill", "description": "Load specialized knowledge by name.",
     "input_schema": {"type": "object", "properties": {"name": {"type": "string", "description": "Skill name to load"}}, "required": ["name"]}},
]


# ============================================================
# Agent 主循环（和之前结构一样）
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
            query = input("\033[36ms05 >> \033[0m")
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
