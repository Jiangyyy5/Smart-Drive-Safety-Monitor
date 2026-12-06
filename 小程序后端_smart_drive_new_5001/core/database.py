#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SQLite 数据库操作。"""

import sqlite3
import os
import threading
from config import DB_PATH


class Database:
    """本地 SQLite 数据库：存储用户、驾驶记录、报警记录。"""

    def __init__(self, db_path=DB_PATH):
        # 确保 data 目录存在
        db_dir = os.path.dirname(db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)

        self.db_path = db_path
        self._lock = threading.Lock()
        self._init_tables()

    def _get_conn(self):
        """获取数据库连接（每次新建，线程安全）。"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_tables(self):
        """初始化数据库表。"""
        with self._lock:
            conn = self._get_conn()
            c = conn.cursor()

            c.execute('''CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                guardian_name TEXT,
                guardian_phone TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )''')

            c.execute('''CREATE TABLE IF NOT EXISTS driving_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                state TEXT NOT NULL,
                light_level INTEGER,
                temperature REAL,
                humidity REAL,
                co2 INTEGER,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )''')

            c.execute('''CREATE TABLE IF NOT EXISTS alarm_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alarm_type TEXT NOT NULL,
                message TEXT,
                sms_sent INTEGER DEFAULT 0,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )''')

            c.execute('''CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )''')

            c.execute('''CREATE TABLE IF NOT EXISTS family_members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                relation TEXT,
                phone TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )''')

            conn.commit()
            conn.close()

    # ========== 用户操作 ==========
    def register_user(self, phone, password, guardian_name='', guardian_phone=''):
        """注册用户。返回 (success, message)。"""
        with self._lock:
            conn = self._get_conn()
            try:
                c = conn.cursor()
                c.execute(
                    "INSERT INTO users (phone, password, guardian_name, guardian_phone) VALUES (?, ?, ?, ?)",
                    (phone, password, guardian_name, guardian_phone)
                )
                conn.commit()
                return True, '注册成功'
            except sqlite3.IntegrityError:
                return False, '该手机号已注册'
            finally:
                conn.close()

    def check_phone_exists(self, phone):
        """检查手机号是否已注册。"""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("SELECT id FROM users WHERE phone=?", (phone,))
        row = c.fetchone()
        conn.close()
        return row is not None

    def login_user(self, phone, password):
        """登录验证。返回 user dict 或 None。"""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE phone=? AND password=?", (phone, password))
        row = c.fetchone()
        conn.close()
        if row:
            return dict(row)
        return None

    def get_user(self):
        """获取第一个用户（单用户场景）。"""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("SELECT * FROM users LIMIT 1")
        row = c.fetchone()
        conn.close()
        if row:
            return dict(row)
        return None

    def update_guardian_phone(self, phone, guardian_phone):
        """更新监护人手机号。"""
        with self._lock:
            conn = self._get_conn()
            c = conn.cursor()
            c.execute("UPDATE users SET guardian_phone=? WHERE phone=?", (guardian_phone, phone))
            conn.commit()
            conn.close()

    # ========== 驾驶记录 ==========
    def add_driving_record(self, state, light_level=None,
                           temperature=None, humidity=None, co2=None):
        """记录驾驶状态。"""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute(
            "INSERT INTO driving_records (state, light_level, temperature, humidity, co2) VALUES (?, ?, ?, ?, ?)",
            (state, light_level, temperature, humidity, co2)
        )
        conn.commit()
        conn.close()

    def get_recent_records(self, limit=50):
        """获取最近的驾驶记录。"""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("SELECT * FROM driving_records ORDER BY timestamp DESC LIMIT ?", (limit,))
        rows = c.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # ========== 报警记录 ==========
    def add_alarm(self, alarm_type, message):
        """添加报警记录。"""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute(
            "INSERT INTO alarm_records (alarm_type, message) VALUES (?, ?)",
            (alarm_type, message)
        )
        conn.commit()
        conn.close()

    def mark_sms_sent(self):
        """标记最近一条报警的短信已发送。"""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute(
            "UPDATE alarm_records SET sms_sent=1 WHERE id=(SELECT MAX(id) FROM alarm_records)"
        )
        conn.commit()
        conn.close()

    def get_alarms(self, limit=50):
        """获取报警记录。"""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("SELECT * FROM alarm_records ORDER BY timestamp DESC LIMIT ?", (limit,))
        rows = c.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_latest_alarm(self):
        """获取最新一条报警。"""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("SELECT * FROM alarm_records ORDER BY timestamp DESC LIMIT 1")
        row = c.fetchone()
        conn.close()
        if row:
            return dict(row)
        return None

    # ========== 家庭成员 ==========
    def get_family_members(self, user_id):
        """获取指定用户的家庭成员列表。"""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("SELECT id, name, relation, phone FROM family_members WHERE user_id=? ORDER BY id", (user_id,))
        rows = c.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def add_family_member(self, user_id, name, relation, phone):
        """添加家庭成员。返回新增成员的 id。"""
        with self._lock:
            conn = self._get_conn()
            c = conn.cursor()
            c.execute(
                "INSERT INTO family_members (user_id, name, relation, phone) VALUES (?, ?, ?, ?)",
                (user_id, name, relation, phone)
            )
            conn.commit()
            member_id = c.lastrowid
            conn.close()
            return member_id

    def delete_family_member(self, member_id, user_id):
        """删除家庭成员（仅允许删除自己的）。返回是否成功。"""
        with self._lock:
            conn = self._get_conn()
            c = conn.cursor()
            c.execute("DELETE FROM family_members WHERE id=? AND user_id=?", (member_id, user_id))
            deleted = c.rowcount > 0
            conn.commit()
            conn.close()
            return deleted

    # ========== 设置 ==========
    def get_setting(self, key, default=None):
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("SELECT value FROM settings WHERE key=?", (key,))
        row = c.fetchone()
        conn.close()
        if row:
            return row['value']
        return default

    def set_setting(self, key, value):
        with self._lock:
            conn = self._get_conn()
            c = conn.cursor()
            c.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                (key, str(value))
            )
            conn.commit()
            conn.close()
