"""
工具加载器：从外部来源动态加载工具

支持多种工具来源：
1. 本地工具模块
2. 网络 API 包装
3. 第三方工具库
"""

import json
import importlib
import requests
from typing import Callable, Dict, Any, List


class ToolSource:
    """工具来源的基类"""

    def get_tools(self) -> List[Dict]:
        """返回工具定义列表"""
        raise NotImplementedError

    def get_implementation(self, tool_name: str) -> Callable:
        """返回工具的实现函数"""
        raise NotImplementedError


class LocalToolsSource(ToolSource):
    """从本地 Python 模块加载工具"""

    def __init__(self, module_name: str):
        """
        module_name: 模块路径，如 'my_tools.weather_tools'
        """
        self.module = importlib.import_module(module_name)

    def get_tools(self) -> List[Dict]:
        """从模块的 TOOLS 变量读取工具定义"""
        if hasattr(self.module, 'TOOLS'):
            return self.module.TOOLS
        return []

    def get_implementation(self, tool_name: str) -> Callable:
        """从模块的 _DISPATCH 读取实现"""
        if hasattr(self.module, '_DISPATCH'):
            return self.module._DISPATCH.get(tool_name)
        # 或者直接查找函数
        func_name = f"_{tool_name}"
        if hasattr(self.module, func_name):
            return getattr(self.module, func_name)
        raise ValueError(f"找不到工具实现：{tool_name}")


class APIToolsSource(ToolSource):
    """将网络 API 包装为工具"""

    def __init__(self, api_config: Dict[str, Any]):
        """
        api_config: {
            'tools': [
                {
                    'name': 'weather',
                    'description': '查询天气',
                    'endpoint': 'https://api.weather.com/query',
                    'method': 'GET',
                    'params': ['city', 'units']
                },
                ...
            ]
        }
        """
        self.api_config = api_config

    def get_tools(self) -> List[Dict]:
        """生成工具定义"""
        tools = []
        for tool_cfg in self.api_config.get('tools', []):
            tool_def = {
                "name": tool_cfg['name'],
                "description": tool_cfg.get('description', ''),
                "input_schema": {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            }

            # 为每个参数生成 schema
            for param in tool_cfg.get('params', []):
                tool_def['input_schema']['properties'][param] = {
                    "type": "string",
                    "description": f"参数：{param}"
                }
                tool_def['input_schema']['required'].append(param)

            tools.append(tool_def)

        return tools

    def get_implementation(self, tool_name: str) -> Callable:
        """为工具生成实现函数"""
        # 找到对应的 API 配置
        tool_cfg = None
        for cfg in self.api_config.get('tools', []):
            if cfg['name'] == tool_name:
                tool_cfg = cfg
                break

        if not tool_cfg:
            raise ValueError(f"找不到工具：{tool_name}")

        # 创建 API 调用函数
        def api_call(**kwargs) -> str:
            endpoint = tool_cfg['endpoint']
            method = tool_cfg.get('method', 'GET')

            # 构建请求
            if method == 'GET':
                response = requests.get(endpoint, params=kwargs, timeout=10)
            elif method == 'POST':
                response = requests.post(endpoint, json=kwargs, timeout=10)
            else:
                raise ValueError(f"不支持的方法：{method}")

            # 返回结果
            if response.status_code == 200:
                return json.dumps(response.json(), ensure_ascii=False, indent=2)
            else:
                return f"错误：{response.status_code}\n{response.text}"

        return api_call


class PythonPackageToolsSource(ToolSource):
    """从 Python 第三方包加载工具"""

    def __init__(self, package_name: str, tool_registry_var: str = 'TOOLS'):
        """
        package_name: 包名，如 'langchain_tools'
        tool_registry_var: 工具定义在包中的变量名
        """
        self.package = importlib.import_module(package_name)
        self.tool_registry_var = tool_registry_var

    def get_tools(self) -> List[Dict]:
        """从包中读取工具定义"""
        if hasattr(self.package, self.tool_registry_var):
            return getattr(self.package, self.tool_registry_var)
        return []

    def get_implementation(self, tool_name: str) -> Callable:
        """从包中读取实现"""
        # 假设有 _impl_<tool_name> 函数
        impl_name = f"_impl_{tool_name}"
        if hasattr(self.package, impl_name):
            return getattr(self.package, impl_name)
        raise ValueError(f"找不到实现：{impl_name}")


class ToolRegistry:
    """工具注册表：管理多个工具来源"""

    def __init__(self):
        self.sources: Dict[str, ToolSource] = {}
        self.tools_cache: Dict[str, Dict] = {}
        self.implementations_cache: Dict[str, Callable] = {}

    def register_source(self, name: str, source: ToolSource) -> None:
        """注册一个工具来源"""
        self.sources[name] = source
        print(f"✓ 已注册工具来源：{name}")

    def register_local_tools(self, name: str, module_name: str) -> None:
        """注册本地工具模块"""
        source = LocalToolsSource(module_name)
        self.register_source(name, source)

    def register_api_tools(self, name: str, api_config: Dict) -> None:
        """注册 API 工具"""
        source = APIToolsSource(api_config)
        self.register_source(name, source)

    def get_all_tools(self) -> List[Dict]:
        """获取所有注册的工具定义"""
        all_tools = []

        for source_name, source in self.sources.items():
            try:
                tools = source.get_tools()
                for tool in tools:
                    # 添加来源标记
                    tool['_source'] = source_name
                    all_tools.append(tool)
                    self.tools_cache[tool['name']] = tool
            except Exception as e:
                print(f"❌ 加载工具来源 {source_name} 失败：{e}")

        return all_tools

    def get_implementation(self, tool_name: str) -> Callable:
        """获取工具的实现函数"""
        if tool_name in self.implementations_cache:
            return self.implementations_cache[tool_name]

        # 找到工具的来源
        if tool_name not in self.tools_cache:
            raise ValueError(f"找不到工具：{tool_name}")

        source_name = self.tools_cache[tool_name].get('_source')
        if not source_name:
            raise ValueError(f"工具 {tool_name} 没有来源信息")

        source = self.sources[source_name]

        # 获取实现
        impl = source.get_implementation(tool_name)
        self.implementations_cache[tool_name] = impl

        return impl

    def execute_tool(self, tool_name: str, tool_input: dict) -> tuple:
        """执行工具，返回 (output, is_error)"""
        try:
            impl = self.get_implementation(tool_name)
            output = impl(**tool_input)
            return output, False
        except Exception as e:
            return f"错误：{e}", True

    def list_tools(self) -> None:
        """列出所有可用的工具"""
        tools = self.get_all_tools()
        print(f"\n【可用的工具】共 {len(tools)} 个\n")

        for tool in tools:
            source = tool.get('_source', '？')
            desc = tool.get('description', '无描述')
            print(f"  [{source}] {tool['name']}")
            print(f"      {desc}")


# 全局工具注册表
_tool_registry = ToolRegistry()


def get_registry() -> ToolRegistry:
    """获取全局工具注册表"""
    return _tool_registry


def init_tools_from_config(config_file: str) -> None:
    """从配置文件初始化工具"""
    import yaml

    with open(config_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    registry = get_registry()

    # 加载本地工具
    for local_tool in config.get('local_tools', []):
        try:
            registry.register_local_tools(
                local_tool['name'],
                local_tool['module']
            )
        except Exception as e:
            print(f"❌ 加载本地工具失败：{e}")

    # 加载 API 工具
    for api_tool in config.get('api_tools', []):
        try:
            registry.register_api_tools(
                api_tool['name'],
                api_tool['config']
            )
        except Exception as e:
            print(f"❌ 加载 API 工具失败：{e}")

    print(f"\n✓ 工具初始化完成")
    registry.list_tools()
