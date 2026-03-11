
import asyncio
import random
import logging
from typing import Optional, List
from .base_device import BaseDevice
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)

@dataclass
class EEGData:
    timestamp: float
    channels: List[float]
    battery: int
    device_id: str

class SimulatedEEGDevice(BaseDevice):
    """
    模拟EEG设备
    生成随机EEG波形数据，用于无硬件调试
    """
    def __init__(self, address: str, name: str):
        super().__init__(address, name)
        self.sampling_rate = 250  # Hz
        self.channel_count = 8
        self._is_streaming = False
        self._stream_task = None
        self._battery_level = 100
        self._last_battery_check = datetime.now()

    async def connect(self) -> bool:
        """模拟连接过程"""
        logger.info(f"正在连接模拟EEG设备: {self.name} ({self.address})")
        await asyncio.sleep(1.0)  # 模拟连接延迟
        self.is_connected = True
        self._notify_status("connected", {"type": "EEG", "channels": self.channel_count})
        return True

    async def disconnect(self):
        """模拟断开连接"""
        if self._is_streaming:
            await self.stop_stream()
        
        logger.info(f"断开模拟EEG设备: {self.name}")
        await asyncio.sleep(0.5)
        self.is_connected = False
        self._notify_status("disconnected")

    async def start_stream(self):
        """开始模拟数据流"""
        if not self.is_connected:
            raise RuntimeError("设备未连接")
        
        if self._is_streaming:
            return

        self._is_streaming = True
        self._stream_task = asyncio.create_task(self._stream_loop())
        self._notify_status("streaming_started")
        logger.info(f"模拟EEG流已启动: {self.sampling_rate}Hz")

    async def stop_stream(self):
        """停止数据流"""
        if not self._is_streaming:
            return

        self._is_streaming = False
        if self._stream_task:
            try:
                await self._stream_task
            except asyncio.CancelledError:
                pass
            self._stream_task = None
        
        self._notify_status("streaming_stopped")
        logger.info("模拟EEG流已停止")

    async def get_battery_level(self) -> Optional[int]:
        """获取模拟电池电量"""
        # 模拟电量随时间下降
        now = datetime.now()
        elapsed_seconds = (now - self._last_battery_check).total_seconds()
        
        # 每分钟消耗1%电量
        drain = int(elapsed_seconds / 60)
        if drain > 0:
            self._battery_level = max(0, self._battery_level - drain)
            self._last_battery_check = now
            
        return self._battery_level

    async def _stream_loop(self):
        """数据生成循环"""
        interval = 1.0 / self.sampling_rate
        
        try:
            while self._is_streaming:
                start_time = asyncio.get_event_loop().time()
                
                # 生成随机数据
                # 模拟 alpha 波 (8-13Hz) + 噪声
                timestamp = datetime.now().timestamp()
                channels = [random.gauss(0, 10) for _ in range(self.channel_count)]
                
                # 构造数据包
                data = {
                    "type": "EEG",
                    "device_id": self.address,
                    "timestamp": timestamp,
                    "data": channels,
                    "battery": self._battery_level
                }
                
                # 通知回调
                self._notify_data(data)
                
                # 控制采样率
                elapsed = asyncio.get_event_loop().time() - start_time
                delay = max(0, interval - elapsed)
                await asyncio.sleep(delay)
                
        except Exception as e:
            logger.error(f"模拟流异常: {e}")
            self._notify_error(e)
            self._is_streaming = False
