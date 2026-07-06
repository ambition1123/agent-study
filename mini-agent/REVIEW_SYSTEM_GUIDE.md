# 三层审核系统使用指南

## 概述

三层审核系统保证工具调用的安全性和合理性。在 agent 调用工具时，会经过自动验证、解释、显示后果三个层级的审核。

```
工具调用
  ↓
【第一层】自动参数验证 ← 检查参数是否合理
  ↓ (通过)
【第二层】显示工具解释和后果 ← 用户看到为什么选这个工具
  ↓
【第三层】用户批准 ← 用户确认后才执行
```

## 三层审核详解

### 第一层：自动参数验证

**自动检查，无需用户干预**

验证内容：

#### write_file 工具
- ✓ 路径是相对路径（不是绝对路径）
- ✓ 不能覆盖系统关键文件（__init__.py, main.py, config.py, setup.py, .env）
- ✓ 文件内容不能为空
- ✓ 文件大小不能超过 1MB

**例子：**
```
Agent 想执行：write_file(path="/root/system.py", content="...")
❌ 验证失败：文件路径应该相对于工作目录，不要用绝对路径
Agent 重新考虑...
```

#### edit_file 工具
- ✓ 要替换的字符串不能为空
- ✓ 要替换的字符串长度 ≥ 5 字符（防止误替换）
- ✓ 不能在关键文件做大幅修改

#### run_bash 工具
- ✓ 命令不能为空
- ✓ 不能包含危险命令：rm, rmdir, dd, mkfs, shutdown, reboot
- ✓ 不能用通配符递归删除（`rm -r *`）
- ✓ 不能管道执行脚本（`| bash`, `| sh`）
- ✓ 命令长度 < 500 字符

**例子：**
```
Agent 想执行：run_bash(command="rm -rf workspace/*")
❌ 验证失败：不允许用通配符递归删除（rm -r *），太危险
Agent 改为：run_bash(command="find workspace -type f -name '*.tmp' -delete")
✓ 验证通过
```

#### delegate_task 工具
- ✓ 任务描述不能为空
- ✓ 任务描述长度 ≥ 10 字符

### 第二层：解释和后果

**高风险工具会显示详细信息**

显示内容：
1. **风险等级** 🟢🟡🟠🔴
2. **为什么选这个工具** - Agent 的解释
3. **可能的后果** - 具体会发生什么
4. **参数详情** - 完整的参数列表

**例子：**
```
════════════════════════════════════════════════════════════════
⚠️  工具调用请求（🟠 高风险）
════════════════════════════════════════════════════════════════

【工具】 write_file

【理由】 创建新文件或完全重写文件内容

【后果】
  📝 将写入文件 quicksort.py（1250 字符，35 行）
     ⚠️  如果文件已存在，内容会被完全覆盖

【参数详情】
  path: quicksort.py
  content: def quicksort(arr):\n    if len(arr) <= 1:... (1250 字符)

════════════════════════════════════════════════════════════════
  允许吗？[y/N/explain/consequences]
```

**风险等级说明：**

| 等级 | 符号 | 说明 |
|------|------|------|
| 低 | 🟢 | read_file, list_dir |
| 中 | 🟡 | edit_file, delegate_task |
| 高 | 🟠 | write_file, 普通 run_bash |
| 极高 | 🔴 | 危险 run_bash（rm, dd 等） |

### 第三层：用户批准

**用户有多种选择**

```
  允许吗？[y/N/explain/consequences]
```

选项说明：

#### y (允许)
执行工具调用，继续流程。

#### N (拒绝，默认)
拒绝执行，告诉 agent 用户不同意。

```
用户拒绝了这次操作。
Agent 说："好的，我用另一个方法..."
```

#### explain (解释)
显示为什么要选这个工具。

```
  【为什么选这个工具】
  创建新文件或完全重写文件内容

  允许吗？[y/N/explain/consequences]
```

#### consequences (后果)
详细说明会发生什么。

```
  【可能的后果】
  📝 将写入文件 quicksort.py（1250 字符，35 行）
     ⚠️  如果文件已存在，内容会被完全覆盖

  允许吗？[y/N/explain/consequences]
```

## 实际例子

### 例子 1：简单的文件创建

```
你 › 写一个 hello.py 文件，打印 hello world

→ write_file({'path': 'hello.py', 'content': 'print("hello world")'})

════════════════════════════════════════════════════════════════
⚠️  工具调用请求（🟠 高风险）
════════════════════════════════════════════════════════════════

【工具】 write_file
【理由】 创建新文件
【后果】
  📝 将写入文件 hello.py（26 字符，1 行）

【参数详情】
  path: hello.py
  content: print("hello world")

  允许吗？[y/N/explain/consequences] y

✓ 已执行 write_file
[hello.py 已创建]
```

### 例子 2：危险的删除命令

```
你 › 删除 workspace 里所有的 .tmp 文件

→ run_bash({'command': 'rm -r workspace/*.tmp'})

════════════════════════════════════════════════════════════════
⚠️  工具调用请求（🔴 极高风险）
════════════════════════════════════════════════════════════════

【工具】 run_bash
【理由】 执行系统命令来完成任务
【后果】
  🗑️  将执行删除命令：rm -r workspace/*.tmp
     ⚠️  文件删除后无法恢复

【参数详情】
  command: rm -r workspace/*.tmp

  允许吗？[y/N/explain/consequences] consequences

  【可能的后果】
  🗑️  将执行删除命令：rm -r workspace/*.tmp
     ⚠️  文件删除后无法恢复

  允许吗？[y/N/explain/consequences] N

用户拒绝了这次操作。
Agent 说："好的，我用 find 命令更安全的方式..."

→ run_bash({'command': 'find workspace -name "*.tmp" -type f -delete'})
✓ 已执行 run_bash
[删除了 5 个 .tmp 文件]
```

### 例子 3：参数不合理

```
你 › 修改 main.py 第 5 行

→ edit_file({'path': 'main.py', 'old_string': 'x', 'new_string': 'y'})

❌ 验证失败：要替换的字符串太短，可能误替换
Agent 重新考虑...

→ edit_file({'path': 'main.py', 'old_string': 'x = 5', 'new_string': 'x = 10'})

✓ 验证通过

════════════════════════════════════════════════════════════════
⚠️  工具调用请求（🟡 中风险）
════════════════════════════════════════════════════════════════

【工具】 edit_file
【理由】 精确修改文件的特定部分，不影响其他内容
【后果】
  ✏️  将修改文件 main.py
     替换：'x = 5' → 'x = 10'

  允许吗？[y/N/explain/consequences] y

✓ 已执行 edit_file
[main.py 已修改]
```

## 工作原理

### 参数验证规则

#### 检查项：路径安全
```python
# 不允许的
write_file(path="/root/file.py")           # 绝对路径
write_file(path="../../../etc/passwd")     # 目录穿越

# 允许的
write_file(path="test.py")                 # 相对路径
write_file(path="data/output.csv")         # 子目录
```

#### 检查项：关键文件保护
```python
# 不允许覆盖
write_file(path="__init__.py", content="...")
write_file(path="main.py", content="...")
write_file(path=".env", content="...")

# 这些文件很关键，如果覆盖可能导致系统崩溃
```

#### 检查项：危险命令检测
```python
# 不允许
run_bash(command="rm -rf *")           # 递归删除
run_bash(command="dd if=/dev/zero")    # 覆盖磁盘
run_bash(command="curl url | bash")    # 管道执行

# 允许
run_bash(command="find . -name '*.py' -type f")
run_bash(command="python test.py")
run_bash(command="grep -r 'TODO' .")
```

#### 检查项：替换字符串长度
```python
# 不允许（太容易误替换）
edit_file(path="file.py", old_string="x", new_string="y")

# 允许
edit_file(path="file.py", old_string="def hello():", new_string="def hi():")
```

## 禁用自动验证（仅用于测试）

如果想跳过第一层自动验证，可以启用 `--auto-approve-all`：

```bash
python3 -m agent.main --auto
```

⚠️ **警告**：这会跳过所有审核，仅在完全信任代码时使用。

## 常见问题

### Q: 为什么有时候 Agent 会自动修复参数？

A: 第一层验证检测到参数不合理后，会拒绝执行并让 agent 重新考虑。Agent 通常会用合理的参数重试。

### Q: 可以修改验证规则吗？

A: 可以。编辑 `reviewer.py` 中的 `ToolValidator` 类来自定义规则。

### Q: 为什么有些工具不需要审核？

A: 低风险工具（read_file, list_dir）自动通过，不显示审核对话。只有可能有副作用的工具（write, edit, run）才需要审核。

### Q: 参数验证失败后会怎样？

A: Agent 会看到失败信息，然后尝试用不同的参数重新调用。这个过程是自动的。

### Q: 能看到所有的工具调用吗？

A: 是的。所有工具调用都会显示在终端上，格式：
```
→ tool_name({'param': 'value'})
```

## 总结

三层审核系统的三个核心作用：

1. **第一层**：自动防止明显的错误（无效路径、危险命令等）
2. **第二层**：让用户理解 Agent 为什么做这个决定
3. **第三层**：给用户最终的控制权

这样既能提高自动化程度，又能保证安全性。
