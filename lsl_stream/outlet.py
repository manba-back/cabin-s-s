"""
LSL数据流输出管理器

使用 pylsl 库创建LSL输出流，将生理信号数据广播到网络
支持多种数据类型（EEG、PPG、GSR等）
"""

import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

from pylsl import StreamInfo, StreamOutlet, local_clock

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class StreamConfig:
    """LSL流配置数据类"""
    name: str                    # 流名称
    type: str                    # 流类型 (EEG, PPG, GSR, etc.)
    channel_count: int          # 通道数
    sampling_rate: float        # 采样率 (Hz)，0表示不规则
    channel_format: str         # 数据格式 (float32, int16, etc.)
    source_id: str             # 源ID（唯一标识）
    channel_labels: List[str] = None  # 通道标签
    
    def __post_init__(self):
        if self.channel_labels is None:
            self.channel_labels = [f"Ch{i+1}" for i in range(self.channel_count)]


class LSLOutletManager:
    """
    LSL输出流管理器
    
    管理多个LSL输出流的创建、数据推送和销毁
    支持EEG、PPG、GSR、ECG等多种生理信号类型
    """
    
    def __init__(self):
        """初始化LSL输出流管理器"""
        self.outlets: Dict[str, StreamOutlet] = {}  # 名称 -> StreamOutlet
        self.stream_configs: Dict[str, StreamConfig] = {}  # 名称 -> 配置
        self.is_streaming = False
    
    def create_stream(self, config: StreamConfig) -> bool:
        """
        创建LSL输出流
        
        参数:
            config: 流配置
            
        返回:
            bool: 是否创建成功
        """
        try:
            # 创建流信息
            info = StreamInfo(
                name=config.name,
                type=config.type,
                channel_count=config.channel_count,
                nominal_srate=config.sampling_rate,
                channel_format=config.channel_format,
                source_id=config.source_id
            )
            
            # 添加通道标签到描述
            desc = info.desc()
            channels = desc.append_child("channels")
            for label in config.channel_labels:
                ch = channels.append_child("channel")
                ch.append_child_value("label", label)
                ch.append_child_value("unit", "microvolts" if config.type == "EEG" else "unknown")
                ch.append_child_value("type", config.type)
            
            # 添加元数据
            desc.append_child_value("manufacturer", "Cabin Biosignal System")
            desc.append_child_value("model", "Cabin-Device")
            
            # 创建输出流
            outlet = StreamOutlet(info)
            
            # 保存
            self.outlets[config.name] = outlet
            self.stream_configs[config.name] = config
            
            logger.info(f"LSL流创建成功: {config.name} (类型: {config.type}, "
                       f"通道: {config.channel_count}, 采样率: {config.sampling_rate}Hz)")
            return True
            
        except Exception as e:
            logger.error(f"创建LSL流 {config.name} 失败: {e}")
            return False
    
    def create_eeg_stream(self, name: str, channel_count: int, sampling_rate: float, 
                          channel_labels: List[str] = None, source_id: str = None) -> bool:
        """
        创建EEG数据流
        
        [DEPLOY] 注意：LSL流名称必须全局唯一，否则在同一网络下可能冲突
        
        参数:
            name: 流名称
            channel_count: 通道数
            sampling_rate: 采样率
            channel_labels: 通道标签
            source_id: 源ID
            
        返回:
            bool: 是否创建成功
        """
        if not source_id:
            source_id = name
            
        config = StreamConfig(
            name=name,
            type="EEG",
            channel_count=channel_count,
            sampling_rate=sampling_rate,
            channel_format="float32",
            source_id=source_id,
            channel_labels=channel_labels
        )
        return self.create_stream(config)
    
    def create_ppg_stream(self, name: str, 
                         sampling_rate: float = 64.0,
                         source_id: str = "cabin_ppg_001") -> bool:
        """
        创建PPG数据流
        
        参数:
            name: 流名称
            sampling_rate: 采样率
            source_id: 源ID
            
        返回:
            bool: 是否创建成功
        """
        config = StreamConfig(
            name=name,
            type="PPG",
            channel_count=1,
            sampling_rate=sampling_rate,
            channel_format="float32",
            source_id=source_id,
            channel_labels=["PPG"]
        )
        return self.create_stream(config)
    
    def create_gsr_stream(self, name: str,
                         sampling_rate: float = 32.0,
                         source_id: str = "cabin_gsr_001") -> bool:
        """
        创建GSR数据流
        
        参数:
            name: 流名称
            sampling_rate: 采样率
            source_id: 源ID
            
        返回:
            bool: 是否创建成功
        """
        config = StreamConfig(
            name=name,
            type="GSR",
            channel_count=1,
            sampling_rate=sampling_rate,
            channel_format="float32",
            source_id=source_id,
            channel_labels=["GSR"]
        )
        return self.create_stream(config)
    
    def create_marker_stream(self, name: str,
                            source_id: str = "cabin_marker_001") -> bool:
        """
        创建标记流（用于事件标记）
        
        参数:
            name: 流名称
            source_id: 源ID
            
        返回:
            bool: 是否创建成功
        """
        config = StreamConfig(
            name=name,
            type="Markers",
            channel_count=1,
            sampling_rate=0,  # 不规则采样
            channel_format="string",
            source_id=source_id,
            channel_labels=["Marker"]
        )
        return self.create_stream(config)
    
    def push_sample(self, stream_name: str, sample: List[float],
                   timestamp: Optional[float] = None):
        """
        推送单个样本
        
        参数:
            stream_name: 流名称
            sample: 样本数据列表
            timestamp: 时间戳（可选，默认使用当前时间）
        """
        if stream_name not in self.outlets:
            logger.warning(f"流 {stream_name} 不存在")
            return
        
        outlet = self.outlets[stream_name]
        
        try:
            if timestamp is None:
                outlet.push_sample(sample)
            else:
                # [DEPLOY] 生产环境中，建议使用 pylsl.local_clock() 获取时间戳
                # 如果传入的时间戳是系统时间（如 time.time()），可能需要校准到 LSL 时钟域
                # 简单做法：pylsl.local_clock() - (time.time() - timestamp)
                outlet.push_sample(sample, timestamp)
        except Exception as e:
            logger.error(f"推送样本到 {stream_name} 失败: {e}")
    
    def push_chunk(self, stream_name: str, chunk: List[List[float]],
                  timestamps: Optional[List[float]] = None):
        """
        推送数据块（多个样本）
        
        参数:
            stream_name: 流名称
            chunk: 数据块，每个元素是一个样本
            timestamps: 时间戳列表（可选）
        """
        if stream_name not in self.outlets:
            logger.warning(f"流 {stream_name} 不存在")
            return
        
        outlet = self.outlets[stream_name]
        
        try:
            if timestamps is None:
                outlet.push_chunk(chunk)
            else:
                outlet.push_chunk(chunk, timestamps)
        except Exception as e:
            logger.error(f"推送数据块到 {stream_name} 失败: {e}")
    
    def push_marker(self, marker: str, timestamp: Optional[float] = None):
        """
        推送事件标记
        
        参数:
            marker: 标记字符串
            timestamp: 时间戳（可选）
        """
        # 查找标记流
        marker_stream = None
        for name, config in self.stream_configs.items():
            if config.type == "Markers":
                marker_stream = name
                break
        
        if marker_stream:
            self.push_sample(marker_stream, [marker], timestamp)
        else:
            logger.warning("没有可用的标记流")
    
    def get_stream_info(self, stream_name: str) -> Optional[Dict]:
        """
        获取流信息
        
        参数:
            stream_name: 流名称
            
        返回:
            Optional[Dict]: 流信息字典
        """
        if stream_name not in self.stream_configs:
            return None
        
        config = self.stream_configs[stream_name]
        return {
            'name': config.name,
            'type': config.type,
            'channel_count': config.channel_count,
            'sampling_rate': config.sampling_rate,
            'channel_labels': config.channel_labels
        }
    
    def list_streams(self) -> List[str]:
        """
        列出所有流名称
        
        返回:
            List[str]: 流名称列表
        """
        return list(self.outlets.keys())
    
    def destroy_stream(self, stream_name: str):
        """
        销毁指定流
        
        参数:
            stream_name: 流名称
        """
        if stream_name in self.outlets:
            del self.outlets[stream_name]
            del self.stream_configs[stream_name]
            logger.info(f"LSL流已销毁: {stream_name}")
    
    def destroy_all_streams(self):
        """销毁所有流"""
        self.outlets.clear()
        self.stream_configs.clear()
        logger.info("所有LSL流已销毁")
    
    def __del__(self):
        """析构函数，清理资源"""
        self.destroy_all_streams()


# ==================== 使用示例 ====================

def example_usage():
    """使用示例"""
    manager = LSLOutletManager()
    
    # 创建EEG流
    manager.create_eeg_stream(
        name="Cabin_EEG",
        channel_count=8,
        sampling_rate=250.0,
        channel_labels=["Fp1", "Fp2", "F3", "F4", "C3", "C4", "O1", "O2"]
    )
    
    # 创建PPG流
    manager.create_ppg_stream(
        name="Cabin_PPG",
        sampling_rate=64.0
    )
    
    # 创建标记流
    manager.create_marker_stream(name="Cabin_Markers")
    
    # 模拟数据推送
    import time
    import random
    
    print("开始推送数据...")
    for i in range(100):
        # 推送EEG数据
        eeg_sample = [random.uniform(-100, 100) for _ in range(8)]
        manager.push_sample("Cabin_EEG", eeg_sample)
        
        # 推送PPG数据
        ppg_sample = [random.uniform(0, 1000)]
        manager.push_sample("Cabin_PPG", ppg_sample)
        
        # 每10个样本推送一个标记
        if i % 10 == 0:
            manager.push_marker(f"Marker_{i}")
        
        time.sleep(0.004)  # 250Hz
    
    print("数据推送完成")
    manager.destroy_all_streams()


if __name__ == "__main__":
    example_usage()
