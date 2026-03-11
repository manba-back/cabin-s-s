
import asyncio
import logging
from bluetooth import BluetoothDeviceManager, DeviceCallback, DeviceInfo, BiosignalData

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("TestBT")

class TestCallback(DeviceCallback):
    def on_connected(self, device_info: DeviceInfo):
        logger.info(f"Callback: Device connected: {device_info.name}")

    def on_disconnected(self, device_info: DeviceInfo):
        logger.info(f"Callback: Device disconnected: {device_info.name}")

    def on_data_received(self, data: BiosignalData):
        # Only log every 10th packet to avoid spam
        # logger.info(f"Callback: Received {data.data_type} data from {data.device_address}: {len(data.channel_data)} channels")
        pass

    def on_error(self, error: Exception):
        logger.error(f"Callback: Error: {error}")

    def on_status_changed(self, address: str, status: str, details: dict):
        logger.info(f"Callback: Status changed for {address}: {status} {details}")

async def test_bluetooth():
    manager = BluetoothDeviceManager()
    callback = TestCallback()
    manager.set_callback(callback)

    # 1. Scan
    logger.info("Scanning for devices...")
    devices = await manager.scan_devices(timeout=2.0)
    
    found_sim_eeg = None
    for dev in devices:
        logger.info(f"Found device: {dev.name} ({dev.address})")
        if dev.address == "SIM_EEG_001":
            found_sim_eeg = dev

    if not found_sim_eeg:
        logger.error("Simulated EEG device not found!")
        return

    # 2. Connect
    logger.info(f"Connecting to {found_sim_eeg.name}...")
    success = await manager.connect_device(found_sim_eeg.address)
    
    if not success:
        logger.error("Failed to connect!")
        return
        
    logger.info("Connected successfully. Waiting for data...")
    
    # 3. Wait for data
    await asyncio.sleep(3.0)
    
    # 4. Disconnect
    logger.info("Disconnecting...")
    await manager.disconnect_device(found_sim_eeg.address)
    logger.info("Disconnected.")

if __name__ == "__main__":
    try:
        asyncio.run(test_bluetooth())
    except KeyboardInterrupt:
        pass
