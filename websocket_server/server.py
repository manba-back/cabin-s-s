"""
WebSocket服务器实现

提供CT(控制平板)与CS(采集计算机)之间的双向通信
支持命令接收、状态反馈、实时数据传输
"""

import asyncio
import websockets
import json
import logging
from typing import Dict, Callable, Optional, Set
from dataclasses import dataclass, asdict
from datetime import datetime

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class CommandMessage:
    """命令消息数据类"""
    command: str  # 命令类型: prepare, start, pause, resume, marker, stop
    experiment_id: Optional[int] = None
    subject_id: Optional[str] = None
    protocol: Optional[str] = None
    timestamp: Optional[float] = None
    data: Optional[Dict] = None
    
    def to_json(self) -> str:
        """转换为JSON字符串"""
        return json.dumps(asdict(self), default=str)
    
    @classmethod
    def from_json(cls, json_str: str) -> 'CommandMessage':
        """从JSON字符串创建对象"""
        data = json.loads(json_str)
        return cls(**data)


@dataclass
class StatusMessage:
    """状态消息数据类"""
    status: str  # 状态: connected, ready, running, paused, stopped, error
    message: str = ""
    experiment_id: Optional[int] = None
    timestamp: float = 0.0
    data: Optional[Dict] = None
    
    def __post_init__(self):
        if self.timestamp == 0.0:
            self.timestamp = datetime.now().timestamp()
    
    def to_json(self) -> str:
        """转换为JSON字符串"""
        return json.dumps(asdict(self), default=str)


class CommandHandler:
    """
    命令处理器
    
    处理从CT接收的各种命令，并调用相应的回调函数
    """
    
    def __init__(self):
        """初始化命令处理器"""
        self.callbacks: Dict[str, Callable] = {}
        self.current_experiment_id: Optional[int] = None
        
    def register_callback(self, command: str, callback: Callable):
        """
        注册命令回调函数
        
        参数:
            command: 命令类型
            callback: 回调函数
        """
        self.callbacks[command] = callback
        logger.info(f"已注册命令处理器: {command}")
    
    async def handle_command(self, message: CommandMessage) -> StatusMessage:
        """
        处理命令
        
        参数:
            message: 命令消息
            
        返回:
            StatusMessage: 处理结果状态
        """
        command = message.command
        logger.info(f"收到命令: {command}")
        
        if command in self.callbacks:
            try:
                result = await self.callbacks[command](message)
                if isinstance(result, dict):
                    return StatusMessage(
                        status="success",
                        message=f"命令 {command} 执行成功",
                        experiment_id=message.experiment_id,
                        data=result
                    )
                else:
                    return StatusMessage(
                        status="success",
                        message=f"命令 {command} 执行成功",
                        experiment_id=message.experiment_id
                    )
            except Exception as e:
                logger.error(f"命令 {command} 执行失败: {e}")
                return StatusMessage(
                    status="error",
                    message=f"命令 {command} 执行失败: {str(e)}",
                    experiment_id=message.experiment_id
                )
        else:
            logger.warning(f"未知命令: {command}")
            return StatusMessage(
                status="error",
                message=f"未知命令: {command}",
                experiment_id=message.experiment_id
            )


class WebSocketServer:
    """
    WebSocket服务器
    
    提供CT与CS之间的实时双向通信
    支持多客户端连接（但通常只有一个CT连接）
    """
    
    def __init__(self, host: str = "0.0.0.0", port: int = 8765):
        """
        初始化WebSocket服务器
        
        参数:
            host: 服务器地址，默认监听所有接口
            port: 服务器端口，默认8765
        """
        self.host = host
        self.port = port
        self.command_handler = CommandHandler()
        self.clients: Set[websockets.WebSocketServerProtocol] = set()
        self.server = None
        self.is_running = False
        
    def register_command_handler(self, command: str, callback: Callable):
        """
        注册命令处理器
        
        参数:
            command: 命令类型
            callback: 处理函数
        """
        self.command_handler.register_callback(command, callback)
    
    async def _handle_client(self, websocket: websockets.WebSocketServerProtocol, *args):
        """
        处理客户端连接
        
        参数:
            websocket: WebSocket连接对象
            args: 兼容性参数
        """
        # 注册客户端
        self.clients.add(websocket)
        client_addr = websocket.remote_address
        logger.info(f"CT已连接: {client_addr}")
        
        # 发送连接成功消息
        welcome_msg = StatusMessage(
            status="connected",
            message="CS服务器已连接，等待指令",
            timestamp=datetime.now().timestamp()
        )
        await websocket.send(welcome_msg.to_json())
        
        try:
            async for message in websocket:
                try:
                    # 解析命令
                    cmd_msg = CommandMessage.from_json(message)
                    logger.info(f"收到来自 {client_addr} 的命令: {cmd_msg.command}")
                    
                    # 处理命令
                    response = await self.command_handler.handle_command(cmd_msg)
                    
                    # 发送响应
                    await websocket.send(response.to_json())
                    
                except json.JSONDecodeError:
                    logger.error(f"收到无效的JSON消息: {message}")
                    error_msg = StatusMessage(
                        status="error",
                        message="无效的JSON格式"
                    )
                    await websocket.send(error_msg.to_json())
                    
                except Exception as e:
                    logger.error(f"处理消息时出错: {e}")
                    error_msg = StatusMessage(
                        status="error",
                        message=f"处理消息时出错: {str(e)}"
                    )
                    await websocket.send(error_msg.to_json())
                    
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"CT断开连接: {client_addr}")
        finally:
            # 移除客户端
            self.clients.discard(websocket)
    
    async def broadcast_status(self, status: StatusMessage):
        """
        向所有连接的客户端广播状态
        
        参数:
            status: 状态消息
        """
        if self.clients:
            message = status.to_json()
            # 使用 asyncio.gather 同时向所有客户端发送
            await asyncio.gather(
                *[client.send(message) for client in self.clients],
                return_exceptions=True
            )
    
    async def send_realtime_data(self, data: Dict):
        """
        发送实时数据到CT
        
        参数:
            data: 实时数据字典
        """
        if self.clients:
            message = json.dumps({
                "type": "realtime_data",
                "timestamp": datetime.now().timestamp(),
                "data": data
            })
            await asyncio.gather(
                *[client.send(message) for client in self.clients],
                return_exceptions=True
            )
    
    async def start(self):
        """启动WebSocket服务器"""
        self.server = await websockets.serve(
            self._handle_client,
            self.host,
            self.port
        )
        self.is_running = True
        logger.info(f"WebSocket服务器已启动: ws://{self.host}:{self.port}")
        
        # 保持服务器运行
        await self.server.wait_closed()
    
    async def stop(self):
        """停止WebSocket服务器"""
        if self.server:
            # 关闭所有客户端连接
            for client in self.clients:
                await client.close()
            self.clients.clear()
            
            # 关闭服务器
            self.server.close()
            await self.server.wait_closed()
            self.is_running = False
            logger.info("WebSocket服务器已停止")
    
    def run(self):
        """运行服务器（阻塞方式）"""
        asyncio.run(self.start())


# ==================== 使用示例 ====================

async def example_callback(message: CommandMessage):
    """示例回调函数"""
    print(f"处理命令: {message.command}")
    print(f"数据: {message.data}")
    return {"result": "success"}


async def main():
    """主函数示例"""
    server = WebSocketServer(host="0.0.0.0", port=8765)
    
    # 注册命令处理器
    server.register_command_handler("prepare", example_callback)
    server.register_command_handler("start", example_callback)
    server.register_command_handler("pause", example_callback)
    server.register_command_handler("resume", example_callback)
    server.register_command_handler("marker", example_callback)
    server.register_command_handler("stop", example_callback)
    
    # 启动服务器
    await server.start()


if __name__ == "__main__":
    asyncio.run(main())
