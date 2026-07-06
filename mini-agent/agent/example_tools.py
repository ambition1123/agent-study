"""
示例工具模块：展示如何创建自己的工具包

这个文件可以被 tool_loader 加载，或者作为参考创建自己的工具。
"""

import json
import requests
from datetime import datetime


# 工具定义（给 LLM 看的 schema）
TOOLS = [
    {
        "name": "get_current_time",
        "description": "获取当前时间和日期",
        "input_schema": {
            "type": "object",
            "properties": {
                "timezone": {
                    "type": "string",
                    "description": "时区，如 'UTC', 'Asia/Shanghai'，默认 UTC"
                }
            },
            "required": []
        }
    },
    {
        "name": "http_request",
        "description": "发送 HTTP 请求获取网页内容",
        "input_schema": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "要请求的 URL"
                },
                "method": {
                    "type": "string",
                    "enum": ["GET", "POST"],
                    "description": "HTTP 方法"
                },
                "timeout": {
                    "type": "number",
                    "description": "超时时间（秒），默认 10"
                }
            },
            "required": ["url"]
        }
    },
    {
        "name": "json_query",
        "description": "查询 JSON 数据中的字段",
        "input_schema": {
            "type": "object",
            "properties": {
                "json_str": {
                    "type": "string",
                    "description": "JSON 字符串"
                },
                "path": {
                    "type": "string",
                    "description": "JSON 路径，如 'data.user.name'"
                }
            },
            "required": ["json_str", "path"]
        }
    },
    {
        "name": "math_eval",
        "description": "计算数学表达式",
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "数学表达式，如 '2**3 + 4*5'"
                }
            },
            "required": ["expression"]
        }
    }
]


# 工具实现
def _get_current_time(timezone: str = "UTC") -> str:
    """获取当前时间"""
    from datetime import datetime
    import pytz

    try:
        tz = pytz.timezone(timezone)
        now = datetime.now(tz)
        return now.strftime("%Y-%m-%d %H:%M:%S %Z")
    except Exception as e:
        return f"错误：无法获取时间 - {e}"


def _http_request(url: str, method: str = "GET", timeout: int = 10) -> str:
    """发送 HTTP 请求"""
    try:
        if method == "GET":
            response = requests.get(url, timeout=timeout)
        elif method == "POST":
            response = requests.post(url, timeout=timeout)
        else:
            return f"错误：不支持的方法 {method}"

        if response.status_code == 200:
            # 返回前 1000 字符的内容
            content = response.text[:1000]
            return f"状态码：{response.status_code}\n内容：\n{content}"
        else:
            return f"错误：状态码 {response.status_code}"

    except Exception as e:
        return f"错误：请求失败 - {e}"


def _json_query(json_str: str, path: str) -> str:
    """查询 JSON 数据"""
    try:
        data = json.loads(json_str)

        # 解析路径，如 'data.user.name'
        keys = path.split('.')
        for key in keys:
            if isinstance(data, dict):
                data = data.get(key)
            elif isinstance(data, list):
                try:
                    index = int(key)
                    data = data[index]
                except:
                    return f"错误：无法访问索引 {key}"
            else:
                return f"错误：路径 {path} 无效"

        return json.dumps(data, ensure_ascii=False, indent=2)

    except json.JSONDecodeError:
        return "错误：无效的 JSON"
    except Exception as e:
        return f"错误：{e}"


def _math_eval(expression: str) -> str:
    """计算数学表达式"""
    try:
        # 使用 eval（受限于安全考虑）
        # 只允许基本数学操作
        import math

        safe_dict = {
            'pi': math.pi,
            'e': math.e,
            'sqrt': math.sqrt,
            'sin': math.sin,
            'cos': math.cos,
            'tan': math.tan,
            'log': math.log,
            'exp': math.exp,
        }

        result = eval(expression, {"__builtins__": {}}, safe_dict)
        return str(result)

    except Exception as e:
        return f"错误：{e}"


# 实现分发表
_DISPATCH = {
    "get_current_time": _get_current_time,
    "http_request": _http_request,
    "json_query": _json_query,
    "math_eval": _math_eval,
}


def execute(tool_name: str, tool_input: dict) -> tuple:
    """执行工具，返回 (output, is_error)"""
    if tool_name not in _DISPATCH:
        return f"未知工具：{tool_name}", True

    try:
        fn = _DISPATCH[tool_name]
        output = fn(**tool_input)
        return output, False
    except Exception as e:
        return f"错误：{e}", True


# 使用示例
if __name__ == "__main__":
    # 测试工具
    print("【测试工具】\n")

    print("1. 获取时间")
    print(_get_current_time("Asia/Shanghai"))

    print("\n2. 计算表达式")
    print(_math_eval("2**10 + 3*5"))

    print("\n3. 查询 JSON")
    json_data = '{"user": {"name": "Alice", "age": 30}, "items": [1, 2, 3]}'
    print(_json_query(json_data, "user.name"))
    print(_json_query(json_data, "items.1"))
