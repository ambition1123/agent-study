#!/usr/bin/env python3
"""
天气工具集成测试脚本

运行方式：
  python3 test_weather_api.py

这个脚本展示如何：
1. 直接调用天气工具
2. 注册和使用工具加载器
3. 查询各个城市的天气
"""

import sys
import json

# 添加项目路径
sys.path.insert(0, '/Users/admin/Documents/claude/mini-agent')

from agent import weather_tools, tool_loader

# 颜色代码
GREEN = "\033[32m"
CYAN = "\033[36m"
YELLOW = "\033[33m"
RESET = "\033[0m"


def test_direct_call():
    """直接调用工具测试"""
    print(f"\n{GREEN}【直接调用工具】{RESET}\n")

    # 测试 1：搜索城市
    print(f"{CYAN}1️⃣ 搜索城市{RESET}")
    print("查询：北京")
    result, error = weather_tools.execute("search_location", {
        "city": "Beijing",
        "language": "zh"
    })
    print(result)

    # 从结果中提取坐标（北京）
    beijing_lat, beijing_lon = 39.93, 116.41

    # 测试 2：当前天气
    print(f"\n{CYAN}2️⃣ 获取当前天气{RESET}")
    print(f"城市：北京 ({beijing_lat}, {beijing_lon})")
    result, error = weather_tools.execute("get_current_weather", {
        "latitude": beijing_lat,
        "longitude": beijing_lon,
        "temperature_unit": "celsius",
        "timezone": "Asia/Shanghai"
    })
    print(result)

    # 测试 3：7 天预报
    print(f"\n{CYAN}3️⃣ 获取 7 天预报{RESET}")
    print(f"城市：北京")
    result, error = weather_tools.execute("get_forecast", {
        "latitude": beijing_lat,
        "longitude": beijing_lon,
        "temperature_unit": "celsius",
        "timezone": "Asia/Shanghai"
    })
    print(result)


def test_with_registry():
    """使用工具加载器测试"""
    print(f"\n{GREEN}【使用工具加载器】{RESET}\n")

    # 初始化工具注册表
    registry = tool_loader.get_registry()

    print(f"{CYAN}注册工具来源...{RESET}")
    registry.register_local_tools("weather", "agent.weather_tools")
    registry.register_local_tools("core", "agent.tools")

    print(f"\n{CYAN}列出所有可用工具：{RESET}")
    registry.list_tools()

    # 执行工具
    print(f"\n{CYAN}执行工具：search_location{RESET}")
    output, is_error = registry.execute_tool("search_location", {
        "city": "Tokyo"
    })
    print(output)

    # 从结果提取坐标（东京）
    tokyo_lat, tokyo_lon = 35.68, 139.69

    print(f"\n{CYAN}执行工具：get_current_weather{RESET}")
    output, is_error = registry.execute_tool("get_current_weather", {
        "latitude": tokyo_lat,
        "longitude": tokyo_lon,
        "temperature_unit": "celsius"
    })
    print(output)


def test_interactive():
    """交互式测试：让用户输入城市"""
    print(f"\n{GREEN}【交互式测试】{RESET}\n")

    cities = [
        ("北京", "Beijing"),
        ("上海", "Shanghai"),
        ("纽约", "New York"),
        ("伦敦", "London"),
        ("东京", "Tokyo"),
    ]

    print(f"{CYAN}可用的城市：{RESET}")
    for i, (cn, en) in enumerate(cities, 1):
        print(f"  {i}. {cn} ({en})")

    try:
        choice = input(f"\n{YELLOW}选择城市编号 (1-5)，或输入自定义城市名：{RESET} ").strip()

        if choice.isdigit() and 1 <= int(choice) <= len(cities):
            city_name = cities[int(choice) - 1][1]
        else:
            city_name = choice

        print(f"\n{CYAN}搜索 {city_name}...{RESET}")
        result, _ = weather_tools.execute("search_location", {"city": city_name})
        print(result)

        # 让用户输入坐标
        try:
            lat = float(input(f"\n{YELLOW}输入纬度：{RESET} "))
            lon = float(input(f"{YELLOW}输入经度：{RESET} "))

            print(f"\n{CYAN}获取当前天气 ({lat}, {lon})...{RESET}")
            result, _ = weather_tools.execute("get_current_weather", {
                "latitude": lat,
                "longitude": lon,
                "temperature_unit": "celsius"
            })
            print(result)

            print(f"\n{CYAN}获取 7 天预报...{RESET}")
            result, _ = weather_tools.execute("get_forecast", {
                "latitude": lat,
                "longitude": lon,
                "temperature_unit": "celsius"
            })
            print(result)

        except ValueError:
            print(f"{YELLOW}⚠️ 坐标格式错误，跳过天气查询{RESET}")

    except KeyboardInterrupt:
        print(f"\n\n{YELLOW}已退出{RESET}")


def main():
    """主函数"""
    print(f"{GREEN}{'='*60}")
    print(f"天气工具集成测试（Open-Meteo API）")
    print(f"{'='*60}{RESET}")

    print(f"\n{YELLOW}这个脚本演示如何集成和使用真实的 API{RESET}")

    print("\n请选择测试模式：")
    print("  1. 直接调用工具")
    print("  2. 使用工具加载器")
    print("  3. 交互式测试")
    print("  4. 运行全部")

    try:
        choice = input(f"\n{YELLOW}选择 (1-4)：{RESET} ").strip()

        if choice == "1":
            test_direct_call()
        elif choice == "2":
            test_with_registry()
        elif choice == "3":
            test_interactive()
        elif choice == "4":
            test_direct_call()
            test_with_registry()
            test_interactive()
        else:
            print("❌ 无效选择")

    except KeyboardInterrupt:
        print(f"\n\n{YELLOW}已退出{RESET}")
    except Exception as e:
        print(f"\n{YELLOW}❌ 错误：{e}{RESET}")


if __name__ == "__main__":
    main()
