
import asyncio
import random
import logging
from typing import Optional, List
from .base_device import BaseDevice
from dataclasses import dataclass
from datetime import datetime
import math

logger = logging.getLogger(__name__)

class SimulatedGSRDevice(BaseDevice):
    """
    模拟GSR设备
    生成模拟皮肤电反应数据
    """
    def __init__(self, address: str, name: str):
        super().__init__(address, name)
        self.sampling_rate = 32  # Hz
        self.channel_count = 1
        self._is_streaming = False
        self._stream_task = None
        self._battery_level = 95
        self._last_battery_check = datetime.now()
        self._baseline = 5.0  # 微西门子 (µS)
        self._phasic_driver = 0.0

    async def connect(self) -> bool:
        """模拟连接过程"""
        logger.info(f"正在连接模拟GSR设备: {self.name} ({self.address})")
        await asyncio.sleep(0.5)
        self.is_connected = True
        self._notify_status("connected", {"type": "GSR", "channels": self.channel_count})
        return True

    async def disconnect(self):
        """模拟断开连接"""
        if self._is_streaming:
            await self.stop_stream()
        
        logger.info(f"断开模拟GSR设备: {self.name}")
        await asyncio.sleep(0.2)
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
        logger.info(f"模拟GSR流已启动: {self.sampling_rate}Hz")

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
        logger.info("模拟GSR流已停止")

    async def get_battery_level(self) -> Optional[int]:
        """获取模拟电池电量"""
        now = datetime.now()
        elapsed_seconds = (now - self._last_battery_check).total_seconds()
        
        # 每2分钟消耗1%电量
        drain = int(elapsed_seconds / 120)
        if drain > 0:
            self._battery_level = max(0, self._battery_level - drain)
            self._last_battery_check = now
            
        return self._battery_level

    async def _stream_loop(self):
        """数据生成循环"""
        interval = 1.0 / self.sampling_rate
        t = 0
        
        try:
            while self._is_streaming:
                start_time = asyncio.get_event_loop().time()
                
                # 模拟GSR信号: 基线漂移 + 偶尔的SCR反应
                timestamp = datetime.now().timestamp()
                
                # 缓慢漂移 (Tonic)
                tonic = self._baseline + math.sin(t * 0.1) * 0.5
                
                # 随机突发 (Phasic)
                if random.random() < 0.01:  # 1%概率产生反应
                    self._phasic_driver = 2.0
                
                # 指数衰减
                self._phasic_driver *= 0.95
                
                value = tonic + self._phasic_driver + random.gauss(0, 0.05)
                
                # 构造数据包
                data = {
                    "type": "GSR",
                    "device_id": self.address,
                    "timestamp": timestamp,
                    "data": [max(0, value)],
                    "battery": self._battery_level
                }
                
                # 通知回调
                self._notify_data(data)
                
                t += interval
                
                # 控制采样率
                elapsed = asyncio.get_event_loop().time() - start_time
                delay = max(0, interval - elapsed)
                await asyncio.sleep(delay)
                
        except Exception as e:
            logger.error(f"模拟流异常: {e}")
            self._notify_error(e)
            self._is_streaming = False
