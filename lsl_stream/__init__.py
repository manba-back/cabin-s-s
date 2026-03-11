"""
LSL数据流模块

提供Lab Streaming Layer协议的数据流输出功能
用于将采集的生理信号数据广播给其他应用程序
"""

from .outlet import LSLOutletManager

__all__ = ['LSLOutletManager']
