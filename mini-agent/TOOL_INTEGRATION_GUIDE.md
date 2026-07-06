# 工具集成指南：MCP 替代方案

## 概述

由于 DeepSeek API 不支持 MCP 协议，我们实现了一个灵活的工具加载系统，可以：

1. **加载本地工具模块** - 用 Python 编写的工具包
2. **集成网络 API** - 将 HTTP API 包装为工具
3. **支持第三方库** - 集成别人开发的 Python 工具包

```
┌─────────────────────────────────┐
│  MCP（仅支持 Claude API）        │
├─────────────────────────────────┤
│  工具加载系统（支持 DeepSeek）   │
│  ├─ 本地工具模块               │
│  ├─ HTTP API 包装               │
│  └─ 第三方 Python 包            │
└─────────────────────────────────┘
```

## 快速开始

### 1. 启用工具加载

在 `loop.py` 中修改：

```python
from . import tool_loader

# 初始化工具注册表
registry = tool_loader.get_registry()
registry.register_local_tools("core", "agent.tools")
registry.register_local_tools("examples", "agent.example_tools")

# 获取所有工具
all_tools = registry.get_all_tools()
```

### 2. 添加新工具

有三种方式添加工具：

#### 方式 1：本地 Python 模块（推荐）

创建 `my_tools.py`：

```python
# 定义工具 schema
TOOLS = [
    {
        "name": "translate",
        "description": "翻译文本",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "target_language": {"type": "string", "enum": ["en", "zh", "es"]}
            },
            "required": ["text", "target_language"]
        }
    }
]

# 实现工具
def _translate(text: str, target_language: str) -> str:
    """简单的翻译工具"""
    # 实际实现：调用翻译 API 或库
    return f"[{target_language}] {text}"

# 分发表
_DISPATCH = {
    "translate": _translate,
}
```

然后在代码中注册：

```python
registry = tool_loader.get_registry()
registry.register_local_tools("translation", "my_tools")
```

#### 方式 2：API 工具（无需编程）

在配置文件中：

```yaml
api_tools:
  - name: "translation_api"
    config:
      tools:
        - name: "translate"
          description: "翻译文本"
          endpoint: "https://api.translation.example.com/translate"
          method: "POST"
          params:
            - text
            - target_language
```

#### 方式 3：第三方库

如果想用别人开发的库（比如 LangChain 的工具）：

```python
# 方案 A：直接导入
from langchain.tools import Tool

# 方案 B：包装为标准格式
my_tools = [
    Tool(name="...", description="...", func=...)
]

# 方案 C：用 tool_loader 加载
registry.register_local_tools("langchain", "langchain_tools")
```

## 详细使用指南

### 完整的工具定义示例

```python
# tools/nlp_tools.py

# 1️⃣  定义工具 schema（给 LLM 看）
TOOLS = [
    {
        "name": "tokenize",
        "description": "将文本分词",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "description": "要分词的文本"
                },
                "language": {
                    "type": "string",
                    "enum": ["en", "zh", "es"],
                    "description": "语言代码"
                }
            },
            "required": ["text", "language"]
        }
    },
    {
        "name": "sentiment_analysis",
        "description": "分析文本的情感",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"}
            },
            "required": ["text"]
        }
    }
]

# 2️⃣  实现工具
def _tokenize(text: str, language: str = "en") -> str:
    """分词实现"""
    if language == "en":
        tokens = text.split()
    elif language == "zh":
        import jieba
        tokens = list(jieba.cut(text))
    else:
        tokens = text.split()

    return "\n".join(tokens)


def _sentiment_analysis(text: str) -> str:
    """情感分析实现"""
    from textblob import TextBlob

    blob = TextBlob(text)
    polarity = blob.sentiment.polarity

    if polarity > 0.1:
        sentiment = "积极"
    elif polarity < -0.1:
        sentiment = "消极"
    else:
        sentiment = "中立"

    return f"情感：{sentiment}（分数：{polarity:.2f}）"


# 3️⃣  分发表
_DISPATCH = {
    "tokenize": _tokenize,
    "sentiment_analysis": _sentiment_analysis,
}
```

### 配置文件完整示例

```yaml
# tools_config.yaml

# 核心工具
local_tools:
  - name: "core"
    module: "agent.tools"

  - name: "nlp"
    module: "agent.nlp_tools"

  - name: "examples"
    module: "agent.example_tools"

# API 工具
api_tools:
  - name: "weather"
    config:
      tools:
        - name: "get_weather"
          description: "获取天气预报"
          endpoint: "https://api.open-meteo.com/v1/forecast"
          method: "GET"
          params:
            - latitude
            - longitude
            - temperature_unit

  - name: "translation"
    config:
      tools:
        - name: "translate"
          description: "翻译文本"
          endpoint: "https://api.mymemory.translated.net/get"
          method: "GET"
          params:
            - q
            - langpair

  - name: "geocoding"
    config:
      tools:
        - name: "get_coordinates"
          description: "获取地名坐标"
          endpoint: "https://geocoding-api.open-meteo.com/v1/search"
          method: "GET"
          params:
            - name
            - language
```

### 在 agent 中使用

修改 `loop.py`：

```python
from . import tool_loader

class AgentLoop:
    def __init__(self):
        # 初始化工具
        self.registry = tool_loader.get_registry()
        self._load_tools_from_config()

    def _load_tools_from_config(self):
        """从配置文件加载工具"""
        try:
            tool_loader.init_tools_from_config("tools_config.yaml")
        except FileNotFoundError:
            # 如果没有配置文件，用默认工具
            self.registry.register_local_tools("core", "agent.tools")

    def get_available_tools(self):
        """获取可用的工具定义"""
        return self.registry.get_all_tools()

    def execute_tool(self, tool_name: str, tool_input: dict):
        """执行工具"""
        return self.registry.execute_tool(tool_name, tool_input)

    def list_tools(self):
        """列出所有可用工具"""
        self.registry.list_tools()


# 在 run_turn 中使用
def run_turn(messages: list, approve, on_event):
    loop = AgentLoop()

    # 传递工具给 LLM
    openai_tools = _convert_tools_to_openai_format(
        loop.get_available_tools()
    )

    # 执行工具时
    output, is_error = loop.execute_tool(tool_name, tool_input)
```

## 实际例子

### 例子 1：添加 GitHub 工具

```python
# tools/github_tools.py

import requests

TOOLS = [
    {
        "name": "search_github_repo",
        "description": "在 GitHub 上搜索仓库",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "搜索关键词"},
                "language": {"type": "string", "description": "编程语言"}
            },
            "required": ["query"]
        }
    }
]

def _search_github_repo(query: str, language: str = None) -> str:
    """搜索 GitHub 仓库"""
    url = "https://api.github.com/search/repositories"
    params = {"q": query, "sort": "stars"}

    if language:
        params["q"] += f" language:{language}"

    response = requests.get(url, params=params)
    data = response.json()

    if "items" not in data:
        return "未找到仓库"

    results = []
    for repo in data["items"][:5]:
        results.append(
            f"📦 {repo['name']}\n"
            f"   描述：{repo['description']}\n"
            f"   ⭐ {repo['stargazers_count']} stars\n"
            f"   URL: {repo['html_url']}"
        )

    return "\n\n".join(results)

_DISPATCH = {
    "search_github_repo": _search_github_repo,
}
```

### 例子 2：组合多个工具

```python
你 › 用自然语言处理分析这段文本的情感，然后翻译成中文

Agent 的流程：
  1. 调用 sentiment_analysis
  2. 分析结果：积极（0.85）
  3. 调用 translate（文本 + 目标语言）
  4. 翻译结果：[中文] ...
  5. 整合回复给用户
```

## 工具来源对比

| 来源 | 优点 | 缺点 | 用途 |
|------|------|------|------|
| **本地模块** | 灵活，可编写复杂逻辑 | 需要编程 | 核心功能 |
| **API 工具** | 无需编程，配置即可 | 依赖网络，可能有延迟 | 第三方服务 |
| **Python 包** | 社区资源丰富 | 需要理解包的 API | 特定领域 |

## 常见的公开 API

可以直接在配置中使用：

### 天气类
- Open-Meteo (免费)：https://open-meteo.com/
- OpenWeatherMap：https://openweathermap.org/api

### 翻译类
- MyMemory (免费)：https://mymemory.translated.net/
- Google Translate：https://cloud.google.com/translate

### 搜索类
- SerpAPI：https://serpapi.com/
- 必应搜索：https://www.bing.com/api

### 地理类
- Nominatim (免费)：https://nominatim.org/
- Open-Meteo Geocoding：https://open-meteo.com/

### 数据类
- JSONPlaceholder (测试)：https://jsonplaceholder.typicode.com/
- PokéAPI (免费)：https://pokeapi.co/

## 完整工作流

```
配置文件 (tools_config.yaml)
  ↓
tool_loader.ToolRegistry
  ├─ LocalToolsSource (本地模块)
  ├─ APIToolsSource (HTTP API)
  └─ PythonPackageToolsSource (第三方包)
  ↓
registry.get_all_tools() → 工具定义列表
  ↓
openai_tools (转换为 OpenAI 格式)
  ↓
LLM 看到可用工具，选择使用
  ↓
registry.execute_tool(name, input)
  ↓
工具结果 → 回传给 LLM
```

## 安全考虑

### API 工具的安全性

- ✅ **URL 验证**：确保 endpoint 是你信任的
- ✅ **参数检查**：validate_tool_input() 检查参数
- ✅ **超时限制**：API 调用有 10 秒超时
- ⚠️ **API Key**：敏感信息用环境变量存储

### 本地工具的安全性

- ✅ **沙箱限制**：工具只能访问 WORKSPACE 目录
- ✅ **命令检查**：run_bash 工具有危险命令黑名单
- ⚠️ **代码审查**：加载第三方代码前要审查

## 故障排除

### 问题：工具加载失败

```
❌ 加载工具来源 my_tools 失败：ModuleNotFoundError
```

解决：
```bash
# 检查模块是否存在
python -c "import my_tools"

# 检查 PYTHONPATH
export PYTHONPATH=$PYTHONPATH:$(pwd)
```

### 问题：API 超时

```
错误：请求超时
```

解决：
- 检查网络连接
- 检查 API 端点是否正确
- 增加超时时间（修改 timeout 参数）

### 问题：API 返回错误

```
错误：状态码 401
```

解决：
- 检查 API Key 是否正确
- 检查请求格式是否符合 API 规范
- 查看 API 文档

## 与 MCP 的对比

| 特性 | MCP (Claude) | 我们的系统 (DeepSeek) |
|------|------------|-------------------|
| 原生支持 | ✓ | ✗ |
| 本地工具 | ✓ | ✓ |
| API 工具 | ✗ | ✓ |
| 配置化 | ✗ | ✓ |
| 灵活性 | 中等 | 高 |
| 学习成本 | 中等 | 低 |

## 总结

这个工具加载系统提供了 MCP 的替代方案：

1. **支持多种工具来源** - 本地、API、第三方包
2. **配置化管理** - YAML 文件即可配置
3. **易于扩展** - 添加新工具无需改代码
4. **深度集成** - 与三层审核系统完全配合

想添加新工具吗？参考上面的示例，创建你自己的工具包！
