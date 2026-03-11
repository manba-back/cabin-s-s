
from dataclasses import dataclass

@dataclass
class CMConfig:
    """CM服务器配置"""
    # [DEPLOY] 部署时修改：设置为真实的CM服务器地址（如 https://api.cabin.com）
    server_url: str = "http://localhost:8000"  # CM服务器地址
    
    # [DEPLOY] 部署时修改：使用从CM申请的真实API Key
    api_key: str = "default_key"               # 认证密钥
    
    upload_interval: float = 5.0               # 上传间隔（秒）
    retry_count: int = 3                       # 重试次数
    offline_mode: bool = False                 # 离线模式
