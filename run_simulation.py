import asyncio
import logging
import sys
from main import BiosignalSystem

# Configure logging to file and stdout
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s',
    handlers=[
        logging.FileHandler("simulation_result.log", mode='w', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("Simulation")

def log(msg):
    logger.info(msg)
    # Also print to stdout directly just in case
    print(msg)

async def run_simulation():
    log("\n=== START SIMULATION ===")
    
    # 1. 初始化系统
    log("[1/8] Init System...")
    system = BiosignalSystem(port=8765)
    
    try:
        await system.start()
        log("      System Started")

        # 2. 扫描设备
        log("\n[2/8] Scanning Devices...")
        devices = await system.bt_manager.scan_devices(timeout=2.0)
        
        target_device = None
        for dev in devices:
            if "Simulated" in dev.name:
                target_device = dev
                break
        
        if not target_device and devices:
            target_device = devices[0]

        if not target_device:
            log("      [ERROR] No devices found!")
            return
        
        log(f"      Found Device: {target_device.name} ({target_device.address})")

        # 3. 连接设备
        log(f"\n[3/8] Connecting to {target_device.address}...")
        success = await system.bt_manager.connect_device(target_device.address)
        if not success:
            log("      [ERROR] Connection Failed")
            return
        log("      Connected!")

        # 4. 准备实验
        log("\n[4/8] Preparing Experiment (Subject: TEST_USER_001)...")
        class MockMessage:
            def __init__(self, subject_id, protocol, data):
                self.subject_id = subject_id
                self.protocol = protocol
                self.data = data
        
        msg_prepare = MockMessage('TEST_USER_001', 'SIMULATION_TEST', None)
        
        result = await system._handle_prepare(msg_prepare)
        exp_id = result['experiment_id']
        log(f"      Experiment Ready, ID: {exp_id}")

        # 5. 开始记录
        log("\n[5/8] Start Recording...")
        msg_start = MockMessage(None, None, None)
        await system._handle_start(msg_start)
        log("      Recording... (Waiting 5s)")

        # 6. 等待并发送标记
        await asyncio.sleep(2)
        log("\n[6/8] Sending Marker 'Stimulus_A'...")
        msg_marker = MockMessage(None, None, {'marker': 'Stimulus_A'})
        await system._handle_marker(msg_marker)
        log("      Marker Recorded")
        
        await asyncio.sleep(3)

        # 7. 停止记录
        log("\n[7/8] Stop Recording...")
        msg_stop = MockMessage(None, None, None)
        await system._handle_stop(msg_stop)
        log("      Recording Stopped")

        # 8. 验证数据
        log("\n[8/8] Verifying Database...")
        
        cursor = system.db.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM biosignal_data WHERE experiment_id = ?", (exp_id,))
        row = cursor.fetchone()
        data_count = row[0] if row else 0
        
        cursor.execute("SELECT COUNT(*) FROM event_markers WHERE experiment_id = ?", (exp_id,))
        row = cursor.fetchone()
        marker_count = row[0] if row else 0
        
        log(f"      - Data Rows: {data_count}")
        log(f"      - Markers: {marker_count}")

        if data_count > 0:
            log("\n[SUCCESS] Simulation Passed! Data flow is working.")
        else:
            log("\n[FAILURE] No data recorded!")

    except Exception as e:
        log(f"\n[EXCEPTION] Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        log("\n=== Cleanup ===")
        try:
            await system.stop()
        except:
            pass
        log("System Closed")

if __name__ == "__main__":
    try:
        asyncio.run(run_simulation())
    except KeyboardInterrupt:
        pass
