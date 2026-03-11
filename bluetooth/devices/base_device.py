
from abc import ABC, abstractmethod
from typing import List, Callable, Optional, Dict
from dataclasses import dataclass
import asyncio
import logging

logger = logging.getLogger(__name__)

@dataclass
class DeviceConfig:
    name_prefix: str
    service_uuids: List[str]
    char_uuids: List[str]
    # [DEPLOY] 如果需要自定义解析函数，可以在此处扩展 parser 字段
    # parser: Optional[Callable] = None

class BaseDevice(ABC):
    """
    抽象设备基类
    所有具体的蓝牙采集设备都应继承此类
    """
    
    def __init__(self, address: str, name: str):
        self.address = address
        self.name = name
        self.is_connected = False
        self.battery_level: Optional[int] = None
        self.data_callback: Optional[Callable] = None
        self.error_callback: Optional[Callable] = None
        self.status_callback: Optional[Callable] = None  # 用于通知设备状态变更

    def set_callbacks(self, 
                     on_data: Callable, 
                     on_error: Callable,
                     on_status: Callable = None):
        """设置回调函数"""
        self.data_callback = on_data
        self.error_callback = on_error
        self.status_callback = on_status

    @abstractmethod
    async def connect(self) -> bool:
        """连接设备"""
        pass

    @abstractmethod
    async def disconnect(self):
        """断开连接"""
        pass

    @abstractmethod
    async def start_stream(self):
        """开始数据流"""
        pass

    @abstractmethod
    async def stop_stream(self):
        """停止数据流"""
        pass

    @abstractmethod
    async def get_battery_level(self) -> Optional[int]:
        """获取电池电量 (0-100)"""
        pass
    
    def _notify_data(self, data):
        """内部调用：通知数据到达"""
        if self.data_callback:
            try:
                self.data_callback(data)
            except Exception as e:
                logger.error(f"数据回调执行错误: {e}")

    def _notify_error(self, error: Exception):
        """内部调用：通知错误"""
        if self.error_callback:
            try:
                self.error_callback(error)
            except Exception as e:
                logger.error(f"错误回调执行错误: {e}")
                
    def _notify_status(self, status: str, details: Dict = None):
        """内部调用：通知状态变更"""
        if self.status_callback:
            try:
                self.status_callback(self.address, status, details)
            except Exception as e:
                logger.error(f"状态回调执行错误: {e}")
