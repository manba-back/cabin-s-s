"""
主窗口界面

使用tkinter构建的桌面应用程序主界面
提供系统状态显示、设备管理、实验控制等功能
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import asyncio
import threading
from datetime import datetime
from typing import Optional


class MainWindow:
    """
    主窗口类
    
    提供图形化用户界面，包括：
    - 系统状态显示
    - WebSocket连接状态
    - 蓝牙设备管理
    - 实验控制面板
    - 日志显示
    """
    
    def __init__(self, system):
        """
        初始化主窗口
        
        参数:
            system: BiosignalSystem实例
        """
        self.system = system
        self.root = tk.Tk()
        self.root.title("Cabin Biosignal System - 生理信号采集系统")
        self.root.geometry("900x700")
        self.root.minsize(800, 600)
        
        # 设置窗口关闭处理
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        
        # 创建界面组件
        self._create_widgets()
        
        # 启动后台更新线程
        self.is_running = True
        self.update_thread = threading.Thread(target=self._update_loop)
        self.update_thread.daemon = True
        self.update_thread.start()
    
    def _create_widgets(self):
        """创建界面组件"""
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(4, weight=1)
        
        # ========== 标题 ==========
        title_label = ttk.Label(
            main_frame, 
            text="Cabin Biosignal System",
            font=('Arial', 16, 'bold')
        )
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 10))
        
        # ========== 系统状态面板 ==========
        status_frame = ttk.LabelFrame(main_frame, text="系统状态", padding="10")
        status_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        status_frame.columnconfigure(1, weight=1)
        
        # WebSocket状态
        ttk.Label(status_frame, text="WebSocket服务器:").grid(row=0, column=0, sticky=tk.W)
        self.ws_status_var = tk.StringVar(value="未启动")
        self.ws_status_label = ttk.Label(
            status_frame, 
            textvariable=self.ws_status_var,
            foreground="red"
        )
        self.ws_status_label.grid(row=0, column=1, sticky=tk.W, padx=5)
        
        # 当前实验
        ttk.Label(status_frame, text="当前实验:").grid(row=1, column=0, sticky=tk.W)
        self.experiment_var = tk.StringVar(value="无")
        ttk.Label(status_frame, textvariable=self.experiment_var).grid(row=1, column=1, sticky=tk.W, padx=5)
        
        # 记录状态
        ttk.Label(status_frame, text="记录状态:").grid(row=2, column=0, sticky=tk.W)
        self.recording_var = tk.StringVar(value="停止")
        self.recording_label = ttk.Label(
            status_frame, 
            textvariable=self.recording_var,
            foreground="gray"
        )
        self.recording_label.grid(row=2, column=1, sticky=tk.W, padx=5)
        
        # ========== 设备管理面板 ==========
        device_frame = ttk.LabelFrame(main_frame, text="蓝牙设备管理", padding="10")
        device_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        device_frame.columnconfigure(0, weight=1)
        
        # 设备列表
        device_list_frame = ttk.Frame(device_frame)
        device_list_frame.grid(row=0, column=0, sticky=(tk.W, tk.E))
        device_list_frame.columnconfigure(0, weight=1)
        
        # 设备列表框
        self.device_listbox = tk.Listbox(device_list_frame, height=5)
        self.device_listbox.grid(row=0, column=0, sticky=(tk.W, tk.E))
        
        # 滚动条
        scrollbar = ttk.Scrollbar(device_list_frame, orient=tk.VERTICAL, command=self.device_listbox.yview)
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.device_listbox.configure(yscrollcommand=scrollbar.set)
        
        # 设备操作按钮
        device_btn_frame = ttk.Frame(device_frame)
        device_btn_frame.grid(row=1, column=0, pady=5)
        
        self.scan_btn = ttk.Button(
            device_btn_frame, 
            text="扫描设备",
            command=self._scan_devices
        )
        self.scan_btn.pack(side=tk.LEFT, padx=5)
        
        self.connect_btn = ttk.Button(
            device_btn_frame, 
            text="连接设备",
            command=self._connect_device
        )
        self.connect_btn.pack(side=tk.LEFT, padx=5)
        
        self.disconnect_btn = ttk.Button(
            device_btn_frame, 
            text="断开连接",
            command=self._disconnect_device
        )
        self.disconnect_btn.pack(side=tk.LEFT, padx=5)
        
        # 已连接设备显示
        ttk.Label(device_frame, text="已连接设备:").grid(row=2, column=0, sticky=tk.W, pady=(5, 0))
        self.connected_device_var = tk.StringVar(value="无")
        ttk.Label(device_frame, textvariable=self.connected_device_var).grid(row=3, column=0, sticky=tk.W)
        
        # ========== 实验控制面板 ==========
        control_frame = ttk.LabelFrame(main_frame, text="实验控制", padding="10")
        control_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        # 被试ID输入
        ttk.Label(control_frame, text="被试ID:").grid(row=0, column=0, sticky=tk.W)
        self.subject_id_entry = ttk.Entry(control_frame, width=20)
        self.subject_id_entry.grid(row=0, column=1, sticky=tk.W, padx=5)
        self.subject_id_entry.insert(0, "SUB001")
        
        # 实验协议选择
        ttk.Label(control_frame, text="实验协议:").grid(row=0, column=2, sticky=tk.W, padx=(20, 0))
        self.protocol_var = tk.StringVar(value="default")
        protocol_combo = ttk.Combobox(
            control_frame, 
            textvariable=self.protocol_var,
            values=["default", "resting", "task", "stimulation"],
            width=15,
            state="readonly"
        )
        protocol_combo.grid(row=0, column=3, sticky=tk.W, padx=5)
        
        # 控制按钮
        control_btn_frame = ttk.Frame(control_frame)
        control_btn_frame.grid(row=1, column=0, columnspan=4, pady=10)
        
        self.prepare_btn = ttk.Button(
            control_btn_frame, 
            text="准备实验",
            command=self._prepare_experiment
        )
        self.prepare_btn.pack(side=tk.LEFT, padx=5)
        
        self.start_btn = ttk.Button(
            control_btn_frame, 
            text="开始实验",
            command=self._start_experiment
        )
        self.start_btn.pack(side=tk.LEFT, padx=5)
        
        self.pause_btn = ttk.Button(
            control_btn_frame, 
            text="暂停",
            command=self._pause_experiment
        )
        self.pause_btn.pack(side=tk.LEFT, padx=5)
        
        self.stop_btn = ttk.Button(
            control_btn_frame, 
            text="停止实验",
            command=self._stop_experiment
        )
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        
        # 添加标记按钮
        self.marker_btn = ttk.Button(
            control_btn_frame, 
            text="添加标记",
            command=self._add_marker
        )
        self.marker_btn.pack(side=tk.LEFT, padx=5)
        
        # ========== 日志显示面板 ==========
        log_frame = ttk.LabelFrame(main_frame, text="系统日志", padding="10")
        log_frame.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        # 日志文本框
        self.log_text = scrolledtext.ScrolledText(
            log_frame, 
            wrap=tk.WORD,
            height=15
        )
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 日志按钮
        log_btn_frame = ttk.Frame(log_frame)
        log_btn_frame.grid(row=1, column=0, pady=5)
        
        ttk.Button(
            log_btn_frame, 
            text="清空日志",
            command=self._clear_log
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            log_btn_frame, 
            text="保存日志",
            command=self._save_log
        ).pack(side=tk.LEFT, padx=5)
        
        # 初始日志
        self._log("系统初始化完成")
        self._log("等待WebSocket服务器启动...")
    
    def _update_loop(self):
        """后台更新循环"""
        while self.is_running:
            try:
                # 更新状态显示
                self.root.after(0, self._update_status)
                
                # 每秒更新一次
                import time
                time.sleep(1)
                
            except Exception as e:
                print(f"更新循环错误: {e}")
    
    def _update_status(self):
        """更新状态显示"""
        try:
            # 更新WebSocket状态
            if self.system.ws_server.is_running:
                self.ws_status_var.set("运行中 (ws://0.0.0.0:8765)")
                self.ws_status_label.configure(foreground="green")
            else:
                self.ws_status_var.set("未启动")
                self.ws_status_label.configure(foreground="red")
            
            # 更新实验状态
            if self.system.current_experiment_id:
                self.experiment_var.set(f"ID: {self.system.current_experiment_id}")
            else:
                self.experiment_var.set("无")
            
            # 更新记录状态
            if self.system.is_recording:
                self.recording_var.set("正在记录")
                self.recording_label.configure(foreground="green")
            else:
                self.recording_var.set("停止")
                self.recording_label.configure(foreground="gray")
            
            # 更新已连接设备
            if self.system.connected_device:
                device_info = self.system.bt_manager.devices.get(self.system.connected_device)
                if device_info:
                    self.connected_device_var.set(f"{device_info.name} ({device_info.address})")
                else:
                    self.connected_device_var.set(self.system.connected_device)
            else:
                self.connected_device_var.set("无")
                
        except Exception as e:
            print(f"更新状态错误: {e}")
    
    def _log(self, message: str):
        """
        添加日志
        
        参数:
            message: 日志消息
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_message = f"[{timestamp}] {message}\n"
        
        self.log_text.insert(tk.END, log_message)
        self.log_text.see(tk.END)  # 滚动到底部
    
    def _clear_log(self):
        """清空日志"""
        self.log_text.delete(1.0, tk.END)
    
    def _save_log(self):
        """保存日志到文件"""
        from tkinter import filedialog
        
        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(self.log_text.get(1.0, tk.END))
                self._log(f"日志已保存到: {filename}")
            except Exception as e:
                messagebox.showerror("错误", f"保存日志失败: {e}")
    
    # ========== 设备操作 ==========
    
    def _scan_devices(self):
        """扫描蓝牙设备"""
        self._log("开始扫描蓝牙设备...")
        self.scan_btn.configure(state=tk.DISABLED)
        
        async def scan():
            try:
                devices = await self.system.bt_manager.scan_devices(timeout=10.0)
                
                # 更新设备列表
                self.device_listbox.delete(0, tk.END)
                for device in devices:
                    self.device_listbox.insert(
                        tk.END, 
                        f"{device.name} ({device.address}) - RSSI: {device.rssi}dBm"
                    )
                
                self._log(f"扫描完成，发现 {len(devices)} 个设备")
                
            except Exception as e:
                self._log(f"扫描失败: {e}")
                messagebox.showerror("错误", f"扫描设备失败: {e}")
            finally:
                self.scan_btn.configure(state=tk.NORMAL)
        
        # 在新线程中运行异步任务
        threading.Thread(target=lambda: asyncio.run(scan())).start()
    
    def _connect_device(self):
        """连接选中的设备"""
        selection = self.device_listbox.curselection()
        if not selection:
            messagebox.showwarning("警告", "请先选择一个设备")
            return
        
        # 获取设备地址
        device_text = self.device_listbox.get(selection[0])
        # 从文本中提取地址 (格式: "Name (Address) - RSSI: XXdBm")
        address = device_text.split("(")[1].split(")")[0]
        
        self._log(f"正在连接设备: {address}")
        self.connect_btn.configure(state=tk.DISABLED)
        
        async def connect():
            try:
                success = await self.system.bt_manager.connect_device(address)
                if success:
                    self._log(f"设备连接成功: {address}")
                else:
                    self._log(f"设备连接失败: {address}")
                    messagebox.showerror("错误", "设备连接失败")
            except Exception as e:
                self._log(f"连接错误: {e}")
                messagebox.showerror("错误", f"连接设备失败: {e}")
            finally:
                self.connect_btn.configure(state=tk.NORMAL)
        
        threading.Thread(target=lambda: asyncio.run(connect())).start()
    
    def _disconnect_device(self):
        """断开设备连接"""
        if not self.system.connected_device:
            messagebox.showwarning("警告", "没有已连接的设备")
            return
        
        self._log("正在断开设备连接...")
        
        async def disconnect():
            try:
                await self.system.bt_manager.disconnect_all()
                self._log("设备已断开")
            except Exception as e:
                self._log(f"断开连接错误: {e}")
        
        threading.Thread(target=lambda: asyncio.run(disconnect())).start()
    
    # ========== 实验控制 ==========
    
    def _prepare_experiment(self):
        """准备实验"""
        subject_id = self.subject_id_entry.get().strip()
        if not subject_id:
            messagebox.showwarning("警告", "请输入被试ID")
            return
        
        protocol = self.protocol_var.get()
        
        self._log(f"准备实验 - 被试: {subject_id}, 协议: {protocol}")
        
        async def prepare():
            try:
                message = type('Message', (), {
                    'subject_id': subject_id,
                    'protocol': protocol,
                    'data': None
                })()
                
                result = await self.system._handle_prepare(message)
                self._log(f"实验准备完成: ID={result['experiment_id']}")
                messagebox.showinfo("成功", f"实验准备完成\n实验ID: {result['experiment_id']}")
                
            except Exception as e:
                self._log(f"准备实验失败: {e}")
                messagebox.showerror("错误", f"准备实验失败: {e}")
        
        threading.Thread(target=lambda: asyncio.run(prepare())).start()
    
    def _start_experiment(self):
        """开始实验"""
        if not self.system.current_experiment_id:
            messagebox.showwarning("警告", "请先准备实验")
            return
        
        self._log("开始实验...")
        
        async def start():
            try:
                message = type('Message', (), {'data': None})()
                await self.system._handle_start(message)
                self._log("实验已开始")
            except Exception as e:
                self._log(f"开始实验失败: {e}")
                messagebox.showerror("错误", f"开始实验失败: {e}")
        
        threading.Thread(target=lambda: asyncio.run(start())).start()
    
    def _pause_experiment(self):
        """暂停实验"""
        if not self.system.is_recording:
            messagebox.showwarning("警告", "实验未在运行")
            return
        
        self._log("暂停实验...")
        
        async def pause():
            try:
                message = type('Message', (), {'data': None})()
                await self.system._handle_pause(message)
                self._log("实验已暂停")
            except Exception as e:
                self._log(f"暂停实验失败: {e}")
        
        threading.Thread(target=lambda: asyncio.run(pause())).start()
    
    def _stop_experiment(self):
        """停止实验"""
        if not self.system.current_experiment_id:
            messagebox.showwarning("警告", "没有正在运行的实验")
            return
        
        if not messagebox.askyesno("确认", "确定要停止实验吗？"):
            return
        
        self._log("停止实验...")
        
        async def stop():
            try:
                message = type('Message', (), {'data': None})()
                result = await self.system._handle_stop(message)
                self._log(f"实验已停止: ID={result.get('experiment_id')}")
                messagebox.showinfo("成功", "实验已停止")
            except Exception as e:
                self._log(f"停止实验失败: {e}")
        
        threading.Thread(target=lambda: asyncio.run(stop())).start()
    
    def _add_marker(self):
        """添加事件标记"""
        if not self.system.is_recording:
            messagebox.showwarning("警告", "实验未在记录状态")
            return
        
        # 创建标记输入对话框
        marker_window = tk.Toplevel(self.root)
        marker_window.title("添加标记")
        marker_window.geometry("300x150")
        marker_window.transient(self.root)
        marker_window.grab_set()
        
        ttk.Label(marker_window, text="标记名称:").pack(pady=10)
        marker_entry = ttk.Entry(marker_window, width=30)
        marker_entry.pack(pady=5)
        marker_entry.focus()
        
        def confirm():
            marker = marker_entry.get().strip()
            if marker:
                self._log(f"添加标记: {marker}")
                
                async def add_marker():
                    try:
                        message = type('Message', (), {'data': {'marker': marker}})()
                        await self.system._handle_marker(message)
                    except Exception as e:
                        self._log(f"添加标记失败: {e}")
                
                threading.Thread(target=lambda: asyncio.run(add_marker())).start()
                marker_window.destroy()
        
        ttk.Button(marker_window, text="确定", command=confirm).pack(pady=10)
    
    def _on_close(self):
        """窗口关闭处理"""
        if messagebox.askyesno("确认", "确定要关闭系统吗？"):
            self._log("正在关闭系统...")
            self.is_running = False
            
            # 停止系统
            async def shutdown():
                await self.system.stop()
            
            threading.Thread(target=lambda: asyncio.run(shutdown())).start()
            
            self.root.destroy()
    
    def run(self):
        """运行GUI"""
        self.root.mainloop()


def run_gui(system):
    """
    运行GUI界面
    
    参数:
        system: BiosignalSystem实例
    """
    window = MainWindow(system)
    window.run()
