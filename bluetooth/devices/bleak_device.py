
import asyncio
import logging
import struct
from typing import List, Optional, Callable, Dict
from bleak import BleakClient
from .base_device import BaseDevice, DeviceConfig

logger = logging.getLogger(__name__)

class BleakDevice(BaseDevice):
    """
    基于Bleak库的通用蓝牙设备实现
    """
    def __init__(self, address: str, name: str, config: DeviceConfig = None):
        super().__init__(address, name)
        self.client: Optional[BleakClient] = None
        self.config = config
        self._notify_uuid: Optional[str] = None

    async def connect(self) -> bool:
        """连接真实蓝牙设备"""
        if self.client and self.client.is_connected:
            return True
            
        try:
            self.client = BleakClient(self.address)
            await self.client.connect()
            
            if self.client.is_connected:
                self.is_connected = True
                self.client.set_disconnected_callback(self._on_disconnected)
                self._notify_status("connected")
                
                # 尝试读取电池电量
                battery = await self.get_battery_level()
                if battery is not None:
                    self.battery_level = battery
                    
                return True
            return False
        except Exception as e:
            logger.error(f"连接失败 {self.address}: {e}")
            self._notify_error(e)
            return False

    async def disconnect(self):
        """断开连接"""
        if self.client:
            try:
                await self.client.disconnect()
            except Exception as e:
                logger.error(f"断开连接失败: {e}")
            finally:
                self.client = None
                self.is_connected = False
                self._notify_status("disconnected")

    async def start_stream(self):
        """开始数据流"""
        if not self.client or not self.client.is_connected:
            return
            
        if not self.config or not self.config.char_uuids:
            logger.warning("未配置特征UUID，无法启动流")
            return

        # 尝试启用第一个特征的通知
        # TODO: 支持多特征订阅
        uuid = self.config.char_uuids[0]
        try:
            await self.client.start_notify(uuid, self._bleak_data_handler)
            self._notify_uuid = uuid
            self._notify_status("streaming_started")
        except Exception as e:
            logger.error(f"启动通知失败: {e}")
            self._notify_error(e)

    async def stop_stream(self):
        """停止数据流"""
        if self.client and self.client.is_connected and self._notify_uuid:
            try:
                await self.client.stop_notify(self._notify_uuid)
                self._notify_status("streaming_stopped")
            except Exception as e:
                logger.error(f"停止通知失败: {e}")
            finally:
                self._notify_uuid = None

    async def get_battery_level(self) -> Optional[int]:
        """读取标准电池服务电量"""
        if not self.client or not self.client.is_connected:
            return None
            
        BATTERY_UUID = "00002a19-0000-1000-8000-00805f9b34fb"
        try:
            value = await self.client.read_gatt_char(BATTERY_UUID)
            if value:
                return int(value[0])
        except Exception:
            pass
        return None

    def _on_disconnected(self, client):
        """Bleak断开回调"""
        self.is_connected = False
        self._notify_status("disconnected")
        logger.warning(f"设备意外断开: {self.address}")

    def _bleak_data_handler(self, sender, data: bytearray):
        """处理原始BLE数据"""
        # [DEPLOY] 这里需要具体的解析逻辑，暂时透传
        # 实际使用时应传入具体的解析函数，或根据 self.config.name_prefix 判断解析方式
        
        # 示例解析：如果是 EEG 设备，通常是 Int16 数组
        # if self.name.startswith("EEG"):
        #     parsed = struct.unpack(f"<{len(data)//2}h", data)
        
        parsed_data = {
            "device_id": self.address,
            "raw_data": list(data),
            "timestamp": asyncio.get_event_loop().time()
        }
        self._notify_data(parsed_data)
