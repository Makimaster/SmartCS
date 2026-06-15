# 🌿 Git 协作流程

> 5 人并行开发，靠分支隔离 + PR 合并，互不干扰。**核心一句话：每人一条 `feature/*` 分支，干完发 PR 合到 `dev`。**

仓库地址：https://gitee.com/YishaoLight/smart-cs

---

## 一、分支模型

| 分支 | 用途 | 能直接 push 吗 |
|------|------|---------------|
| `main` | 稳定分支，只放可用的版本 | ❌ 不行，只能通过 PR 合入 |
| `dev` | 集成分支，汇总大家的功能 | ❌ 不行，只能通过 PR 合入 |
| `feature/*` | 你自己的开发分支 | ✅ 在自己的分支上随便提交 |

```
feature/knowledge-xxx ─┐
feature/dialog-xxx    ─┤
feature/business-xxx  ─┼──PR──► dev ──PR──► main
feature/recommend-xxx ─┤        (集成)      (稳定)
feature/frontend-xxx  ─┘
```

---

## 二、第一次：克隆并建自己的分支

```bash
git clone https://gitee.com/YishaoLight/smart-cs.git
cd smart-cs

git checkout dev          # 切到 dev
git pull                  # 拉最新代码

# 基于 dev 开自己的功能分支
git checkout -b feature/模块名-你的名字
```

分支命名参考（按你负责的模块）：

| 模块 | 分支名示例 |
|------|-----------|
| 知识库 RAG | `feature/knowledge-zhangsan` |
| 对话管理 | `feature/dialog-lisi` |
| 业务服务 | `feature/business-wangwu` |
| 推荐引擎 | `feature/recommend-zhaoliu` |
| 前端看板 | `feature/frontend-qianqi` |

---

## 三、日常开发：提交并推送

```bash
git add .
git commit -m "feat: 完成文档切分功能"

# 第一次推送加 -u，之后直接 git push 即可
git push -u origin feature/模块名-你的名字
```

**commit message 建议格式**：

| 前缀 | 含义 | 示例 |
|------|------|------|
| `feat:` | 新功能 | `feat: 实现混合检索` |
| `fix:` | 修 bug | `fix: 修复订单查询空指针` |
| `docs:` | 改文档 | `docs: 更新接口契约` |
| `refactor:` | 重构 | `refactor: 抽取公共方法` |

---

## 四、功能完成：发 Pull Request 合到 dev

1. 把自己的分支 push 上去
2. 打开 Gitee 仓库页面，会提示「新建 Pull Request」
3. 设置：**源分支 = 你的 `feature/*`，目标分支 = `dev`**（⚠️ 不是 main）
4. 填写说明，提交 PR
5. 由组长 review 后合并

---

## 五、每天开工前：同步最新代码

别人的 PR 合进 dev 后，你要把这些更新合到自己分支，避免冲突越积越多：

```bash
git checkout dev
git pull                  # 拉取 dev 最新

git checkout feature/你的分支
git merge dev             # 把 dev 的最新进度合进自己分支
```

---

## 六、纪律（踩坑预防）

1. **永远不要直接 push 到 `main` / `dev`** —— 全部走 feature 分支 + PR。
2. **一个模块一条分支** —— 别把多个不相关的功能挤在一个分支里。
3. **每天开工先同步 dev** —— 见第五节，减少合并冲突。
4. **改了接口要同步** [data-contracts.md](./data-contracts.md) —— 并在群里通知前端。
5. **服务函数签名别随意改** —— 模块 5（Agent 编排）依赖它们做集成，要改先跟组长说。
6. **遇到合并冲突别慌** —— 解决后 `git add` 冲突文件再 `git commit`，搞不定截图发群里。

---

## 七、常用命令速查

```bash
git status                    # 看当前改动
git branch                    # 看本地分支
git checkout 分支名            # 切换分支
git checkout -b 新分支名       # 新建并切换分支
git pull                      # 拉取远程最新
git push                      # 推送到远程
git log --oneline -10         # 看最近 10 条提交
git merge dev                 # 把 dev 合到当前分支
```
