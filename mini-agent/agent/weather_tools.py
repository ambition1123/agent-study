"""
天气工具模块：集成 Open-Meteo 免费天气 API

API 文档：https://open-meteo.com/en/docs
- 完全免费
- 无需 API Key
- 不需要注册
- 速度快，数据准确
"""

import requests
import json
from datetime import datetime
from typing import Dict, Any


# 工具定义（给 LLM 看的 schema）
TOOLS = [
    {
        "name": "search_location",
        "description": "根据城市名称搜索地理位置，获取坐标和国家信息",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "城市名称，如 'Shanghai', '北京', 'New York'"
                },
                "language": {
                    "type": "string",
                    "description": "返回结果的语言，如 'en', 'zh', 'es'。默认为 'en'",
                    "default": "en"
                }
            },
            "required": ["city"]
        }
    },
    {
        "name": "get_current_weather",
        "description": "获取指定地点的当前天气",
        "input_schema": {
            "type": "object",
            "properties": {
                "latitude": {
                    "type": "number",
                    "description": "纬度"
                },
                "longitude": {
                    "type": "number",
                    "description": "经度"
                },
                "temperature_unit": {
                    "type": "string",
                    "enum": ["celsius", "fahrenheit"],
                    "description": "温度单位，默认摄氏度"
                },
                "timezone": {
                    "type": "string",
                    "description": "时区，如 'UTC', 'Asia/Shanghai'。默认自动检测"
                }
            },
            "required": ["latitude", "longitude"]
        }
    },
    {
        "name": "get_forecast",
        "description": "获取 7 天天气预报",
        "input_schema": {
            "type": "object",
            "properties": {
                "latitude": {
                    "type": "number",
                    "description": "纬度"
                },
                "longitude": {
                    "type": "number",
                    "description": "经度"
                },
                "temperature_unit": {
                    "type": "string",
                    "enum": ["celsius", "fahrenheit"],
                    "description": "温度单位，默认摄氏度"
                },
                "timezone": {
                    "type": "string",
                    "description": "时区，默认自动检测"
                }
            },
            "required": ["latitude", "longitude"]
        }
    }
]


def _search_location(city: str, language: str = "en") -> str:
    """
    搜索城市，获取坐标

    使用 Open-Meteo Geocoding API
    """
    try:
        url = "https://geocoding-api.open-meteo.com/v1/search"
        params = {
            "name": city,
            "count": 5,  # 返回前 5 个结果
            "language": language,
            "format": "json"
        }

        response = requests.get(url, params=params, timeout=10)

        if response.status_code != 200:
            return f"错误：API 返回状态码 {response.status_code}"

        data = response.json()

        if "results" not in data or not data["results"]:
            return f"未找到城市：{city}"

        # 格式化结果
        results = []
        for i, result in enumerate(data["results"][:5], 1):
            location_info = {
                "序号": i,
                "城市": result.get("name", "？"),
                "国家": result.get("country", "？"),
                "州/省": result.get("admin1", ""),
                "纬度": result.get("latitude"),
                "经度": result.get("longitude"),
                "时区": result.get("timezone", "UTC")
            }

            # 格式化输出
            line = (
                f"  [{i}] {location_info['城市']}, {location_info['国家']}"
            )
            if location_info["州/省"]:
                line += f" ({location_info['州/省']})"

            line += f"\n        坐标：({location_info['纬度']}, {location_info['经度']})"
            line += f" | 时区：{location_info['时区']}"

            results.append(line)

        return "【找到的城市】\n" + "\n".join(results) + "\n\n提示：使用上面的坐标来获取天气"

    except Exception as e:
        return f"错误：{e}"


def _get_current_weather(latitude: float, longitude: float,
                         temperature_unit: str = "celsius",
                         timezone: str = "auto") -> str:
    """
    获取当前天气

    使用 Open-Meteo Current Weather API
    """
    try:
        url = "https://api.open-meteo.com/v1/forecast"

        # 映射温度单位
        temp_unit_map = {
            "celsius": "celsius",
            "fahrenheit": "fahrenheit"
        }
        temp_unit = temp_unit_map.get(temperature_unit, "celsius")

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
            "temperature_unit": temp_unit,
            "timezone": timezone,
            "wind_speed_unit": "kmh"
        }

        response = requests.get(url, params=params, timeout=10)

        if response.status_code != 200:
            return f"错误：API 返回状态码 {response.status_code}"

        data = response.json()

        if "current" not in data:
            return "错误：无法获取天气数据"

        current = data["current"]

        # 天气代码转换
        weather_desc = _get_weather_description(current.get("weather_code", 0))

        # 格式化输出
        output = f"""【当前天气】

📍 坐标：({data['latitude']}, {data['longitude']})
🕐 时间：{current.get('time', 'N/A')}
🌡️  温度：{current.get('temperature_2m', 'N/A')}°{temperature_unit[0].upper()}
🌡️  体感温度：{current.get('apparent_temperature', 'N/A')}°{temperature_unit[0].upper()}
💧 湿度：{current.get('relative_humidity_2m', 'N/A')}%
💨 风速：{current.get('wind_speed_10m', 'N/A')} km/h
☁️  天气：{weather_desc}
"""

        return output

    except Exception as e:
        return f"错误：{e}"


def _get_forecast(latitude: float, longitude: float,
                  temperature_unit: str = "celsius",
                  timezone: str = "auto") -> str:
    """
    获取 7 天天气预报

    使用 Open-Meteo Forecast API
    """
    try:
        url = "https://api.open-meteo.com/v1/forecast"

        temp_unit_map = {
            "celsius": "celsius",
            "fahrenheit": "fahrenheit"
        }
        temp_unit = temp_unit_map.get(temperature_unit, "celsius")

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,windspeed_10m_max",
            "temperature_unit": temp_unit,
            "timezone": timezone,
            "wind_speed_unit": "kmh"
        }

        response = requests.get(url, params=params, timeout=10)

        if response.status_code != 200:
            return f"错误：API 返回状态码 {response.status_code}"

        data = response.json()

        if "daily" not in data:
            return "错误：无法获取预报数据"

        daily = data["daily"]
        dates = daily.get("time", [])
        temps_max = daily.get("temperature_2m_max", [])
        temps_min = daily.get("temperature_2m_min", [])
        weather_codes = daily.get("weather_code", [])
        rainfall = daily.get("precipitation_sum", [])
        wind_speed = daily.get("windspeed_10m_max", [])

        # 格式化输出
        unit_symbol = "°C" if temperature_unit == "celsius" else "°F"

        output = f"【7 天天气预报】\n"
        output += f"📍 坐标：({data['latitude']}, {data['longitude']})\n\n"

        for i in range(min(7, len(dates))):
            date = dates[i]
            day_name = _get_day_name(date)

            weather_desc = _get_weather_description(weather_codes[i])
            temp_max = temps_max[i]
            temp_min = temps_min[i]
            rain = rainfall[i]
            wind = wind_speed[i]

            output += f"{day_name} ({date})\n"
            output += f"  {weather_desc}\n"
            output += f"  🌡️  {temp_min}{unit_symbol} ~ {temp_max}{unit_symbol}\n"
            output += f"  💧 降水：{rain}mm\n"
            output += f"  💨 最大风速：{wind}km/h\n\n"

        return output

    except Exception as e:
        return f"错误：{e}"


def _get_weather_description(code: int) -> str:
    """
    根据 WMO 天气代码获取描述

    WMO 天气解释代码：
    https://www.noaa.gov/weather/marine/resources/codes-definitions.html
    """
    weather_codes = {
        0: "☀️ 晴朗",
        1: "🌤️ 主要晴朗",
        2: "⛅ 部分多云",
        3: "☁️ 阴天",
        45: "🌫️ 有雾",
        48: "🌫️ 沉积雾",
        51: "🌧️ 毛毛雨（轻）",
        53: "🌧️ 毛毛雨（中）",
        55: "🌧️ 毛毛雨（重）",
        61: "🌧️ 小雨",
        63: "🌧️ 中雨",
        65: "🌧️ 大雨",
        71: "❄️ 小雪",
        73: "❄️ 中雪",
        75: "❄️ 大雪",
        77: "❄️ 雪粒",
        80: "🌧️ 阵雨（轻）",
        81: "🌧️ 阵雨（中）",
        82: "🌧️ 阵雨（重）",
        85: "❄️ 阵雪",
        86: "❄️ 大阵雪",
        95: "⛈️ 雷暴",
        96: "⛈️ 雷暴+冰雹",
        99: "⛈️ 雷暴+冰雹",
    }

    return weather_codes.get(code, f"未知天气代码：{code}")


def _get_day_name(date_str: str) -> str:
    """根据日期获取星期几"""
    try:
        date = datetime.strptime(date_str, "%Y-%m-%d")
        days = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        return days[date.weekday()]
    except:
        return "？"


# 工具实现分发表
_DISPATCH = {
    "search_location": _search_location,
    "get_current_weather": _get_current_weather,
    "get_forecast": _get_forecast,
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
    print("【天气工具测试】\n")

    # 测试 1：搜索位置
    print("1️⃣ 搜索城市 - Shanghai")
    result, error = execute("search_location", {"city": "Shanghai", "language": "zh"})
    print(result)
    print()

    # 测试 2：获取当前天气（使用 Shanghai 的坐标）
    print("2️⃣ 获取当前天气 - Shanghai (31.23, 121.47)")
    result, error = execute("get_current_weather", {
        "latitude": 31.23,
        "longitude": 121.47,
        "temperature_unit": "celsius",
        "timezone": "Asia/Shanghai"
    })
    print(result)
    print()

    # 测试 3：获取预报
    print("3️⃣ 获取 7 天预报 - Shanghai")
    result, error = execute("get_forecast", {
        "latitude": 31.23,
        "longitude": 121.47,
        "temperature_unit": "celsius",
        "timezone": "Asia/Shanghai"
    })
    print(result)
