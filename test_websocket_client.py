
import asyncio
import websockets
import json
import logging
from typing import Dict, Optional
from dataclasses import dataclass, asdict
from datetime import datetime

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("TestClient")

@dataclass
class CommandMessage:
    """命令消息数据类"""
    command: str
    experiment_id: Optional[int] = None
    subject_id: Optional[str] = None
    protocol: Optional[str] = None
    timestamp: Optional[float] = None
    data: Optional[Dict] = None
    
    def to_json(self) -> str:
        return json.dumps(asdict(self), default=str)

async def test_websocket():
    uri = "ws://localhost:8765"
    logger.info(f"Connecting to {uri}...")
    
    try:
        async with websockets.connect(uri) as websocket:
            logger.info("Connected!")
            
            # 1. Wait for welcome message
            response = await websocket.recv()
            logger.info(f"Received welcome: {response}")
            
            # 2. Send 'prepare' command
            cmd = CommandMessage(
                command="prepare",
                subject_id="TEST_SUB_001",
                protocol="test_protocol"
            )
            logger.info(f"Sending prepare command: {cmd.to_json()}")
            await websocket.send(cmd.to_json())
            
            response = await websocket.recv()
            logger.info(f"Received prepare response: {response}")
            
            # Parse response to get experiment_id if available
            resp_data = json.loads(response)
            exp_id = resp_data.get("experiment_id")
            
            # 3. Send 'start' command
            cmd = CommandMessage(command="start", experiment_id=exp_id)
            logger.info(f"Sending start command: {cmd.to_json()}")
            await websocket.send(cmd.to_json())
            
            response = await websocket.recv()
            logger.info(f"Received start response: {response}")
            
            # 4. Send 'marker' command
            cmd = CommandMessage(command="marker", experiment_id=exp_id, data={"marker": "Test_Marker_1"})
            logger.info(f"Sending marker command: {cmd.to_json()}")
            await websocket.send(cmd.to_json())
            
            response = await websocket.recv()
            logger.info(f"Received marker response: {response}")

            # 5. Send 'stop' command
            cmd = CommandMessage(command="stop", experiment_id=exp_id)
            logger.info(f"Sending stop command: {cmd.to_json()}")
            await websocket.send(cmd.to_json())
            
            response = await websocket.recv()
            logger.info(f"Received stop response: {response}")
            
            logger.info("Test completed successfully")
            
    except Exception as e:
        logger.error(f"Test failed: {e}")

if __name__ == "__main__":
    asyncio.run(test_websocket())
