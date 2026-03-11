"""
Cabin Biosignal System - 主程序入口

该系统实现CT(控制平板)与CS(采集计算机)之间的通信，
以及CS与CD(生理信号设备)之间的蓝牙数据采集。

主要功能：
1. WebSocket服务器 - 接收CT命令
2. 蓝牙设备管理 - 连接和采集CD数据
3. LSL数据流 - 广播生理信号数据
4. SQLite数据库 - 本地数据存储
5. GUI界面 - 用户交互
"""

import asyncio
import sys
import signal
import logging
import argparse
from typing import Optional
from datetime import datetime

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 导入各模块
from database import DatabaseManager
from websocket_server import WebSocketServer, CommandMessage, StatusMessage
from bluetooth import BluetoothDeviceManager, DeviceCallback, DeviceInfo, BiosignalData
from lsl_stream import LSLOutletManager
from cm_client import CloudUploader, CMConfig


class BiosignalSystem(DeviceCallback):
    """
    生物信号采集系统主类
        整合WebSocket、蓝牙、LSL、数据库和云端上传模块
    """
    
    def __init__(self, port: int = 8765):
        """初始化系统"""
        logger.info("正在初始化 Cabin Biosignal System...")
        
        self.db = DatabaseManager("cabin_biosignal.db")
        self.ws_server = WebSocketServer(host="0.0.0.0", port=port)
        self.bt_manager = BluetoothDeviceManager()
        self.lsl_manager = LSLOutletManager()
        
        # 初始化CM上传器
        cm_config = CMConfig(server_url="http://localhost:8000", offline_mode=False)
        self.cm_uploader = CloudUploader(cm_config, self.db)
        
        # 设置蓝牙回调
        self.bt_manager.set_callback(self)
        
        # 注册WebSocket命令处理器
        self._register_ws_handlers()
        
        # 系统状态
        self.current_experiment_id: Optional[int] = None
        self.current_subject_id: Optional[str] = None
        self.is_recording = False
        self.connected_device: Optional[str] = None
        
        logger.info("系统初始化完成")
    
    def _register_ws_handlers(self):
        """注册WebSocket命令处理器"""
        self.ws_server.register_command_handler("prepare", self._handle_prepare)
        self.ws_server.register_command_handler("start", self._handle_start)
        self.ws_server.register_command_handler("pause", self._handle_pause)
        self.ws_server.register_command_handler("resume", self._handle_resume)
        self.ws_server.register_command_handler("marker", self._handle_marker)
        self.ws_server.register_command_handler("stop", self._handle_stop)
        self.ws_server.register_command_handler("scan_devices", self._handle_scan_devices)
        self.ws_server.register_command_handler("connect_device", self._handle_connect_device)
    
    # ==================== WebSocket命令处理器 ====================
    
    async def _handle_prepare(self, message: CommandMessage):
        """处理准备实验命令"""
        logger.info("收到准备实验命令")
        
        subject_id = message.subject_id
        protocol = message.protocol or "default"
        
        # 检查被试是否存在，不存在则创建
        if not self.db.get_subject(subject_id):
            self.db.add_subject(subject_id, subject_id, 0, "unknown")
        
        # 创建实验
        self.current_experiment_id = self.db.create_experiment(
            subject_id=subject_id,
            protocol=protocol,
            sampling_rate=250,
            channels=8
        )
        self.current_subject_id = subject_id
        
        # 创建LSL流
        self.lsl_manager.create_eeg_stream(
            name=f"Cabin_EEG_{subject_id}",
            channel_count=8,
            sampling_rate=250.0
        )
        self.lsl_manager.create_marker_stream(name=f"Cabin_Markers_{subject_id}")
        
        logger.info(f"实验准备完成: ID={self.current_experiment_id}")
        
        return {
            "experiment_id": self.current_experiment_id,
            "status": "ready"
        }
    
    async def _handle_start(self, message: CommandMessage):
        """处理开始实验命令"""
        logger.info("收到开始实验命令")
        
        if not self.current_experiment_id:
            raise Exception("未准备实验，请先发送prepare命令")
        
        # 标记实验开始
        self.db.start_experiment(self.current_experiment_id)
        self.is_recording = True
        
        # 推送LSL标记
        self.lsl_manager.push_marker("Experiment_Start")
        
        # 发送状态更新
        await self.ws_server.broadcast_status(StatusMessage(
            status="running",
            message="实验已开始",
            experiment_id=self.current_experiment_id
        ))
        
        logger.info(f"实验开始: ID={self.current_experiment_id}")
        
        return {"status": "started"}
    
    async def _handle_pause(self, message: CommandMessage):
        """处理暂停命令"""
        logger.info("收到暂停命令")
        self.is_recording = False
        self.lsl_manager.push_marker("Experiment_Pause")
        
        await self.ws_server.broadcast_status(StatusMessage(
            status="paused",
            message="实验已暂停",
            experiment_id=self.current_experiment_id
        ))
        
        return {"status": "paused"}
    
    async def _handle_resume(self, message: CommandMessage):
        """处理继续命令"""
        logger.info("收到继续命令")
        self.is_recording = True
        self.lsl_manager.push_marker("Experiment_Resume")
        
        await self.ws_server.broadcast_status(StatusMessage(
            status="running",
            message="实验已继续",
            experiment_id=self.current_experiment_id
        ))
        
        return {"status": "resumed"}
    
    async def _handle_marker(self, message: CommandMessage):
        """处理标记命令"""
        marker_value = message.data.get("marker") if message.data else "unknown"
        logger.info(f"收到标记: {marker_value}")
        
        timestamp = datetime.now().timestamp()
        
        # 保存到数据库
        if self.current_experiment_id:
            self.db.save_event_marker(
                experiment_id=self.current_experiment_id,
                timestamp=timestamp,
                marker_type="user",
                marker_value=str(marker_value)
            )
        
        # 推送LSL标记
        self.lsl_manager.push_marker(str(marker_value), timestamp)
        
        return {"status": "marker_recorded", "marker": marker_value}
    
    async def _handle_stop(self, message: CommandMessage):
        """处理停止实验命令"""
        logger.info("收到停止实验命令")
        
        if self.current_experiment_id:
            # 标记实验结束
            self.db.end_experiment(self.current_experiment_id)
            
            # 推送LSL标记
            self.lsl_manager.push_marker("Experiment_Stop")
            
            # 发送状态更新
            await self.ws_server.broadcast_status(StatusMessage(
                status="stopped",
                message="实验已停止",
                experiment_id=self.current_experiment_id
            ))
            
            logger.info(f"实验停止: ID={self.current_experiment_id}")
            
            # 清理
            experiment_id = self.current_experiment_id
            self.current_experiment_id = None
            self.is_recording = False
            
            return {"status": "stopped", "experiment_id": experiment_id}
        
        return {"status": "no_experiment_running"}
    
    async def _handle_scan_devices(self, message: CommandMessage):
        """处理扫描设备命令"""
        logger.info("收到扫描设备命令")
        
        devices = await self.bt_manager.scan_devices(timeout=10.0)
        
        device_list = [d.to_dict() for d in devices]
        
        return {
            "status": "scan_complete",
            "devices": device_list,
            "count": len(device_list)
        }
    
    async def _handle_connect_device(self, message: CommandMessage):
        """处理连接设备命令"""
        device_address = message.data.get("address") if message.data else None
        
        if not device_address:
            raise Exception("未提供设备地址")
        
        logger.info(f"收到连接设备命令: {device_address}")
        
        success = await self.bt_manager.connect_device(device_address)
        
        if success:
            self.connected_device = device_address
            
            # 记录设备连接
            device_info = self.bt_manager.devices.get(device_address)
            if device_info:
                self.db.record_device_connection(
                    device_name=device_info.name,
                    device_address=device_address
                )
        
        return {
            "status": "connected" if success else "failed",
            "device_address": device_address
        }
    
    # ==================== 蓝牙设备回调 ====================
    
    def on_connected(self, device_info: DeviceInfo):
        """设备连接成功回调"""
        logger.info(f"蓝牙设备已连接: {device_info.name}")
        
        # 异步发送状态更新
        asyncio.create_task(self.ws_server.broadcast_status(StatusMessage(
            status="device_connected",
            message=f"设备已连接: {device_info.name}",
            experiment_id=self.current_experiment_id
        )))
    
    def on_disconnected(self, device_info: DeviceInfo):
        """设备断开连接回调"""
        logger.warning(f"蓝牙设备已断开: {device_info.name}")
        self.connected_device = None
        
        # 异步发送状态更新
        asyncio.create_task(self.ws_server.broadcast_status(StatusMessage(
            status="device_disconnected",
            message=f"设备已断开: {device_info.name}",
            experiment_id=self.current_experiment_id
        )))
    
    def on_data_received(self, data: BiosignalData):
        """接收到数据回调"""
        if not self.is_recording or not self.current_experiment_id:
            return
        
        # 保存到数据库
        self.db.save_biosignal_data(
            experiment_id=self.current_experiment_id,
            timestamp=data.timestamp,
            channel_data=data.channel_data
        )
        
        # 推送到LSL
        stream_name = f"Cabin_EEG_{self.current_subject_id}"
        self.lsl_manager.push_sample(stream_name, data.channel_data, data.timestamp)
        
        # 发送实时数据到CT
        asyncio.create_task(self.ws_server.send_realtime_data({
            "timestamp": data.timestamp,
            "channels": data.channel_data,
            "type": data.data_type
        }))
    
    def on_error(self, error: Exception):
        """错误回调"""
        logger.error(f"蓝牙错误: {error}")
    
    # ==================== 系统控制 ====================
    
    async def start(self):
        """启动系统"""
        logger.info("正在启动系统...")
        
        # 启动CM上传器
        await self.cm_uploader.start()
        
        # 启动WebSocket服务器
        await self.ws_server.start()
    
    async def stop(self):
        """停止系统"""
        logger.info("正在停止系统...")
        
        # 停止CM上传器
        await self.cm_uploader.stop()
        
        # 停止WebSocket服务器
        await self.ws_server.stop()
        
        # 断开蓝牙设备
        await self.bt_manager.disconnect_all()
        
        # 销毁LSL流
        self.lsl_manager.destroy_all_streams()
        
        # 关闭数据库
        self.db.close()
        
        logger.info("系统已停止")
    
    async def _serve_forever(self):
        """保持服务运行"""
        await self.start()
        # 保持运行直到被中断
        while True:
            await asyncio.sleep(1)

    def run(self):
        """运行系统（阻塞方式）"""
        try:
            asyncio.run(self._serve_forever())
        except KeyboardInterrupt:
            print("\n收到中断信号，正在停止...")
            asyncio.run(self.stop())
        except Exception as e:
            logger.error(f"系统运行出错: {e}", exc_info=True)
            asyncio.run(self.stop())


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='Cabin Biosignal System - 生理信号采集系统')
    parser.add_argument('--gui', action='store_true', help='启动图形界面')
    parser.add_argument('--cli', action='store_true', help='启动命令行界面')
    parser.add_argument('--port', type=int, default=8765, help='WebSocket服务器端口 (默认: 8765)')
    args = parser.parse_args()
    
    print("=" * 60)
    print("Cabin Biosignal System")
    print("生理信号采集系统")
    print("=" * 60)
    print()
    
    system = BiosignalSystem(port=args.port)
    
    if args.cli:
        async def run_cli():
            try:
                await system.start()
                devices_cache = []
                print("CLI 已启动，输入 help 查看命令列表")
                running = True
                while running:
                    try:
                        line = await asyncio.to_thread(input, "cmd> ")
                    except (EOFError, KeyboardInterrupt):
                        line = "quit"
                    parts = line.strip().split()
                    if not parts:
                        continue
                    cmd = parts[0].lower()
                    if cmd in {"quit", "exit"}:
                        running = False
                        continue
                    if cmd in {"help", "?"}:
                        print("命令: prepare <subject_id> [protocol]")
                        print("命令: start | pause | resume | stop")
                        print("命令: marker <value>")
                        print("命令: scan")
                        print("命令: connect <index|address>")
                        print("命令: disconnect <index|address>")
                        print("命令: status")
                        print("命令: quit")
                        continue
                    if cmd == "prepare":
                        if len(parts) < 2:
                            print("缺少 subject_id")
                            continue
                        subject_id = parts[1]
                        protocol = parts[2] if len(parts) > 2 else "default"
                        message = type('Message', (), {
                            'subject_id': subject_id,
                            'protocol': protocol,
                            'data': None
                        })()
                        result = await system._handle_prepare(message)
                        print(f"实验准备完成: ID={result['experiment_id']}")
                        continue
                    if cmd == "start":
                        message = type('Message', (), {'data': None})()
                        await system._handle_start(message)
                        print("实验已开始")
                        continue
                    if cmd == "pause":
                        message = type('Message', (), {'data': None})()
                        await system._handle_pause(message)
                        print("实验已暂停")
                        continue
                    if cmd == "resume":
                        message = type('Message', (), {'data': None})()
                        await system._handle_resume(message)
                        print("实验已继续")
                        continue
                    if cmd == "stop":
                        message = type('Message', (), {'data': None})()
                        await system._handle_stop(message)
                        print("实验已停止")
                        continue
                    if cmd == "marker":
                        value = " ".join(parts[1:]) if len(parts) > 1 else "unknown"
                        message = type('Message', (), {'data': {"marker": value}})()
                        await system._handle_marker(message)
                        print(f"标记已记录: {value}")
                        continue
                    if cmd == "scan":
                        devices_cache = await system.bt_manager.scan_devices(timeout=10.0)
                        if not devices_cache:
                            print("未发现设备")
                        else:
                            for idx, device in enumerate(devices_cache):
                                print(f"[{idx}] {device.name} ({device.address}) RSSI: {device.rssi}dBm")
                        continue
                    if cmd == "connect":
                        if len(parts) < 2:
                            print("缺少设备索引或地址")
                            continue
                        target = parts[1]
                        address = None
                        if target.isdigit() and devices_cache:
                            index = int(target)
                            if 0 <= index < len(devices_cache):
                                address = devices_cache[index].address
                        else:
                            address = target
                        if not address:
                            print("无效的设备索引或地址")
                            continue
                        ok = await system.bt_manager.connect_device(address)
                        print("连接成功" if ok else "连接失败")
                        continue
                    if cmd == "disconnect":
                        if len(parts) < 2:
                            print("缺少设备索引或地址")
                            continue
                        target = parts[1]
                        address = None
                        if target.isdigit() and devices_cache:
                            index = int(target)
                            if 0 <= index < len(devices_cache):
                                address = devices_cache[index].address
                        else:
                            address = target
                        if not address:
                            print("无效的设备索引或地址")
                            continue
                        await system.bt_manager.disconnect_device(address)
                        print("已断开连接")
                        continue
                    if cmd == "status":
                        print(f"experiment_id={system.current_experiment_id}")
                        print(f"subject_id={system.current_subject_id}")
                        print(f"is_recording={system.is_recording}")
                        print(f"connected_device={system.connected_device}")
                        continue
                    print("未知命令，输入 help 查看命令列表")
            finally:
                await system.stop()

        try:
            asyncio.run(run_cli())
        except KeyboardInterrupt:
            print("\n收到中断信号，正在停止...")
        except Exception as e:
            print(f"\n发生错误: {e}")
        finally:
            # 确保无论如何都尝试停止系统清理资源
            try:
                # 创建一个新的事件循环来运行清理任务，因为原来的可能已经关闭或处于不稳定状态
                asyncio.run(system.stop())
            except Exception as stop_error:
                print(f"停止系统时出错: {stop_error}")

    elif args.gui:
        from gui import MainWindow
        
        def start_server():
            asyncio.run(system.start())
        
        import threading
        server_thread = threading.Thread(target=start_server, daemon=True)
        server_thread.start()
        
        window = MainWindow(system)
        window.run()
    else:
        def signal_handler(sig, frame):
            print("\n正在关闭系统...")
            asyncio.run(system.stop())
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        print("系统已启动")
        print(f"WebSocket服务器: ws://0.0.0.0:{args.port}")
        print("按 Ctrl+C 停止系统")
        print()
        
        system.run()


if __name__ == "__main__":
    main()
