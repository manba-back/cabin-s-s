
"""
蓝牙设备管理器

使用 bleak 库实现蓝牙BLE设备的扫描、连接和数据监听
支持异步操作和多设备管理
采用插件化架构支持多种设备
"""

import asyncio
import logging
from typing import Dict, List, Callable, Optional, Any, Union
from dataclasses import dataclass
from datetime import datetime

from bleak import BleakScanner
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData

from .devices.base_device import BaseDevice, DeviceConfig
from .devices.bleak_device import BleakDevice
from .devices.simulated_eeg import SimulatedEEGDevice
from .devices.simulated_gsr import SimulatedGSRDevice

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class DeviceInfo:
    """蓝牙设备信息数据类"""
    name: str
    address: str
    rssi: int
    services: List[str]
    manufacturer_data: Dict[int, bytes]
    is_connected: bool = False
    battery_level: Optional[int] = None
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'name': self.name,
            'address': self.address,
            'rssi': self.rssi,
            'services': self.services,
            'is_connected': self.is_connected,
            'battery_level': self.battery_level
        }


@dataclass
class BiosignalData:
    """生物信号数据数据类"""
    timestamp: float
    channel_data: List[float]
    data_type: str  # 'eeg', 'ppg', 'gsr', 'ecg'
    device_address: str
    battery_level: Optional[int] = None
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'timestamp': self.timestamp,
            'channel_data': self.channel_data,
            'data_type': self.data_type,
            'device_address': self.device_address,
            'battery_level': self.battery_level
        }

  
class DeviceCallback:
    """
    设备回调接口
    定义设备连接状态变化和数据接收的回调函数
    """
    
    def on_connected(self, device_info: DeviceInfo):
        pass
    
    def on_disconnected(self, device_info: DeviceInfo):
        pass
    
    def on_data_received(self, data: BiosignalData):
        pass
    
    def on_error(self, error: Exception):
        pass
    
    def on_status_changed(self, address: str, status: str, details: Dict):
        """新增：状态变更回调"""
        pass


class BluetoothDeviceManager:
    """
    蓝牙设备管理器
    支持真实BLE设备和模拟设备
    """
    
    def __init__(self):
        """初始化蓝牙设备管理器"""
        self.scanned_devices: Dict[str, DeviceInfo] = {}  # 扫描到的设备信息
        self.connected_devices: Dict[str, BaseDevice] = {}  # 已连接的设备实例
        self.callbacks: DeviceCallback = None
        self.is_scanning = False
        
        # 预置的模拟设备
        self.simulated_devices = [
            DeviceInfo(
                name="Simulated EEG Cap", 
                address="SIM_EEG_001", 
                rssi=-50, 
                services=["180F"], 
                manufacturer_data={}
            ),
            DeviceInfo(
                name="Simulated GSR Band", 
                address="SIM_GSR_001", 
                rssi=-55, 
                services=["180F"], 
                manufacturer_data={}
            )
        ]
        
        # 设备配置注册表
        self.device_configs: Dict[str, DeviceConfig] = {}
        
        # 注册默认配置
        self._register_default_configs()
    
    def _register_default_configs(self):
        """注册默认设备配置"""
        # [DEPLOY] 在此注册真实的硬件设备UUID
        # 示例：Cabin EEG
        self.device_configs["Cabin_EEG"] = DeviceConfig(
            name_prefix="Cabin_EEG",
            service_uuids=["0000fe55-0000-1000-8000-00805f9b34fb"],
            char_uuids=["0000fe51-0000-1000-8000-00805f9b34fb"]
        )

    def set_callback(self, callback: DeviceCallback):
        self.callbacks = callback
    
    def register_device_config(self, device_name: str, 
                               service_uuid: str, 
                               characteristic_uuid: str,
                               data_parser: Callable[[bytes], List[float]]):
        """兼容旧接口，注册新配置"""
        self.device_configs[device_name] = DeviceConfig(
            name_prefix=device_name,
            service_uuids=[service_uuid],
            char_uuids=[characteristic_uuid]
        )
        logger.info(f"已注册设备配置: {device_name}")
    
    async def scan_devices(self, timeout: float = 5.0, 
                          service_uuids: Optional[List[str]] = None) -> List[DeviceInfo]:
        """扫描设备（包含真实和模拟）"""
        logger.info(f"开始扫描蓝牙设备，超时: {timeout}秒")
        self.is_scanning = True
        self.scanned_devices.clear()
        
        # 1. 添加模拟设备
        # [DEPLOY] 部署时建议禁用模拟设备，或增加开关控制
        for sim_dev in self.simulated_devices:
            self.scanned_devices[sim_dev.address] = sim_dev
            
        # 2. 扫描真实设备
        def detection_callback(device: BLEDevice, advertisement_data: AdvertisementData):
            name = device.name or "Unknown Device"
            # 简单过滤：只显示有名称的或信号强的
            if advertisement_data.rssi > -90:
                dev_info = DeviceInfo(
                    name=name,
                    address=device.address,
                    rssi=advertisement_data.rssi,
                    services=list(advertisement_data.service_uuids),
                    manufacturer_data=advertisement_data.manufacturer_data
                )
                self.scanned_devices[device.address] = dev_info
        
        try:
            scanner = BleakScanner(detection_callback=detection_callback)
            await scanner.start()
            await asyncio.sleep(timeout)
            await scanner.stop()
        except Exception as e:
            logger.error(f"BLE扫描出错: {e}")
        finally:
            self.is_scanning = False
            
        logger.info(f"扫描完成，共发现 {len(self.scanned_devices)} 个设备")
        return list(self.scanned_devices.values())
    
    async def connect_device(self, address: str, auto_reconnect: bool = True) -> bool:
        """连接指定设备"""
        if address in self.connected_devices:
            logger.warning(f"设备 {address} 已连接")
            return True
            
        if address not in self.scanned_devices:
            logger.error(f"设备 {address} 未在扫描结果中")
            return False
            
        info = self.scanned_devices[address]
        device_instance: Optional[BaseDevice] = None
        
        # 工厂模式创建设备实例
        if address.startswith("SIM_EEG"):
            device_instance = SimulatedEEGDevice(address, info.name)
        elif address.startswith("SIM_GSR"):
            device_instance = SimulatedGSRDevice(address, info.name)
        else:
            # 真实设备匹配配置
            config = None
            for key, cfg in self.device_configs.items():
                if info.name.startswith(key):
                    config = cfg
                    break
            device_instance = BleakDevice(address, info.name, config)
            
        # 设置回调
        device_instance.set_callbacks(
            on_data=lambda d: self._handle_device_data(d),
            on_error=lambda e: self._handle_device_error(e),
            on_status=lambda a, s, d: self._handle_device_status(a, s, d)
        )
        
        # 执行连接
        try:
            success = await device_instance.connect()
            if success:
                self.connected_devices[address] = device_instance
                info.is_connected = True
                
                # 自动开始流
                await device_instance.start_stream()
                
                if self.callbacks:
                    self.callbacks.on_connected(info)
                return True
            else:
                return False
        except Exception as e:
            logger.error(f"连接过程异常: {e}")
            return False

    async def disconnect_device(self, address: str):
        """断开设备"""
        if address in self.connected_devices:
            device = self.connected_devices[address]
            await device.disconnect()
            # 设备断开后会通过回调自动清理connected_devices，这里只需做兜底检查
            if address in self.connected_devices:
                del self.connected_devices[address]
            
            if address in self.scanned_devices:
                self.scanned_devices[address].is_connected = False

    async def disconnect_all(self):
        """断开所有设备"""
        tasks = []
        for addr in list(self.connected_devices.keys()):
            tasks.append(self.disconnect_device(addr))
        if tasks:
            await asyncio.gather(*tasks)

    def _handle_device_data(self, raw_data: Dict):
        """统一处理数据回调"""
        # raw_data 格式由具体设备决定，这里做标准化转换
        # 假设所有设备都返回 {"type": str, "timestamp": float, "data": List[float], "device_id": str, "battery": int}
        
        try:
            data_type = raw_data.get("type", "unknown")
            if data_type == "EEG":
                data_type = "eeg"
            elif data_type == "GSR":
                data_type = "gsr"
                
            bio_data = BiosignalData(
                timestamp=raw_data.get("timestamp", datetime.now().timestamp()),
                channel_data=raw_data.get("data", []),
                data_type=data_type,
                device_address=raw_data.get("device_id", "unknown"),
                battery_level=raw_data.get("battery")
            )
            
            if self.callbacks:
                self.callbacks.on_data_received(bio_data)
        except Exception as e:
            logger.error(f"数据处理回调错误: {e}")

    def _handle_device_error(self, error: Exception):
        if self.callbacks:
            self.callbacks.on_error(error)

    def _handle_device_status(self, address: str, status: str, details: Dict):
        logger.info(f"设备 {address} 状态变更: {status} {details or ''}")
        if status == "disconnected":
            # 清理连接记录
            if address in self.connected_devices:
                # 注意：这里不能await，因为是在回调中。
                # 通常disconnect是由外部调用的，或者是设备主动断开
                # 如果是设备主动断开，我们需要清理
                self.scanned_devices[address].is_connected = False
                del self.connected_devices[address]
                
            if self.callbacks:
                if address in self.scanned_devices:
                    self.callbacks.on_disconnected(self.scanned_devices[address])
        
        if self.callbacks and hasattr(self.callbacks, 'on_status_changed'):
            self.callbacks.on_status_changed(address, status, details)

    def get_connected_devices(self) -> List[DeviceInfo]:
        """获取已连接设备列表"""
        return [self.scanned_devices[addr] for addr in self.connected_devices.keys()]
