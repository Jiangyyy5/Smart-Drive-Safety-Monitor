#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Flask RESTful API 路由。供微信小程序调用。"""

import time
import hashlib
from flask import Blueprint, request, jsonify, Response

api_bp = Blueprint('api', __name__)

# 这些对象由 app.py 在创建蓝图后注入
state = None
db = None
streamer = None


def init_api(_state, _db, _streamer):
    """注入依赖。"""
    global state, db, streamer
    state = _state
    db = _db
    streamer = _streamer


def _hash_password(password):
    """简单密码哈希（SHA256）。"""
    return hashlib.sha256(password.encode()).hexdigest()


# ==================== 认证 ====================
@api_bp.route('/register', methods=['POST'])
def register():
    """用户注册。
    POST JSON: {phone, password, guardian_name?, guardian_phone?}
    """
    data = request.get_json()
    phone = data.get('phone', '').strip()
    password = data.get('password', '').strip()

    if not phone or not password:
        return jsonify({'success': False, 'message': '手机号和密码不能为空'}), 400
    if len(password) < 6:
        return jsonify({'success': False, 'message': '密码至少6位'}), 400

    success, msg = db.register_user(
        phone=phone,
        password=_hash_password(password),
        guardian_name=data.get('guardian_name', ''),
        guardian_phone=data.get('guardian_phone', '')
    )
    return jsonify({'success': success, 'message': msg})


@api_bp.route('/login', methods=['POST'])
def login():
    """用户登录。
    POST JSON: {phone, password}
    """
    data = request.get_json()
    phone = data.get('phone', '').strip()
    password = data.get('password', '').strip()

    # 先检查手机号是否已注册
    exists = db.check_phone_exists(phone)
    if not exists:
        return jsonify({'success': False, 'message': '该手机号尚未注册，请先注册'}), 401

    user = db.login_user(phone, _hash_password(password))
    if user:
        return jsonify({
            'success': True,
            'message': '登录成功',
            'user': {
                'id': user['id'],
                'phone': user['phone'],
                'guardian_name': user['guardian_name'],
                'guardian_phone': user['guardian_phone'],
            }
        })
    return jsonify({'success': False, 'message': '密码错误，请重新输入'}), 401


# ==================== 状态查询 ====================
@api_bp.route('/status', methods=['GET'])
def get_status():
    """获取系统完整状态。"""
    if state is None:
        return jsonify({'error': '系统未初始化'}), 503
    return jsonify(state.get_snapshot())


@api_bp.route('/sensors', methods=['GET'])
def get_sensors():
    """获取传感器数据。"""
    if state is None:
        return jsonify({'error': '系统未初始化'}), 503
    return jsonify(state.get_sensor_data())


# ==================== 报警 ====================
@api_bp.route('/alarms', methods=['GET'])
def get_alarms():
    """获取报警记录列表。"""
    limit = request.args.get('limit', 50, type=int)
    alarms = db.get_alarms(limit)
    return jsonify({'alarms': alarms})


@api_bp.route('/alarms/report', methods=['POST'])
def report_alarm():
    """小程序上报报警，写入报警记录（供「报警记录」页展示）。"""
    data = request.get_json(silent=True) or {}
    alarm_type = data.get('alarm_type', 'child_stranding')
    message = data.get('message', '').strip()
    if not message:
        return jsonify({'success': False, 'message': '缺少报警内容'}), 400
    if db is None:
        return jsonify({'success': False, 'message': '数据库未初始化'}), 503
    db.add_alarm(alarm_type, message)
    return jsonify({'success': True, 'message': '报警已记录'})


@api_bp.route('/alarms/latest', methods=['GET'])
def get_latest_alarm():
    """获取最新报警（供小程序轮询）。"""
    alarm = state.latest_alarm if state else None
    if alarm:
        return jsonify({'has_alarm': True, 'alarm': alarm})
    return jsonify({'has_alarm': False, 'alarm': None})


# ==================== 视频流 ====================
@api_bp.route('/video_feed')
def video_feed():
    """MJPEG 视频流（供小程序 image 组件使用）。"""
    if streamer is None or not streamer.is_running:
        return jsonify({'error': '视频流不可用'}), 503
    return Response(
        streamer.generate_mjpeg(),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )


@api_bp.route('/snapshot')
def snapshot():
    """获取单帧快照（JPEG）。"""
    if streamer is None:
        return jsonify({'error': '视频流不可用'}), 503
    jpeg = streamer.get_jpeg(quality=80)
    if jpeg is None:
        return jsonify({'error': '获取画面失败'}), 500
    return Response(jpeg, mimetype='image/jpeg')


# ==================== 设置 ====================
@api_bp.route('/settings', methods=['GET', 'PUT'])
def settings():
    """获取或更新设置。"""
    if request.method == 'GET':
        guardian_phone = db.get_setting('guardian_phone', '')
        temp_high = db.get_setting('temp_threshold_high', '35.0')
        co2_threshold = db.get_setting('co2_threshold', '1500')
        return jsonify({
            'guardian_phone': guardian_phone,
            'temp_threshold_high': float(temp_high),
            'co2_threshold': int(co2_threshold),
        })
    elif request.method == 'PUT':
        data = request.get_json()
        if 'guardian_phone' in data:
            db.set_setting('guardian_phone', data['guardian_phone'])
        if 'temp_threshold_high' in data:
            db.set_setting('temp_threshold_high', data['temp_threshold_high'])
        if 'co2_threshold' in data:
            db.set_setting('co2_threshold', data['co2_threshold'])
        return jsonify({'success': True, 'message': '设置已更新'})


# ==================== 家庭成员 ====================
@api_bp.route('/family', methods=['GET'])
def get_family():
    """获取家庭成员列表。Query: user_id"""
    user_id = request.args.get('user_id', type=int)
    if not user_id:
        return jsonify({'success': False, 'message': '缺少 user_id'}), 400
    members = db.get_family_members(user_id)
    return jsonify({'success': True, 'family_members': members})


@api_bp.route('/family', methods=['POST'])
def add_family():
    """添加家庭成员。
    POST JSON: {user_id, name, relation, phone}
    """
    data = request.get_json()
    user_id = data.get('user_id')
    name = data.get('name', '').strip()
    relation = data.get('relation', '').strip()
    phone = data.get('phone', '').strip()

    if not user_id or not name:
        return jsonify({'success': False, 'message': '缺少必要参数'}), 400

    member_id = db.add_family_member(user_id, name, relation, phone)
    return jsonify({
        'success': True,
        'message': '添加成功',
        'member': {'id': member_id, 'name': name, 'relation': relation, 'phone': phone}
    })


@api_bp.route('/family/<int:member_id>', methods=['DELETE'])
def delete_family(member_id):
    """删除家庭成员。Query: user_id"""
    user_id = request.args.get('user_id', type=int)
    if not user_id:
        return jsonify({'success': False, 'message': '缺少 user_id'}), 400

    deleted = db.delete_family_member(member_id, user_id)
    if deleted:
        return jsonify({'success': True, 'message': '已删除'})
    return jsonify({'success': False, 'message': '删除失败，成员不存在'}), 404


# ==================== 健康检查 ====================
@api_bp.route('/ping', methods=['GET'])
def ping():
    return jsonify({'status': 'ok', 'timestamp': time.time()})
