
"""
CM (Central Manager) 客户端模块

负责与云端/中央管理端进行通信，功能包括：
1. 实验数据实时/断点续传
2. 日志上报
3. 状态同步
"""

from .uploader import CloudUploader, UploadStatus
from .config import CMConfig

__all__ = ['CloudUploader', 'UploadStatus', 'CMConfig']
