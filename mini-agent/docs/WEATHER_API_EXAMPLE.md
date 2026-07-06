# 天气 API 集成示例

## 概述

这个例子展示如何集成一个真实的 API（Open-Meteo 天气 API）到你的 agent 系统中。

### Open-Meteo API 的优势

- ✅ **完全免费** - 无需注册和 API Key
- ✅ **无限请求** - 没有速率限制
- ✅ **高精度** - 气象数据准确可靠
- ✅ **快速响应** - 全球 CDN 节点
- ✅ **丰富的数据** - 当前天气、预报、历史数据等

官网：https://open-meteo.com

## 集成步骤

### 1️⃣ 创建工具模块

创建 `agent/weather_tools.py`：

```python
TOOLS = [
    {
        "name": "search_location",
        "description": "搜索城市，获取坐标",
        ...
    },
    {
        "name": "get_current_weather",
        "description": "获取当前天气",
        ...
    },
    {
        "name": "get_forecast",
        "description": "获取 7 天预报",
        ...
    }
]

_DISPATCH = {
    "search_location": _search_location,
    "get_current_weather": _get_current_weather,
    "get_forecast": _get_forecast,
}
```

### 2️⃣ 注册工具

在 `tools_config.yaml` 中：

```yaml
local_tools:
  - name: "weather_tools"
    module: "agent.weather_tools"
```

### 3️⃣ 在代码中加载

在 `loop.py` 中：

```python
from . import tool_loader

registry = tool_loader.get_registry()
registry.register_local_tools("weather", "agent.weather_tools")

tools = registry.get_all_tools()
# 传递给 LLM
```

## 工具详解

### 工具 1：search_location

**搜索城市，获取坐标和时区**

```
输入：
  city: "Shanghai"
  language: "en"

输出：
  【找到的城市】
  [1] Shanghai, China
      坐标：(31.23, 121.47) | 时区：Asia/Shanghai
  [2] Shanghai, United States
      坐标：(-73.76, -72.78) | 时区：America/New_York
  ...
```

**参数：**
- `city` (必需) - 城市名称，支持中英文
- `language` (可选) - 返回语言，默认 'en'

**返回：**
- 城市列表（名称、国家、坐标、时区）

### 工具 2：get_current_weather

**获取当前天气**

```
输入：
  latitude: 31.23
  longitude: 121.47
  temperature_unit: "celsius"
  timezone: "Asia/Shanghai"

输出：
  【当前天气】
  
  📍 坐标：(31.23, 121.47)
  🕐 时间：2024-07-06T14:30
  🌡️  温度：28.5°C
  🌡️  体感温度：30.2°C
  💧 湿度：65%
  💨 风速：12.3 km/h
  ☁️  天气：⛅ 部分多云
```

**参数：**
- `latitude` (必需) - 纬度
- `longitude` (必需) - 经度
- `temperature_unit` (可选) - 'celsius' 或 'fahrenheit'，默认摄氏度
- `timezone` (可选) - 时区，默认自动检测

**返回：**
- 当前天气信息（温度、湿度、风速、天气描述）

### 工具 3：get_forecast

**获取 7 天预报**

```
输入：
  latitude: 31.23
  longitude: 121.47
  temperature_unit: "celsius"

输出：
  【7 天天气预报】
  📍 坐标：(31.23, 121.47)
  
  周一 (2024-07-06)
    ⛅ 部分多云
    🌡️  22°C ~ 28°C
    💧 降水：0.5mm
    💨 最大风速：15.2km/h
  
  周二 (2024-07-07)
    🌧️ 中雨
    🌡️  20°C ~ 25°C
    💧 降水：12.3mm
    💨 最大风速：20.1km/h
  ...
```

**参数：**
- `latitude` (必需) - 纬度
- `longitude` (必需) - 经度
- `temperature_unit` (可选) - 温度单位
- `timezone` (可选) - 时区

**返回：**
- 7 天预报（日期、天气、温度范围、降水、风速）

## 使用示例

### 示例 1：查询单个城市的天气

```
你 › 上海今天的天气怎么样？

Agent 的流程：
  1. 调用 search_location("上海")
  2. 获得坐标：(31.23, 121.47)
  3. 调用 get_current_weather(31.23, 121.47, timezone="Asia/Shanghai")
  4. 返回当前天气信息

输出：
  根据最新数据，上海今天的天气：
  
  当前温度：28.5°C（体感 30°C）
  天气状况：⛅ 部分多云
  湿度：65%
  风速：12.3 km/h
```

### 示例 2：对比多个城市

```
你 › 对比北京和上海这周的天气

Agent 的流程：
  1. 搜索北京坐标
  2. 搜索上海坐标
  3. 分别获取两个城市的 7 天预报
  4. 整合对比信息

输出：
  【北京 vs 上海 7 日天气对比】
  
  北京：
    周一 20°C~28°C ⛅ 部分多云
    周二 18°C~26°C 🌧️ 小雨
    ...
  
  上海：
    周一 22°C~30°C ⛅ 部分多云
    周二 20°C~25°C 🌧️ 中雨
    ...
  
  总结：北京温度较低，上海降水较多
```

### 示例 3：多步骤规划（结合规划系统）

```
你 › plan
✓ 规划模式已启用

你 › 帮我规划一个周末出行，需要：
    1. 查询目的地（北京）的天气
    2. 根据天气给出装备建议
    3. 生成行程计划

【规划阶段】
  task_1: 查询北京 7 天天气
  task_2: 根据天气分析衣着装备
  task_3: 制定户外活动计划

你 › a  # 接受计划

【执行】
  ▶ task_1: 调用 search_location → get_forecast
  ▶ task_2: 分析天气数据
  ▶ task_3: 生成计划
```

## 测试工具

### 方法 1：运行测试脚本

```bash
cd /Users/admin/Documents/claude/mini-agent

# 运行测试脚本
python3 test_weather_api.py

# 选择：1（直接调用）
```

### 方法 2：在 agent 中测试

```bash
python3 -m agent.main --auto

你 › 查询 Shanghai 的天气
```

### 方法 3：在 Python 中测试

```python
from agent import weather_tools

# 直接调用
result, error = weather_tools.execute("search_location", {
    "city": "Beijing"
})
print(result)
```

## API 响应时间

- **search_location** - 50-100ms
- **get_current_weather** - 100-200ms
- **get_forecast** - 100-200ms

API 在全球有多个节点，通常非常快。

## 添加更多天气数据

Open-Meteo 还支持其他数据，可以轻松扩展：

```python
# 添加新工具：获取紫外线指数
{
    "name": "get_uv_index",
    "description": "获取紫外线指数",
    "params": {
        "latitude": float,
        "longitude": float,
        "timezone": str
    }
}

# 添加新工具：获取历史天气
{
    "name": "get_historical_weather",
    "description": "获取历史天气数据",
    "params": {
        "latitude": float,
        "longitude": float,
        "start_date": str,  # YYYY-MM-DD
        "end_date": str
    }
}
```

## 与其他 API 集成

按照相同的方式，你可以集成：

### 翻译 API
```python
# My Memory (免费，无需 Key)
# https://mymemory.translated.net/
```

### 搜索 API
```python
# SerpAPI
# 需要 API Key，但有免费额度
```

### 地图 API
```python
# Nominatim (免费地名地址反向编码)
# https://nominatim.org/
```

## 常见问题

### Q: 需要注册吗？
A: 不需要。Open-Meteo 完全免费，无需注册。

### Q: 有速率限制吗？
A: 没有。你可以随意请求，没有限制。

### Q: 数据准确性？
A: Open-Meteo 使用欧洲中期天气预报中心（ECMWF）和美国全球预报系统（GFS）的数据，准确性很高。

### Q: 支持多少个城市？
A: 支持全球所有城市。搜索 API 包含数百万个地点。

### Q: 可以离线使用吗？
A: 不行，需要网络连接。但可以缓存数据。

## 总结

这个例子展示了如何：

1. ✅ 使用免费的公开 API
2. ✅ 创建可复用的工具模块
3. ✅ 集成到工具加载系统
4. ✅ 在 agent 中使用
5. ✅ 与规划系统结合

你现在可以按照同样的方式集成其他 API！
