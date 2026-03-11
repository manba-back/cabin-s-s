#!/usr/bin/env python3
"""测试模块导入"""

import sys
print(f"Python版本: {sys.version}")
print(f"Python路径: {sys.executable}")
print()

# 测试导入各模块
modules_to_test = [
    ("sqlite3", "SQLite数据库"),
    ("asyncio", "异步IO"),
    ("tkinter", "GUI界面"),
]

print("测试内置模块:")
for module_name, description in modules_to_test:
    try:
        __import__(module_name)
        print(f"  ✓ {module_name} ({description})")
    except ImportError as e:
        print(f"  ✗ {module_name} ({description}): {e}")

print()

# 测试第三方模块
third_party_modules = [
    ("websockets", "WebSocket"),
    ("bleak", "蓝牙BLE"),
    ("pylsl", "LSL数据流"),
]

print("测试第三方模块:")
for module_name, description in third_party_modules:
    try:
        __import__(module_name)
        print(f"  ✓ {module_name} ({description})")
    except ImportError as e:
        print(f"  ✗ {module_name} ({description}): {e}")

print()

# 测试项目模块
project_modules = [
    ("database", "数据库模块"),
    ("websocket_server", "WebSocket模块"),
    ("bluetooth", "蓝牙模块"),
    ("lsl_stream", "LSL模块"),
    ("gui", "GUI模块"),
]

print("测试项目模块:")
for module_name, description in project_modules:
    try:
        __import__(module_name)
        print(f"  ✓ {module_name} ({description})")
    except ImportError as e:
        print(f"  ✗ {module_name} ({description}): {e}")

print()
print("测试完成!")
