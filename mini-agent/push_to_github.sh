#!/bin/bash
# 将项目推送到 GitHub 的脚本

# 颜色代码
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== 推送项目到 GitHub ===${NC}\n"

# 检查必要的命令
if ! command -v git &> /dev/null; then
    echo -e "${YELLOW}❌ 未安装 git${NC}"
    exit 1
fi

# 配置 git 信息
echo -e "${BLUE}1️⃣ 配置 git 信息${NC}"
git config --global user.name "admin" 2>/dev/null || echo "用户名已设置"
git config --global user.email "cja.china@gmail.com" 2>/dev/null || echo "邮箱已设置"
echo -e "${GREEN}✓ Git 信息已配置${NC}\n"

# 初始化 git 仓库
if [ ! -d .git ]; then
    echo -e "${BLUE}2️⃣ 初始化 git 仓库${NC}"
    git init
    echo -e "${GREEN}✓ Git 仓库已初始化${NC}\n"
else
    echo -e "${GREEN}✓ Git 仓库已存在${NC}\n"
fi

# 添加文件
echo -e "${BLUE}3️⃣ 添加文件${NC}"
git add .
echo -e "${GREEN}✓ 文件已添加${NC}\n"

# 查看状态
echo -e "${BLUE}4️⃣ 检查状态${NC}"
git status
echo ""

# 创建提交
echo -e "${BLUE}5️⃣ 创建提交${NC}"
git commit -m "Initial commit: mini-agent framework

Features:
- AI agent with planning and execution modes
- Three-layer safety review system (validation, explanation, approval)
- Extensible tool loading system (local, API, packages)
- Weather API integration (Open-Meteo)
- Streaming output for real-time responses
- Task planning with user review and modification
- Support for complex multi-step tasks

Architecture:
- Planning system with user interactive review
- Tool validator with regex-based safety checks
- Workflow orchestration with multiple agents
- Modular tool system for easy extension

Tools included:
- Core file operations (read, write, edit, list_dir)
- Weather tools (search location, current weather, forecast)
- Example tools for demonstration
- Plan execution and reflection

See README.md for documentation and PLANNING_GUIDE.md for usage examples.

Co-Authored-By: Claude Haiku 4.5 <noreply@anthropic.com>" 2>/dev/null

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ 提交已创建${NC}\n"
else
    echo -e "${YELLOW}⚠️ 没有新文件需要提交（或已提交过）${NC}\n"
fi

# 提示用户后续步骤
echo -e "${BLUE}6️⃣ 后续步骤${NC}"
echo -e "${YELLOW}请按以下步骤完成推送：${NC}\n"
echo "1️⃣ 访问 https://github.com/new 创建新仓库"
echo "   仓库名: mini-agent"
echo ""
echo "2️⃣ 复制以下命令并在终端运行："
echo ""
echo "   # 替换 YOUR_USERNAME 为你的 GitHub 用户名"
echo "   git remote add origin https://github.com/YOUR_USERNAME/mini-agent.git"
echo "   git branch -M main"
echo "   git push -u origin main"
echo ""
echo -e "${YELLOW}提示：${NC}"
echo "- 第一次推送时需要输入 GitHub 账户信息"
echo "- 推荐使用 Personal Access Token 而不是密码"
echo "- Token 获取地址: https://github.com/settings/tokens"
echo ""
echo -e "${GREEN}准备就绪！${NC}"
