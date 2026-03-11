"""
SQLite数据库管理模块

提供数据库的初始化、连接、数据存储和查询功能
"""

import sqlite3
import json
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class SubjectInfo:
    """被试信息数据类"""
    id: str
    name: str
    age: int
    gender: str
    notes: str = ""
    created_at: str = ""


@dataclass
class ExperimentConfig:
    """实验配置数据类"""
    id: int
    subject_id: str
    protocol: str
    sampling_rate: int
    channels: int
    created_at: str


@dataclass
class BiosignalData:
    """生物信号数据类"""
    id: int
    experiment_id: int
    timestamp: float
    channel_data: List[float]
    event_marker: Optional[str] = None


class DatabaseManager:
    """
    SQLite数据库管理器
    
    管理所有与生理信号采集相关的数据存储
    包括：被试信息、实验配置、原始数据、事件标记
    """
    
    def __init__(self, db_path: str = "cabin_biosignal.db"):
        """
        初始化数据库管理器
        
        参数:
            db_path: 数据库文件路径，默认为当前目录下的 cabin_biosignal.db
        """
        self.db_path = db_path
        self.conn = None
        self.cursor = None
        self._init_database()
    
    def _init_database(self):
        """初始化数据库连接和表结构"""
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self._create_tables()
    
    def _create_tables(self):
        """创建数据库表结构"""
        
        # 被试信息表
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS subjects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                age INTEGER,
                gender TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # 实验配置表
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS experiments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id TEXT NOT NULL,
                protocol TEXT NOT NULL,
                sampling_rate INTEGER DEFAULT 250,
                channels INTEGER DEFAULT 8,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                started_at TIMESTAMP,
                ended_at TIMESTAMP,
                FOREIGN KEY (subject_id) REFERENCES subjects(id)
            )
        """)
        
        # 生物信号数据表
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS biosignal_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                experiment_id INTEGER NOT NULL,
                timestamp REAL NOT NULL,
                channel_data TEXT NOT NULL,
                event_marker TEXT,
                FOREIGN KEY (experiment_id) REFERENCES experiments(id)
            )
        """)
        
        # 事件标记表
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS event_markers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                experiment_id INTEGER NOT NULL,
                timestamp REAL NOT NULL,
                marker_type TEXT NOT NULL,
                marker_value TEXT,
                description TEXT,
                FOREIGN KEY (experiment_id) REFERENCES experiments(id)
            )
        """)
        
        # 设备连接记录表
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS device_connections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_name TEXT NOT NULL,
                device_address TEXT,
                connection_type TEXT,
                status TEXT,
                connected_at TIMESTAMP,
                disconnected_at TIMESTAMP
            )
        """)
        
        self.conn.commit()
    
    # ==================== 被试信息管理 ====================
    
    def add_subject(self, subject_id: str, name: str, age: int, 
                    gender: str, notes: str = "") -> bool:
        """
        添加被试信息
        
        参数:
            subject_id: 被试唯一ID
            name: 被试姓名
            age: 年龄
            gender: 性别
            notes: 备注
            
        返回:
            bool: 是否添加成功
        """
        try:
            self.cursor.execute("""
                INSERT INTO subjects (id, name, age, gender, notes)
                VALUES (?, ?, ?, ?, ?)
            """, (subject_id, name, age, gender, notes))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            print(f"被试ID {subject_id} 已存在")
            return False
        except Exception as e:
            print(f"添加被试失败: {e}")
            return False
    
    def get_subject(self, subject_id: str) -> Optional[SubjectInfo]:
        """获取被试信息"""
        self.cursor.execute(
            "SELECT * FROM subjects WHERE id = ?", (subject_id,)
        )
        row = self.cursor.fetchone()
        if row:
            return SubjectInfo(*row)
        return None
    
    def get_all_subjects(self) -> List[SubjectInfo]:
        """获取所有被试信息"""
        self.cursor.execute("SELECT * FROM subjects ORDER BY created_at DESC")
        rows = self.cursor.fetchall()
        return [SubjectInfo(*row) for row in rows]
    
    # ==================== 实验管理 ====================
    
    def create_experiment(self, subject_id: str, protocol: str,
                         sampling_rate: int = 250, channels: int = 8) -> int:
        """
        创建新实验
        
        参数:
            subject_id: 被试ID
            protocol: 实验协议名称
            sampling_rate: 采样率
            channels: 通道数
            
        返回:
            int: 实验ID
        """
        self.cursor.execute("""
            INSERT INTO experiments (subject_id, protocol, sampling_rate, channels)
            VALUES (?, ?, ?, ?)
        """, (subject_id, protocol, sampling_rate, channels))
        self.conn.commit()
        return self.cursor.lastrowid
    
    def start_experiment(self, experiment_id: int):
        """标记实验开始"""
        self.cursor.execute("""
            UPDATE experiments 
            SET status = 'running', started_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (experiment_id,))
        self.conn.commit()
    
    def end_experiment(self, experiment_id: int):
        """标记实验结束"""
        self.cursor.execute("""
            UPDATE experiments 
            SET status = 'completed', ended_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (experiment_id,))
        self.conn.commit()
    
    def get_experiment(self, experiment_id: int) -> Optional[Dict]:
        """获取实验信息"""
        self.cursor.execute("""
            SELECT e.*, s.name as subject_name 
            FROM experiments e
            JOIN subjects s ON e.subject_id = s.id
            WHERE e.id = ?
        """, (experiment_id,))
        row = self.cursor.fetchone()
        if row:
            return {
                'id': row[0],
                'subject_id': row[1],
                'protocol': row[2],
                'sampling_rate': row[3],
                'channels': row[4],
                'status': row[5],
                'created_at': row[6],
                'started_at': row[7],
                'ended_at': row[8],
                'subject_name': row[9]
            }
        return None
    
    # ==================== 数据存储 ====================
    
    def save_biosignal_data(self, experiment_id: int, timestamp: float,
                           channel_data: List[float], 
                           event_marker: Optional[str] = None):
        """
        保存生物信号数据
        
        参数:
            experiment_id: 实验ID
            timestamp: 时间戳
            channel_data: 通道数据列表
            event_marker: 事件标记（可选）
        """
        # 将列表转换为JSON字符串存储
        channel_data_json = json.dumps(channel_data)
        
        self.cursor.execute("""
            INSERT INTO biosignal_data (experiment_id, timestamp, channel_data, event_marker)
            VALUES (?, ?, ?, ?)
        """, (experiment_id, timestamp, channel_data_json, event_marker))
        self.conn.commit()

    def save_event_marker(self, experiment_id: int, timestamp: float,
                         marker_type: str, marker_value: str = "",
                         description: str = ""):
        """
        保存事件标记
        
        参数:
            experiment_id: 实验ID
            timestamp: 时间戳
            marker_type: 标记类型（如 'start', 'pause', 'marker'）
            marker_value: 标记值
            description: 描述
        """
        self.cursor.execute("""
            INSERT INTO event_markers (experiment_id, timestamp, marker_type, marker_value, description)
            VALUES (?, ?, ?, ?, ?)
        """, (experiment_id, timestamp, marker_type, marker_value, description))
        self.conn.commit()


    def get_biosignal_data(self, experiment_id: int, 
                          start_time: Optional[float] = None,
                          end_time: Optional[float] = None) -> List[Dict]:
        """
        获取生物信号数据
        
        参数:
            experiment_id: 实验ID
            start_time: 开始时间戳（可选）
            end_time: 结束时间戳（可选）
            
        返回:
            List[Dict]: 数据列表
        """
        query = "SELECT id, experiment_id, timestamp, channel_data, event_marker FROM biosignal_data WHERE experiment_id = ?"
        params = [experiment_id]
        
        if start_time is not None:
            query += " AND timestamp >= ?"
            params.append(start_time)
        
        if end_time is not None:
            query += " AND timestamp <= ?"
            params.append(end_time)
            
        query += " ORDER BY timestamp"
        
        self.cursor.execute(query, tuple(params))
        
        rows = self.cursor.fetchall()
        data = []
        for row in rows:
            data.append({
                'id': row[0],
                'experiment_id': row[1],
                'timestamp': row[2],
                'channel_data': json.loads(row[3]),
                'event_marker': row[4]
            })
        return data
    
    def get_pending_uploads(self, limit: int = 100) -> List[Tuple[int, float]]:
        """
        获取待上传的数据游标
        (目前仅作为预留接口，实际需配合 upload_status 表)
        """
        # [DEPLOY] 实际部署时，应在数据库增加一个表专门记录上传状态，
        # 或者在 biosignal_data 表中增加 'uploaded' 字段
        return []

    def get_biosignal_chunk(self, experiment_id: int, start_id: int, limit: int = 1000) -> List[Dict]:
        """
        分片获取生物信号数据（用于上传）
        
        参数:
            experiment_id: 实验ID
            start_id: 起始记录ID
            limit: 限制条数
        """
        self.cursor.execute("""
            SELECT id, experiment_id, timestamp, channel_data, event_marker 
            FROM biosignal_data 
            WHERE experiment_id = ? AND id > ?
            ORDER BY id ASC
            LIMIT ?
        """, (experiment_id, start_id, limit))
        
        rows = self.cursor.fetchall()
        data = []
        for row in rows:
            data.append({
                'id': row[0],
                'experiment_id': row[1],
                'timestamp': row[2],
                'channel_data': json.loads(row[3]),
                'event_marker': row[4]
            })
        return data
    
    def get_event_markers(self, experiment_id: int) -> List[Dict]:
        """获取实验的所有事件标记"""
        self.cursor.execute("""
            SELECT * FROM event_markers 
            WHERE experiment_id = ?
            ORDER BY timestamp
        """, (experiment_id,))
        
        rows = self.cursor.fetchall()
        return [{
            'id': row[0],
            'experiment_id': row[1],
            'timestamp': row[2],
            'marker_type': row[3],
            'marker_value': row[4],
            'description': row[5]
        } for row in rows]

    # ==================== 设备连接记录 ====================
    
    def record_device_connection(self, device_name: str, device_address: str,
                                 connection_type: str = "bluetooth") -> int:
        """
        记录设备连接
        
        返回:
            int: 连接记录ID
        """
        self.cursor.execute("""
            INSERT INTO device_connections (device_name, device_address, connection_type, status, connected_at)
            VALUES (?, ?, ?, 'connected', CURRENT_TIMESTAMP)
        """, (device_name, device_address, connection_type))
        self.conn.commit()
        return self.cursor.lastrowid
    
    def record_device_disconnection(self, connection_id: int):
        """记录设备断开连接"""
        self.cursor.execute("""
            UPDATE device_connections 
            SET status = 'disconnected', disconnected_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (connection_id,))
        self.conn.commit()
    
    # ==================== 数据导出 ====================
    
    def export_experiment_data(self, experiment_id: int, 
                               output_path: str,
                               format: str = "csv"):
        """
        导出实验数据
        
        参数:
            experiment_id: 实验ID
            output_path: 输出文件路径
            format: 输出格式 ('csv' 或 'json')
        """
        data = self.get_biosignal_data(experiment_id)
        markers = self.get_event_markers(experiment_id)
        
        if format == "json":
            export_data = {
                'experiment_id': experiment_id,
                'data': data,
                'markers': markers
            }
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, ensure_ascii=False, indent=2)
        
        elif format == "csv":
            import csv
            with open(output_path, 'w', newline='', encoding='utf-8') as f:
                if data:
                    # 获取通道数
                    num_channels = len(data[0]['channel_data'])
                    headers = ['timestamp'] + [f'channel_{i+1}' for i in range(num_channels)] + ['event_marker']
                    
                    writer = csv.writer(f)
                    writer.writerow(headers)
                    
                    for row in data:
                        writer.writerow([row['timestamp']] + row['channel_data'] + [row['event_marker'] or ''])
        
        print(f"数据已导出到: {output_path}")
    
    def close(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()
    
    def __del__(self):
        """析构函数，确保连接关闭"""
        self.close()
