
import asyncio
import logging
import json
import os
import aiohttp
from typing import List, Dict, Optional, Any
from enum import Enum
from datetime import datetime

from .config import CMConfig
from database import DatabaseManager

logger = logging.getLogger(__name__)

class UploadStatus(Enum):
    PENDING = "pending"
    UPLOADING = "uploading"
    SUCCESS = "success"
    FAILED = "failed"

class CloudUploader:
    """
    CM云端上传器
    
    实现：
    1. 实验元数据上传
    2. 生理数据分片上传
    3. 断点续传（通过检查本地未上传记录）
    """
    
    def __init__(self, config: CMConfig, db: DatabaseManager):
        self.config = config
        self.db = db
        self.is_running = False
        self._upload_task = None
        self._session: Optional[aiohttp.ClientSession] = None
        
        # 缓存当前实验的上传进度 (experiment_id -> last_timestamp)
        self.upload_cursors: Dict[int, float] = {}

    async def start(self):
        """启动上传服务"""
        if self.is_running:
            return
            
        self.is_running = True
        self._session = aiohttp.ClientSession(
            headers={"Authorization": f"Bearer {self.config.api_key}"}
        )
        self._upload_task = asyncio.create_task(self._upload_loop())
        logger.info(f"CM上传服务已启动 (目标: {self.config.server_url})")

    async def stop(self):
        """停止上传服务"""
        self.is_running = False
        if self._upload_task:
            try:
                await self._upload_task
            except asyncio.CancelledError:
                pass
        
        if self._session:
            await self._session.close()
        
        logger.info("CM上传服务已停止")

    async def _upload_loop(self):
        """后台上传循环"""
        while self.is_running:
            try:
                if not self.config.offline_mode:
                    await self._process_pending_uploads()
            except Exception as e:
                logger.error(f"上传循环异常: {e}")
            
            await asyncio.sleep(self.config.upload_interval)

    async def _process_pending_uploads(self):
        """
        处理待上传数据
        逻辑：
        1. 查找正在进行或已完成但未完全上传的实验
        2. 批量读取未上传的数据点
        3. 发送到CM服务器
        4. 更新本地上传进度
        """
        # 简单起见，这里假设只上传当前活跃的实验或最近的一个
        # 实际生产中应维护一个上传队列表
        
        # 示例逻辑：
        # 获取待上传的实验 ID（这里简化为硬编码或从数据库查询活跃实验）
        # 假设我们只关注 experiment_id=1
        # TODO: 替换为真实的查询逻辑
        experiment_id = 1 
        
        # 获取上次上传的位置（游标）
        last_id = self.upload_cursors.get(experiment_id, 0)
        
        # 从数据库读取下一批数据 (Limit 100)
        try:
            chunk = await asyncio.to_thread(self.db.get_biosignal_chunk, experiment_id, last_id, 100)
            
            if not chunk:
                return  # 没有新数据
                
            # 转换数据格式以适应上传接口
            upload_data = []
            max_id = last_id
            
            for record in chunk:
                upload_data.append({
                    "timestamp": record['timestamp'],
                    "channels": record['channel_data'],
                    "marker": record['event_marker']
                })
                max_id = max(max_id, record['id'])
            
            # 上传数据
            success = await self.upload_data_chunk(experiment_id, upload_data)
            
            if success:
                # 更新游标
                self.upload_cursors[experiment_id] = max_id
                logger.debug(f"已上传 {len(upload_data)} 条数据 (ExpID: {experiment_id}, Cursor: {max_id})")
            else:
                logger.warning(f"上传失败，将在下次重试 (ExpID: {experiment_id})")
                
        except Exception as e:
            logger.error(f"处理待上传数据时出错: {e}")

    async def upload_experiment_start(self, experiment_id: int, metadata: Dict) -> bool:
        """
        上传实验开始事件
        """
        if self.config.offline_mode:
            return False

        # [DEPLOY] 确认API路径是否与后端一致
        endpoint = f"{self.config.server_url}/api/v1/experiments"
        payload = {
            "local_id": experiment_id,
            "subject_id": metadata.get("subject_id"),
            "protocol": metadata.get("protocol"),
            "start_time": datetime.now().isoformat(),
            "config": metadata
        }
        
        return await self._post_json(endpoint, payload)

    async def upload_data_chunk(self, experiment_id: int, data_points: List[Dict]) -> bool:
        """
        上传数据分片
        """
        if not data_points or self.config.offline_mode:
            return False

        # [DEPLOY] 确认数据上传API路径
        endpoint = f"{self.config.server_url}/api/v1/experiments/{experiment_id}/data"
        
        # 压缩或格式化数据
        # [DEPLOY] 如果数据量大，建议在此处增加 GZIP 压缩
        payload = {
            "experiment_id": experiment_id,
            "count": len(data_points),
            "data": data_points  # 包含 timestamp, value, channel 等
        }
        
        return await self._post_json(endpoint, payload)

    async def upload_log(self, level: str, message: str, context: Dict = None):
        """上传系统日志"""
        if self.config.offline_mode:
            return

        # [DEPLOY] 确认日志上传API路径
        endpoint = f"{self.config.server_url}/api/v1/logs"
        payload = {
            "level": level,
            "message": message,
            "timestamp": datetime.now().isoformat(),
            "context": context or {}
        }
        # 日志上传失败不应阻塞，且允许丢弃
        try:
            asyncio.create_task(self._post_json(endpoint, payload))
        except:
            pass

    async def _post_json(self, url: str, data: Dict) -> bool:
        """发送POST请求"""
        if not self._session:
            return False
            
        try:
            async with self._session.post(url, json=data, timeout=10) as resp:
                if resp.status in (200, 201):
                    return True
                else:
                    text = await resp.text()
                    logger.warning(f"上传失败 [{resp.status}]: {text[:100]}")
                    return False
        except Exception as e:
            logger.error(f"网络请求错误 ({url}): {e}")
            return False
