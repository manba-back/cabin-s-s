"""
蓝牙设备管理模块

提供蓝牙BLE设备的扫描、连接和数据采集功能
支持多种生理信号设备（EEG耳机、心率带等）
"""

from .device_manager import BluetoothDeviceManager, DeviceCallback, DeviceInfo, BiosignalData

__all__ = ['BluetoothDeviceManager', 'DeviceCallback', 'DeviceInfo', 'BiosignalData']
