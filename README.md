# Cabin Biosignal System

生理信号采集系统 - 基于Python的CS（采集计算机）桌面应用程序

## 系统架构

```
CT (Cabin-Tablet/控制平板) ←→ WebSocket ←→ CS (Cabin-Server/Windows桌面端) ←→ 蓝牙BLE ←→ CD (Cabin-Device/耳机设备)
                                                              ↓
                                                        SQLite数据库
```

## 功能特性

1. **WebSocket通信**：接收CT发送的命令（准备、开始、暂停、标记、停止）
2. **蓝牙设备管理**：扫描、连接、采集生理信号设备数据
3. **LSL数据流**：通过Lab Streaming Layer协议广播数据
4. **本地数据存储**：使用SQLite数据库存储被试信息、实验配置和原始数据
5. **GUI界面**：基于tkinter的桌面应用程序界面

## 安装

### 环境要求

- Python 3.10+
- Windows 10/11
- 蓝牙适配器（支持BLE）

### 安装依赖

```bash
pip install -r requirements.txt
```

### 运行程序

#### 命令行模式

```bash
python main.py
```

#### GUI模式

```bash
python main.py --gui
```

## 使用说明

### 1. 启动系统

运行程序后，WebSocket服务器会自动启动，监听端口8765。

### 2. 连接蓝牙设备

- 点击"扫描设备"按钮搜索附近的蓝牙设备
- 选择设备并点击"连接设备"
- 等待设备连接成功

### 3. 准备实验

- 输入被试ID
- 选择实验协议
- 点击"准备实验"按钮

### 4. 开始采集

- 点击"开始实验"按钮开始数据采集
- 数据会自动保存到SQLite数据库
- 同时通过LSL协议广播数据

### 5. 添加标记

在实验过程中，可以点击"添加标记"按钮添加事件标记。

### 6. 停止实验

点击"停止实验"按钮结束当前实验。

## WebSocket API

### 命令格式

```json
{
  "command": "start",
  "subject_id": "SUB001",
  "protocol": "default",
  "data": {}
}
```

### 支持的命令

- `prepare` - 准备实验
- `start` - 开始实验
- `pause` - 暂停实验
- `resume` - 继续实验
- `marker` - 添加标记
- `stop` - 停止实验
- `scan_devices` - 扫描蓝牙设备
- `connect_device` - 连接蓝牙设备

### 状态反馈

```json
{
  "status": "running",
  "message": "实验已开始",
  "experiment_id": 1,
  "timestamp": 1234567890.123
}
```

## 项目结构

```
cabin-biosignal-system/
├── main.py                 # 主程序入口
├── requirements.txt       # 依赖列表
├── README.md             # 项目说明
├── database/             # 数据库模块
│   ├── __init__.py
│   └── db_manager.py     # SQLite数据库管理
├── websocket_server/     # WebSocket服务器模块
│   ├── __init__.py
│   └── server.py         # WebSocket服务器实现
├── bluetooth/            # 蓝牙设备管理模块
│   ├── __init__.py
│   └── device_manager.py # 蓝牙设备管理
├── lsl_stream/           # LSL数据流模块
│   ├── __init__.py
│   └── outlet.py         # LSL输出流管理
└── gui/                  # GUI界面模块
    ├── __init__.py
    └── main_window.py    # 主窗口界面
```

## 数据库结构

### 表结构

1. **subjects** - 被试信息
2. **experiments** - 实验配置
3. **biosignal_data** - 生物信号数据
4. **event_markers** - 事件标记
5. **device_connections** - 设备连接记录

## 开发计划

- [x] 项目框架搭建
- [x] SQLite数据库模块
- [x] WebSocket服务器模块
- [x] 蓝牙设备管理模块
- [x] LSL数据流模块
- [x] GUI界面模块
- [ ] 数据可视化
- [ ] 数据导出功能
- [ ] 打包为可执行文件

## 许可证

MIT License

## 联系方式

如有问题，请提交Issue或联系开发者。
