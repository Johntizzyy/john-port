import zipfile
import os
from pathlib import Path

# Create the complete file structure
files = {
    "attendance/app.py": '''from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_socketio import SocketIO
from flask_migrate import Migrate
from config import Config
from models import db, User
from scheduler import init_scheduler
import os

socketio = SocketIO()
login_manager = LoginManager()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    db.init_app(app)
    socketio.init_app(app, cors_allowed_origins="*")
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    
    migrate = Migrate(app, db)
    
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
    
    from routes.auth import auth_bp
    from routes.dashboard import dashboard_bp
    from routes.devices import devices_bp
    from routes.students import students_bp
    from routes.attendance import attendance_bp
    
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(dashboard_bp, url_prefix='/')
    app.register_blueprint(devices_bp, url_prefix='/devices')
    app.register_blueprint(students_bp, url_prefix='/students')
    app.register_blueprint(attendance_bp, url_prefix='/attendance')
    
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username=app.config['ADMIN_USERNAME']).first():
            admin = User(username=app.config['ADMIN_USERNAME'])
            admin.set_password(app.config['ADMIN_PASSWORD'])
            db.session.add(admin)
            db.session.commit()
        
        init_scheduler(app)
    
    return app, socketio

if __name__ == '__main__':
    app, socketio = create_app()
    socketio.run(app, debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
''',

    "attendance/config.py": '''import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///attendance.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    SCHOOL_NAME = os.environ.get('SCHOOL_NAME', 'TechCounty Academy')
    
    SMS_PROVIDER = os.environ.get('SMS_PROVIDER', 'termii')
    TERMII_API_KEY = os.environ.get('TERMII_API_KEY', '')
    TERMII_SENDER_ID = os.environ.get('TERMII_SENDER_ID', 'TechCounty')
    TWILIO_ACCOUNT_SID = os.environ.get('TWILIO_ACCOUNT_SID', '')
    TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN', '')
    TWILIO_PHONE_NUMBER = os.environ.get('TWILIO_PHONE_NUMBER', '')
    
    SMTP_HOST = os.environ.get('SMTP_HOST', 'smtp.gmail.com')
    SMTP_PORT = int(os.environ.get('SMTP_PORT', 587))
    SMTP_USER = os.environ.get('SMTP_USER', '')
    SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD', '')
    SMTP_FROM_NAME = os.environ.get('SMTP_FROM_NAME', 'TechCounty Attendance')
    SMTP_FROM_EMAIL = os.environ.get('SMTP_FROM_EMAIL', '')
    
    ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
    ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'admin123')
    
    POLLING_INTERVAL_MINUTES = int(os.environ.get('POLLING_INTERVAL_MINUTES', 3))
''',

    "attendance/models.py": '''from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Device(db.Model):
    __tablename__ = 'devices'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    ip_address = db.Column(db.String(50), nullable=False)
    port = db.Column(db.Integer, default=4370)
    location = db.Column(db.String(200))
    serial_number = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True)
    is_online = db.Column(db.Boolean, default=False)
    last_sync = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Student(db.Model):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(50), unique=True, nullable=False)
    full_name = db.Column(db.String(200), nullable=False)
    group_name = db.Column(db.String(100))
    parent_phone = db.Column(db.String(20))
    parent_email = db.Column(db.String(100))
    own_phone = db.Column(db.String(20))
    own_email = db.Column(db.String(100))
    photo_url = db.Column(db.String(500))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class AttendanceLog(db.Model):
    __tablename__ = 'attendance_log'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(50), nullable=False)
    full_name = db.Column(db.String(200), nullable=False)
    device_name = db.Column(db.String(100))
    location = db.Column(db.String(200))
    punch_type = db.Column(db.String(10))
    timestamp = db.Column(db.DateTime, nullable=False)
    method = db.Column(db.String(20))
    notified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        db.UniqueConstraint('user_id', 'timestamp', name='unique_user_timestamp'),
    )

class NotificationLog(db.Model):
    __tablename__ = 'notification_log'
    id = db.Column(db.Integer, primary_key=True)
    attendance_id = db.Column(db.Integer, db.ForeignKey('attendance_log.id'))
    type = db.Column(db.String(20))
    recipient = db.Column(db.String(200))
    status = db.Column(db.String(20))
    error_message = db.Column(db.Text)
    sent_at = db.Column(db.DateTime, default=datetime.utcnow)

class DevicePollingLog(db.Model):
    __tablename__ = 'device_polling_log'
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.Integer, db.ForeignKey('devices.id'))
    status = db.Column(db.String(20))
    records_fetched = db.Column(db.Integer, default=0)
    error_message = db.Column(db.Text)
    polled_at = db.Column(db.DateTime, default=datetime.utcnow)

class Setting(db.Model):
    __tablename__ = 'settings'
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
''',

    "attendance/scheduler.py": '''from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from flask import current_app
from models import db, Device, AttendanceLog, DevicePollingLog, Student
from notifications import send_attendance_notifications
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)
scheduler = BackgroundScheduler()

def poll_device(device):
    """Poll a single ZKTeco device for new attendance records"""
    try:
        from pyzk import zk
        
        zk_instance = zk.ZK(device.ip_address, port=device.port, timeout=10)
        conn = zk_instance.connect()
        
        if not conn:
            device.is_online = False
            db.session.commit()
            return
        
        device.is_online = True
        
        last_sync = device.last_sync or (datetime.utcnow() - timedelta(days=1))
        
        conn.disable_device()
        records = conn.get_attendance()
        
        new_records = []
        for record in records:
            record_time = datetime.fromtimestamp(record.timestamp)
            
            if record_time > last_sync:
                exists = AttendanceLog.query.filter_by(
                    user_id=str(record.user_id),
                    timestamp=record_time
                ).first()
                
                if not exists:
                    student = Student.query.filter_by(user_id=str(record.user_id)).first()
                    punch_type = "IN" if record.status == 0 else "OUT"
                    
                    attendance = AttendanceLog(
                        user_id=str(record.user_id),
                        full_name=student.full_name if student else f"User {record.user_id}",
                        device_name=device.name,
                        location=device.location,
                        punch_type=punch_type,
                        timestamp=record_time,
                        method="fingerprint",
                        notified=False
                    )
                    db.session.add(attendance)
                    new_records.append(attendance)
        
        db.session.commit()
        
        for attendance in new_records:
            send_attendance_notifications(attendance.id)
        
        device.last_sync = datetime.utcnow()
        db.session.commit()
        
        log = DevicePollingLog(
            device_id=device.id,
            status="success",
            records_fetched=len(new_records)
        )
        db.session.add(log)
        db.session.commit()
        
    except Exception as e:
        device.is_online = False
        db.session.commit()
        
        log = DevicePollingLog(
            device_id=device.id,
            status="failed",
            error_message=str(e)
        )
        db.session.add(log)
        db.session.commit()
        logger.error(f"Error polling device {device.name}: {str(e)}")

def poll_all_devices():
    """Poll all active devices"""
    with current_app.app_context():
        devices = Device.query.filter_by(is_active=True).all()
        for device in devices:
            poll_device(device)
        
        from flask_socketio import emit
        emit('attendance_update', {}, namespace='/', broadcast=True)

def init_scheduler(app):
    """Initialize the background scheduler"""
    with app.app_context():
        scheduler.add_job(
            func=poll_all_devices,
            trigger=IntervalTrigger(minutes=app.config['POLLING_INTERVAL_MINUTES']),
            id='poll_devices',
            replace_existing=True
        )
        scheduler.start()
        
        app.logger.info(f"Scheduler started - polling every {app.config['POLLING_INTERVAL_MINUTES']} minutes")
''',

    "attendance/notifications.py": '''import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask import current_app
from models import db, AttendanceLog, Student, NotificationLog
import requests
import logging

logger = logging.getLogger(__name__)

def send_sms(phone_number, message):
    """Send SMS using Termii or Twilio"""
    provider = current_app.config['SMS_PROVIDER']
    
    if provider == 'termii':
        api_key = current_app.config['TERMII_API_KEY']
        sender_id = current_app.config['TERMII_SENDER_ID']
        
        url = "https://api.termii.com/api/sms/send"
        payload = {
            "to": phone_number,
            "from": sender_id,
            "sms": message,
            "type": "plain",
            "api_key": api_key,
            "channel": "generic"
        }
        
        try:
            response = requests.post(url, json=payload, timeout=10)
            result = response.json()
            return result.get('code') == 'ok'
        except Exception as e:
            logger.error(f"Termii SMS error: {str(e)}")
            return False
    
    elif provider == 'twilio':
        from twilio.rest import Client
        
        account_sid = current_app.config['TWILIO_ACCOUNT_SID']
        auth_token = current_app.config['TWILIO_AUTH_TOKEN']
        from_number = current_app.config['TWILIO_PHONE_NUMBER']
        
        try:
            client = Client(account_sid, auth_token)
            message = client.messages.create(
                body=message,
                from_=from_number,
                to=phone_number
            )
            return message.sid is not None
        except Exception as e:
            logger.error(f"Twilio SMS error: {str(e)}")
            return False
    
    return False

def send_email(recipient, subject, html_content):
    """Send HTML email via SMTP"""
    try:
        smtp_host = current_app.config['SMTP_HOST']
        smtp_port = current_app.config['SMTP_PORT']
        smtp_user = current_app.config['SMTP_USER']
        smtp_password = current_app.config['SMTP_PASSWORD']
        from_name = current_app.config['SMTP_FROM_NAME']
        from_email = current_app.config['SMTP_FROM_EMAIL']
        
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = f"{from_name} <{from_email}>"
        msg['To'] = recipient
        
        html_part = MIMEText(html_content, 'html')
        msg.attach(html_part)
        
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
        
        return True
    except Exception as e:
        logger.error(f"Email error: {str(e)}")
        return False

def send_attendance_notifications(attendance_id):
    """Send SMS and email notifications for an attendance record"""
    attendance = AttendanceLog.query.get(attendance_id)
    if not attendance or attendance.notified:
        return
    
    student = Student.query.filter_by(user_id=attendance.user_id).first()
    if not student:
        return
    
    school_name = current_app.config['SCHOOL_NAME']
    
    sms_message = f"[{school_name}] {attendance.full_name} {attendance.punch_type} at {attendance.location or 'School'} on {attendance.timestamp.strftime('%I:%M %p, %b %d, %Y')}. -TechCounty"
    
    sms_sent = False
    if student.parent_phone:
        sms_success = send_sms(student.parent_phone, sms_message)
        if sms_success:
            log = NotificationLog(
                attendance_id=attendance.id,
                type='sms',
                recipient=student.parent_phone,
                status='sent'
            )
            db.session.add(log)
            sms_sent = True
    
    if student.own_phone and student.own_phone != student.parent_phone:
        sms_success = send_sms(student.own_phone, sms_message)
        if sms_success:
            log = NotificationLog(
                attendance_id=attendance.id,
                type='sms',
                recipient=student.own_phone,
                status='sent'
            )
            db.session.add(log)
            sms_sent = True
    
    email_html = f'''
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background: #f8f9fa; padding: 30px; border-radius: 0 0 10px 10px; }}
            .punch-in {{ color: #28a745; font-size: 24px; font-weight: bold; }}
            .punch-out {{ color: #dc3545; font-size: 24px; font-weight: bold; }}
            .info-row {{ margin: 15px 0; padding: 10px; background: white; border-radius: 5px; }}
            .label {{ font-weight: bold; color: #495057; }}
            .footer {{ text-align: center; margin-top: 20px; color: #6c757d; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h2>{school_name}</h2>
                <p>Attendance Notification System</p>
            </div>
            <div class="content">
                <div style="text-align: center;">
                    <h3>Hello {student.full_name},</h3>
                    <div class="{'punch-in' if attendance.punch_type == 'IN' else 'punch-out'}">
                        You have been marked as {attendance.punch_type}
                    </div>
                </div>
                
                <div class="info-row">
                    <span class="label">Student Name:</span> {attendance.full_name}<br>
                    <span class="label">Group/Class:</span> {student.group_name or 'Not specified'}<br>
                    <span class="label">Location:</span> {attendance.location or 'School'}<br>
                    <span class="label">Device:</span> {attendance.device_name or 'Main Terminal'}<br>
                    <span class="label">Time:</span> {attendance.timestamp.strftime('%I:%M %p, %b %d, %Y')}<br>
                    <span class="label">Method:</span> {attendance.method or 'fingerprint'}
                </div>
                
                <p style="text-align: center; margin-top: 20px;">
                    <small>Powered by TechCounty Attendance Management System</small>
                </p>
            </div>
        </div>
    </body>
    </html>
    '''
    
    email_subject = f"Attendance Alert – {attendance.full_name} is now {attendance.punch_type}"
    
    email_sent = False
    if student.parent_email:
        email_success = send_email(student.parent_email, email_subject, email_html)
        if email_success:
            log = NotificationLog(
                attendance_id=attendance.id,
                type='email',
                recipient=student.parent_email,
                status='sent'
            )
            db.session.add(log)
            email_sent = True
    
    if sms_sent or email_sent:
        attendance.notified = True
        db.session.commit()
''',

    "attendance/routes/__init__.py": "# Routes package initialization\n",

    "attendance/routes/auth.py": '''from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_user, logout_user, login_required, current_user
from models import db, User

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard.index'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out', 'info')
    return redirect(url_for('auth.login'))
''',

    "attendance/routes/dashboard.py": '''from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required
from flask_socketio import emit
from models import db, AttendanceLog, Student, Device
from datetime import datetime, date, timedelta
from app import socketio

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
@login_required
def index():
    return render_template('dashboard.html')

@dashboard_bp.route('/api/today-summary')
@login_required
def today_summary():
    today = date.today()
    start_date = datetime.combine(today, datetime.min.time())
    end_date = datetime.combine(today, datetime.max.time())
    
    total_students = Student.query.filter_by(is_active=True).count()
    
    present_students = db.session.query(AttendanceLog.user_id).filter(
        AttendanceLog.punch_type == 'IN',
        AttendanceLog.timestamp.between(start_date, end_date)
    ).distinct().count()
    
    late_cutoff = datetime.combine(today, datetime.strptime('08:30:00', '%H:%M:%S').time())
    late_arrivals = db.session.query(AttendanceLog.user_id).filter(
        AttendanceLog.punch_type == 'IN',
        AttendanceLog.timestamp.between(start_date, end_date),
        AttendanceLog.timestamp > late_cutoff
    ).distinct().count()
    
    absent_students = total_students - present_students
    
    return jsonify({
        'total_students': total_students,
        'present': present_students,
        'absent': absent_students,
        'late': late_arrivals
    })

@dashboard_bp.route('/api/devices-status')
@login_required
def devices_status():
    devices = Device.query.all()
    return jsonify([{
        'id': d.id,
        'name': d.name,
        'location': d.location,
        'is_online': d.is_online,
        'last_sync': d.last_sync.isoformat() if d.last_sync else None
    } for d in devices])

@dashboard_bp.route('/api/recent-attendance')
@login_required
def recent_attendance():
    limit = request.args.get('limit', 50, type=int)
    records = AttendanceLog.query.order_by(AttendanceLog.timestamp.desc()).limit(limit).all()
    
    return jsonify([{
        'id': r.id,
        'full_name': r.full_name,
        'punch_type': r.punch_type,
        'location': r.location,
        'timestamp': r.timestamp.isoformat(),
        'method': r.method
    } for r in records])

@dashboard_bp.route('/api/attendance-table')
@login_required
def attendance_table():
    date_filter = request.args.get('date')
    group_filter = request.args.get('group')
    location_filter = request.args.get('location')
    
    query = AttendanceLog.query
    
    if date_filter:
        filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
        start = datetime.combine(filter_date, datetime.min.time())
        end = datetime.combine(filter_date, datetime.max.time())
        query = query.filter(AttendanceLog.timestamp.between(start, end))
    
    if group_filter:
        query = query.join(Student, AttendanceLog.user_id == Student.user_id).filter(Student.group_name == group_filter)
    
    if location_filter:
        query = query.filter(AttendanceLog.location == location_filter)
    
    records = query.order_by(AttendanceLog.timestamp.desc()).limit(200).all()
    
    return jsonify([{
        'id': r.id,
        'user_id': r.user_id,
        'full_name': r.full_name,
        'punch_type': r.punch_type,
        'location': r.location or 'Main',
        'device_name': r.device_name,
        'timestamp': r.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
        'method': r.method
    } for r in records])

@socketio.on('connect')
def handle_connect():
    emit('connected', {'data': 'Connected to dashboard'})

@socketio.on('request_attendance_update')
def handle_attendance_request():
    records = AttendanceLog.query.order_by(AttendanceLog.timestamp.desc()).limit(20).all()
    emit('attendance_update', [{
        'full_name': r.full_name,
        'punch_type': r.punch_type,
        'location': r.location,
        'timestamp': r.timestamp.isoformat()
    } for r in records])
''',

    "attendance/routes/devices.py": '''from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required
from models import db, Device

devices_bp = Blueprint('devices', __name__)

@devices_bp.route('/')
@login_required
def index():
    devices = Device.query.all()
    return render_template('devices.html', devices=devices)

@devices_bp.route('/add', methods=['POST'])
@login_required
def add_device():
    data = request.form
    
    device = Device(
        name=data.get('name'),
        ip_address=data.get('ip_address'),
        port=int(data.get('port', 4370)),
        location=data.get('location'),
        serial_number=data.get('serial_number'),
        is_active=True
    )
    
    db.session.add(device)
    db.session.commit()
    
    flash('Device added successfully', 'success')
    return redirect(url_for('devices.index'))

@devices_bp.route('/edit/<int:device_id>', methods=['POST'])
@login_required
def edit_device(device_id):
    device = Device.query.get_or_404(device_id)
    data = request.form
    
    device.name = data.get('name')
    device.ip_address = data.get('ip_address')
    device.port = int(data.get('port', 4370))
    device.location = data.get('location')
    device.serial_number = data.get('serial_number')
    device.is_active = data.get('is_active') == 'on'
    
    db.session.commit()
    
    flash('Device updated successfully', 'success')
    return redirect(url_for('devices.index'))

@devices_bp.route('/delete/<int:device_id>', methods=['POST'])
@login_required
def delete_device(device_id):
    device = Device.query.get_or_404(device_id)
    db.session.delete(device)
    db.session.commit()
    
    flash('Device deleted successfully', 'success')
    return redirect(url_for('devices.index'))

@devices_bp.route('/test/<int:device_id>')
@login_required
def test_device(device_id):
    device = Device.query.get_or_404(device_id)
    
    try:
        from pyzk import zk
        zk_instance = zk.ZK(device.ip_address, port=device.port, timeout=5)
        conn = zk_instance.connect()
        
        if conn:
            device.is_online = True
            db.session.commit()
            return jsonify({'status': 'online', 'message': 'Device is reachable'})
        else:
            device.is_online = False
            db.session.commit()
            return jsonify({'status': 'offline', 'message': 'Could not connect to device'})
    except Exception as e:
        device.is_online = False
        db.session.commit()
        return jsonify({'status': 'error', 'message': str(e)})
''',

    "attendance/routes/students.py": '''from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, Response
from flask_login import login_required
from models import db, Student
import csv
import io

students_bp = Blueprint('students', __name__)

@students_bp.route('/')
@login_required
def index():
    students = Student.query.all()
    groups = db.session.query(Student.group_name).distinct().all()
    return render_template('students.html', students=students, groups=[g[0] for g in groups if g[0]])

@students_bp.route('/add', methods=['POST'])
@login_required
def add_student():
    data = request.form
    
    existing = Student.query.filter_by(user_id=data.get('user_id')).first()
    if existing:
        flash('User ID already exists', 'danger')
        return redirect(url_for('students.index'))
    
    student = Student(
        user_id=data.get('user_id'),
        full_name=data.get('full_name'),
        group_name=data.get('group_name'),
        parent_phone=data.get('parent_phone'),
        parent_email=data.get('parent_email'),
        own_phone=data.get('own_phone'),
        own_email=data.get('own_email'),
        photo_url=data.get('photo_url')
    )
    
    db.session.add(student)
    db.session.commit()
    
    flash('Student added successfully', 'success')
    return redirect(url_for('students.index'))

@students_bp.route('/edit/<int:student_id>', methods=['POST'])
@login_required
def edit_student(student_id):
    student = Student.query.get_or_404(student_id)
    data = request.form
    
    student.user_id = data.get('user_id')
    student.full_name = data.get('full_name')
    student.group_name = data.get('group_name')
    student.parent_phone = data.get('parent_phone')
    student.parent_email = data.get('parent_email')
    student.own_phone = data.get('own_phone')
    student.own_email = data.get('own_email')
    student.photo_url = data.get('photo_url')
    student.is_active = data.get('is_active') == 'on'
    
    db.session.commit()
    
    flash('Student updated successfully', 'success')
    return redirect(url_for('students.index'))

@students_bp.route('/delete/<int:student_id>', methods=['POST'])
@login_required
def delete_student(student_id):
    student = Student.query.get_or_404(student_id)
    db.session.delete(student)
    db.session.commit()
    
    flash('Student deleted successfully', 'success')
    return redirect(url_for('students.index'))

@students_bp.route('/bulk-import', methods=['POST'])
@login_required
def bulk_import():
    if 'csv_file' not in request.files:
        flash('No file uploaded', 'danger')
        return redirect(url_for('students.index'))
    
    file = request.files['csv_file']
    if file.filename == '':
        flash('No file selected', 'danger')
        return redirect(url_for('students.index'))
    
    if not file.filename.endswith('.csv'):
        flash('Please upload a CSV file', 'danger')
        return redirect(url_for('students.index'))
    
    stream = io.StringIO(file.stream.read().decode("UTF8"), newline=None)
    csv_input = csv.reader(stream)
    
    try:
        headers = next(csv_input)
    except StopIteration:
        flash('CSV file is empty', 'danger')
        return redirect(url_for('students.index'))
    
    success_count = 0
    error_count = 0
    
    for row in csv_input:
        try:
            if len(row) >= 6:
                user_id = row[0].strip()
                full_name = row[1].strip()
                group_name = row[2].strip() if len(row) > 2 else ''
                parent_phone = row[3].strip() if len(row) > 3 else ''
                parent_email = row[4].strip() if len(row) > 4 else ''
                own_phone = row[5].strip() if len(row) > 5 else ''
                own_email = row[6].strip() if len(row) > 6 else ''
                photo_url = row[7].strip() if len(row) > 7 else ''
                
                if not user_id or not full_name:
                    error_count += 1
                    continue
                
                existing = Student.query.filter_by(user_id=user_id).first()
                if not existing:
                    student = Student(
                        user_id=user_id,
                        full_name=full_name,
                        group_name=group_name,
                        parent_phone=parent_phone,
                        parent_email=parent_email,
                        own_phone=own_phone,
                        own_email=own_email,
                        photo_url=photo_url
                    )
                    db.session.add(student)
                    success_count += 1
                else:
                    error_count += 1
            else:
                error_count += 1
        except Exception as e:
            error_count += 1
    
    db.session.commit()
    
    flash(f'Import completed: {success_count} added, {error_count} failed', 'success')
    return redirect(url_for('students.index'))

@students_bp.route('/export-template')
@login_required
def export_template():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['user_id', 'full_name', 'group_name', 'parent_phone', 'parent_email', 'own_phone', 'own_email', 'photo_url'])
    writer.writerow(['S001', 'John Doe', 'Grade 12A', '+1234567890', 'parent@example.com', '+1234567890', 'student@example.com', 'https://example.com/photo.jpg'])
    
    output.seek(0)
    return Response(output.getvalue(), mimetype='text/csv', headers={"Content-Disposition": "attachment;filename=student_template.csv"})

@students_bp.route('/api/groups')
@login_required
def get_groups():
    groups = db.session.query(Student.group_name).filter(Student.group_name.isnot(None)).distinct().all()
    group_list = [g[0] for g in groups if g[0]]
    return jsonify(group_list)
''',

    "attendance/routes/attendance.py": '''from flask import Blueprint, request, jsonify, Response
from flask_login import login_required
from models import db, AttendanceLog, Student
from notifications import send_attendance_notifications
from datetime import datetime
import csv
import io

attendance_bp = Blueprint('attendance', __name__)

@attendance_bp.route('/device/push', methods=['POST'])
def device_push():
    """Webhook endpoint for remote ZKTeco devices to push attendance data"""
    data = request.json
    
    device_serial = data.get('serial')
    user_id = data.get('user_id')
    timestamp = data.get('timestamp')
    punch_type = data.get('punch_type', 'IN')
    location = data.get('location')
    
    if not all([device_serial, user_id, timestamp]):
        return jsonify({'error': 'Missing required fields'}), 400
    
    from models import Device
    device = Device.query.filter_by(serial_number=device_serial).first()
    
    if not device:
        return jsonify({'error': 'Device not found'}), 404
    
    student = Student.query.filter_by(user_id=str(user_id)).first()
    
    if isinstance(timestamp, (int, float)):
        record_time = datetime.fromtimestamp(timestamp)
    else:
        try:
            record_time = datetime.fromisoformat(timestamp)
        except:
            record_time = datetime.now()
    
    existing = AttendanceLog.query.filter_by(
        user_id=str(user_id),
        timestamp=record_time
    ).first()
    
    if existing:
        return jsonify({'message': 'Duplicate record'}), 200
    
    attendance = AttendanceLog(
        user_id=str(user_id),
        full_name=student.full_name if student else f"User {user_id}",
        device_name=device.name,
        location=location or device.location,
        punch_type=punch_type,
        timestamp=record_time,
        method="push",
        notified=False
    )
    
    db.session.add(attendance)
    db.session.commit()
    
    send_attendance_notifications(attendance.id)
    
    return jsonify({'message': 'Attendance recorded successfully'}), 200

@attendance_bp.route('/export-csv')
@login_required
def export_csv():
    date_filter = request.args.get('date')
    
    query = AttendanceLog.query
    
    if date_filter:
        filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
        start = datetime.combine(filter_date, datetime.min.time())
        end = datetime.combine(filter_date, datetime.max.time())
        query = query.filter(AttendanceLog.timestamp.between(start, end))
    
    records = query.order_by(AttendanceLog.timestamp.desc()).all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['User ID', 'Full Name', 'Punch Type', 'Location', 'Device', 'Timestamp', 'Method'])
    
    for record in records:
        writer.writerow([
            record.user_id,
            record.full_name,
            record.punch_type,
            record.location or 'Main',
            record.device_name or 'Unknown',
            record.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            record.method or 'fingerprint'
        ])
    
    output.seek(0)
    filename = f"attendance_{date_filter or 'all'}.csv"
    return Response(output.getvalue(), mimetype='text/csv', headers={"Content-Disposition": f"attachment;filename={filename}"})

@attendance_bp.route('/notification-logs')
@login_required
def notification_logs():
    from models import NotificationLog
    logs = NotificationLog.query.order_by(NotificationLog.sent_at.desc()).limit(100).all()
    return jsonify([{
        'id': l.id,
        'type': l.type,
        'recipient': l.recipient,
        'status': l.status,
        'error_message': l.error_message,
        'sent_at': l.sent_at.isoformat() if l.sent_at else None
    } for l in logs])
''',

    "attendance/templates/base.html": '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>TechCounty Attendance System</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.8.1/font/bootstrap-icons.css" rel="stylesheet">
    <script src="https://cdn.socket.io/4.5.0/socket.io.min.js"></script>
    <script src="https://code.jquery.com/jquery-3.6.0.min.js"></script>
    <style>
        .sidebar {
            min-height: 100vh;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        }
        .sidebar .nav-link {
            color: white;
            padding: 12px 20px;
            margin: 5px 0;
            border-radius: 10px;
        }
        .sidebar .nav-link:hover, .sidebar .nav-link.active {
            background: rgba(255,255,255,0.2);
        }
        .sidebar .nav-link i {
            margin-right: 10px;
        }
        .main-content {
            background: #f8f9fa;
            min-height: 100vh;
        }
        .card-stats {
            border: none;
            border-radius: 15px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
        }
        .status-online {
            color: #28a745;
        }
        .status-offline {
            color: #dc3545;
        }
        .toast-container {
            position: fixed;
            bottom: 20px;
            right: 20px;
            z-index: 9999;
        }
    </style>
    {% block extra_css %}{% endblock %}
</head>
<body>
    {% if current_user.is_authenticated %}
    <div class="container-fluid">
        <div class="row">
            <div class="col-md-2 p-0 sidebar">
                <div class="text-center py-4">
                    <h4 class="text-white">TechCounty</h4>
                    <small class="text-white-50">Attendance System</small>
                </div>
                <nav class="nav flex-column">
                    <a class="nav-link {{ 'active' if request.endpoint == 'dashboard.index' }}" href="{{ url_for('dashboard.index') }}">
                        <i class="bi bi-speedometer2"></i> Dashboard
                    </a>
                    <a class="nav-link {{ 'active' if request.endpoint == 'devices.index' }}" href="{{ url_for('devices.index') }}">
                        <i class="bi bi-device-hdd"></i> Devices
                    </a>
                    <a class="nav-link {{ 'active' if request.endpoint == 'students.index' }}" href="{{ url_for('students.index') }}">
                        <i class="bi bi-people"></i> Students
                    </a>
                    <a class="nav-link" href="{{ url_for('auth.logout') }}">
                        <i class="bi bi-box-arrow-right"></i> Logout
                    </a>
                </nav>
            </div>
            <div class="col-md-10 p-0 main-content">
                <nav class="navbar navbar-light bg-white shadow-sm px-4">
                    <div class="container-fluid">
                        <span class="navbar-brand mb-0 h4">Welcome, {{ current_user.username }}</span>
                        <div class="dropdown">
                            <button class="btn btn-outline-secondary dropdown-toggle" type="button" data-bs-toggle="dropdown">
                                <i class="bi bi-bell"></i> Notifications
                            </button>
                            <ul class="dropdown-menu dropdown-menu-end" id="notificationDropdown">
                                <li><a class="dropdown-item" href="#">No new notifications</a></li>
                            </ul>
                        </div>
                    </div>
                </nav>
                <div class="p-4">
                    {% with messages = get_flashed_messages(with_categories=true) %}
                        {% if messages %}
                            {% for category, message in messages %}
                                <div class="alert alert-{{ category if category != 'message' else 'info' }} alert-dismissible fade show" role="alert">
                                    {{ message }}
                                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                                </div>
                            {% endfor %}
                        {% endif %}
                    {% endwith %}
                    {% block content %}{% endblock %}
                </div>
            </div>
        </div>
    </div>
    <div class="toast-container"></div>
    {% else %}
        {% block content %}{% endblock %}
    {% endif %}
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script src="https://cdn.datatables.net/1.11.5/js/jquery.dataTables.min.js"></script>
    <script src="https://cdn.datatables.net/1.11.5/js/dataTables.bootstrap5.min.js"></script>
    {% block extra_js %}{% endblock %}
</body>
</html>
''',

    "attendance/templates/login.html": '''{% extends "base.html" %}
{% block content %}
<div class="container mt-5">
    <div class="row justify-content-center">
        <div class="col-md-4">
            <div class="card shadow">
                <div class="card-header bg-primary text-white text-center">
                    <h4>TechCounty Attendance</h4>
                    <small>Admin Login</small>
                </div>
                <div class="card-body">
                    <form method="POST">
                        <div class="mb-3">
                            <label class="form-label">Username</label>
                            <input type="text" name="username" class="form-control" required>
                        </div>
                        <div class="mb-3">
                            <label class="form-label">Password</label>
                            <input type="password" name="password" class="form-control" required>
                        </div>
                        <button type="submit" class="btn btn-primary w-100">Login</button>
                    </form>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}
''',

    "attendance/templates/dashboard.html": '''{% extends "base.html" %}
{% block extra_css %}
<link href="https://cdn.datatables.net/1.11.5/css/dataTables.bootstrap5.min.css" rel="stylesheet">
{% endblock %}
{% block content %}
<h2 class="mb-4">Dashboard</h2>

<div class="row mb-4" id="summaryCards">
    <div class="col-md-3">
        <div class="card card-stats bg-primary text-white">
            <div class="card-body">
                <h5 class="card-title">Total Students</h5>
                <h2 id="totalStudents">0</h2>
            </div>
        </div>
    </div>
    <div class="col-md-3">
        <div class="card card-stats bg-success text-white">
            <div class="card-body">
                <h5 class="card-title">Present Today</h5>
                <h2 id="presentToday">0</h2>
            </div>
        </div>
    </div>
    <div class="col-md-3">
        <div class="card card-stats bg-danger text-white">
            <div class="card-body">
                <h5 class="card-title">Absent Today</h5>
                <h2 id="absentToday">0</h2>
            </div>
        </div>
    </div>
    <div class="col-md-3">
        <div class="card card-stats bg-warning text-white">
            <div class="card-body">
                <h5 class="card-title">Late Arrivals</h5>
                <h2 id="lateToday">0</h2>
            </div>
        </div>
    </div>
</div>

<div class="row mb-4">
    <div class="col-md-12">
        <div class="card">
            <div class="card-header">
                <h5>Device Status</h5>
            </div>
            <div class="card-body" id="deviceStatus">
                <div class="text-center">Loading devices...</div>
            </div>
        </div>
    </div>
</div>

<div class="row mb-4">
    <div class="col-md-12">
        <div class="card">
            <div class="card-header">
                <h5>Live Attendance Feed</h5>
                <small>Real-time updates every 5 seconds</small>
            </div>
            <div class="card-body">
                <div class="table-responsive">
                    <table class="table table-sm" id="liveFeed">
                        <thead>
                            <tr><th>Name</th><th>Type</th><th>Location</th><th>Time</th></tr>
                        </thead>
                        <tbody></tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>
</div>

<div class="row">
    <div class="col-md-12">
        <div class="card">
            <div class="card-header">
                <h5>Attendance Records</h5>
                <div class="row mt-2">
                    <div class="col-md-3">
                        <input type="date" id="filterDate" class="form-control" placeholder="Filter by date">
                    </div>
                    <div class="col-md-3">
                        <select id="filterGroup" class="form-control">
                            <option value="">All Groups</option>
                        </select>
                    </div>
                    <div class="col-md-3">
                        <select id="filterLocation" class="form-control">
                            <option value="">All Locations</option>
                        </select>
                    </div>
                    <div class="col-md-3">
                        <button class="btn btn-success" onclick="exportCSV()">Export to CSV</button>
                    </div>
                </div>
            </div>
            <div class="card-body">
                <table class="table table-striped" id="attendanceTable">
                    <thead>
                        <tr><th>User ID</th><th>Name</th><th>Type</th><th>Location</th><th>Device</th><th>Time</th><th>Method</th></tr>
                    </thead>
                    <tbody></tbody>
                </table>
            </div>
        </div>
    </div>
</div>

<script>
var socket = io();
var attendanceTable;

function loadSummary() {
    $.get('/api/today-summary', function(data) {
        $('#totalStudents').text(data.total_students);
        $('#presentToday').text(data.present);
        $('#absentToday').text(data.absent);
        $('#lateToday').text(data.late);
    });
}

function loadDevices() {
    $.get('/api/devices-status', function(devices) {
        var html = '<div class="row">';
        devices.forEach(function(device) {
            var statusClass = device.is_online ? 'status-online' : 'status-offline';
            var statusText = device.is_online ? 'Online' : 'Offline';
            html += '<div class="col-md-3 mb-2">';
            html += '<div class="card">';
            html += '<div class="card-body">';
            html += '<h6>' + device.name + '</h6>';
            html += '<small>Location: ' + (device.location || 'N/A') + '</small><br>';
            html += '<small class="' + statusClass + '">' + statusText + '</small>';
            if(device.last_sync) html += '<br><small>Last sync: ' + new Date(device.last_sync).toLocaleTimeString() + '</small>';
            html += '</div></div></div>';
        });
        html += '</div>';
        $('#deviceStatus').html(html);
    });
}

function loadAttendanceTable() {
    var params = {
        date: $('#filterDate').val(),
        group: $('#filterGroup').val(),
        location: $('#filterLocation').val()
    };
    
    $.get('/api/attendance-table', params, function(data) {
        if(attendanceTable) {
            attendanceTable.clear().rows.add(data).draw();
        } else {
            attendanceTable = $('#attendanceTable').DataTable({
                data: data,
                columns: [
                    { data: 'user_id' },
                    { data: 'full_name' },
                    { data: 'punch_type' },
                    { data: 'location' },
                    { data: 'device_name' },
                    { data: 'timestamp' },
                    { data: 'method' }
                ],
                order: [[5, 'desc']],
                pageLength: 25
            });
        }
    });
}

function loadGroups() {
    $.get('/students/api/groups', function(groups) {
        groups.forEach(function(group) {
            $('#filterGroup').append('<option value="' + group + '">' + group + '</option>');
        });
    });
}

function exportCSV() {
    var date = $('#filterDate').val();
    window.location.href = '/attendance/export-csv?date=' + date;
}

socket.on('attendance_update', function(data) {
    loadSummary();
    loadAttendanceTable();
    loadLiveFeed();
});

function loadLiveFeed() {
    $.get('/api/recent-attendance?limit=10', function(data) {
        var html = '';
        data.forEach(function(record) {
            var badgeClass = record.punch_type === 'IN' ? 'bg-success' : 'bg-danger';
            html += '<tr>';
            html += '<td>' + record.full_name + '</td>';
            html += '<td><span class="badge ' + badgeClass + '">' + record.punch_type + '</span></td>';
            html += '<td>' + (record.location || 'Main') + '</td>';
            html += '<td>' + new Date(record.timestamp).toLocaleTimeString() + '</td>';
            html += '</tr>';
        });
        $('#liveFeed tbody').html(html);
    });
}

$(document).ready(function() {
    loadSummary();
    loadDevices();
    loadAttendanceTable();
    loadGroups();
    loadLiveFeed();
    
    $('#filterDate, #filterGroup, #filterLocation').on('change', loadAttendanceTable);
    
    setInterval(function() {
        loadSummary();
        loadDevices();
        loadLiveFeed();
    }, 5000);
});
</script>
{% endblock %}
''',

    "attendance/templates/devices.html": '''{% extends "base.html" %}
{% block content %}
<h2 class="mb-4">Device Management</h2>

<div class="card mb-4">
    <div class="card-header">
        <h5>Add New Device</h5>
    </div>
    <div class="card-body">
        <form method="POST" action="{{ url_for('devices.add_device') }}">
            <div class="row">
                <div class="col-md-3 mb-2">
                    <input type="text" name="name" class="form-control" placeholder="Device Name" required>
                </div>
                <div class="col-md-3 mb-2">
                    <input type="text" name="ip_address" class="form-control" placeholder="IP Address" required>
                </div>
                <div class="col-md-2 mb-2">
                    <input type="number" name="port" class="form-control" placeholder="Port" value="4370">
                </div>
                <div class="col-md-2 mb-2">
                    <input type="text" name="location" class="form-control" placeholder="Location">
                </div>
                <div class="col-md-2 mb-2">
                    <input type="text" name="serial_number" class="form-control" placeholder="Serial Number">
                </div>
                <div class="col-md-12">
                    <button type="submit" class="btn btn-primary">Add Device</button>
                </div>
            </div>
        </form>
    </div>
</div>

<div class="card">
    <div class="card-header">
        <h5>Device List</h5>
    </div>
    <div class="card-body">
        <table class="table table-striped">
            <thead>
                <tr><th>Name</th><th>IP Address</th><th>Port</th><th>Location</th><th>Status</th><th>Last Sync</th><th>Actions</th></tr>
            </thead>
            <tbody>
                {% for device in devices %}
                <tr>
                    <td>{{ device.name }}</td>
                    <td>{{ device.ip_address }}</td>
                    <td>{{ device.port }}</td>
                    <td>{{ device.location or '-' }}</td>
                    <td>
                        <span class="badge {{ 'bg-success' if device.is_online else 'bg-danger' }}">
                            {{ 'Online' if device.is_online else 'Offline' }}
                        </span>
                    </td>
                    <td>{{ device.last_sync.strftime('%Y-%m-%d %H:%M') if device.last_sync else '-' }}</td>
                    <td>
                        <button class="btn btn-sm btn-info" onclick="testDevice({{ device.id }})">Test</button>
                        <button class="btn btn-sm btn-warning" data-bs-toggle="modal" data-bs-target="#editModal{{ device.id }}">Edit</button>
                        <form method="POST" action="{{ url_for('devices.delete_device', device_id=device.id) }}" style="display:inline;">
                            <button type="submit" class="btn btn-sm btn-danger" onclick="return confirm('Delete this device?')">Delete</button>
                        </form>
                    </td>
                </tr>
                
                <!-- Edit Modal -->
                <div class="modal fade" id="editModal{{ device.id }}" tabindex="-1">
                    <div class="modal-dialog">
                        <div class="modal-content">
                            <form method="POST" action="{{ url_for('devices.edit_device', device_id=device.id) }}">
                                <div class="modal-header">
                                    <h5 class="modal-title">Edit Device</h5>
                                    <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                                </div>
                                <div class="modal-body">
                                    <input type="text" name="name" class="form-control mb-2" value="{{ device.name }}" required>
                                    <input type="text" name="ip_address" class="form-control mb-2" value="{{ device.ip_address }}" required>
                                    <input type="number" name="port" class="form-control mb-2" value="{{ device.port }}">
                                    <input type="text" name="location" class="form-control mb-2" value="{{ device.location or '' }}">
                                    <input type="text" name="serial_number" class="form-control mb-2" value="{{ device.serial_number or '' }}">
                                    <div class="form-check">
                                        <input type="checkbox" name="is_active" class="form-check-input" {% if device.is_active %}checked{% endif %}>
                                        <label class="form-check-label">Active</label>
                                    </div>
                                </div>
                                <div class="modal-footer">
                                    <button type="submit" class="btn btn-primary">Save</button>
                                </div>
                            </form>
                        </div>
                    </div>
                </div>
                {% endfor %}
            </tbody>
        </table>
    </div>
</div>

<script>
function testDevice(deviceId) {
    $.get('/devices/test/' + deviceId, function(data) {
        alert(data.message);
        location.reload();
    });
}
</script>
{% endblock %}
''',

    "attendance/templates/students.html": '''{% extends "base.html" %}
{% block content %}
<h2 class="mb-4">Student Management</h2>

<div class="card mb-4">
    <div class="card-header">
        <h5>Add New Student</h5>
    </div>
    <div class="card-body">
        <form method="POST" action="{{ url_for('students.add_student') }}">
            <div class="row">
                <div class="col-md-3 mb-2">
                    <input type="text" name="user_id" class="form-control" placeholder="User ID (matches device)" required>
                </div>
                <div class="col-md-3 mb-2">
                    <input type="text" name="full_name" class="form-control" placeholder="Full Name" required>
                </div>
                <div class="col-md-2 mb-2">
                    <input type="text" name="group_name" class="form-control" placeholder="Group/Class">
                </div>
                <div class="col-md-2 mb-2">
                    <input type="text" name="parent_phone" class="form-control" placeholder="Parent Phone">
                </div>
                <div class="col-md-2 mb-2">
                    <input type="email" name="parent_email" class="form-control" placeholder="Parent Email">
                </div>
                <div class="col-md-3 mb-2">
                    <input type="text" name="own_phone" class="form-control" placeholder="Student Phone">
                </div>
                <div class="col-md-3 mb-2">
                    <input type="email" name="own_email" class="form-control" placeholder="Student Email">
                </div>
                <div class="col-md-4 mb-2">
                    <input type="text" name="photo_url" class="form-control" placeholder="Photo URL">
                </div>
                <div class="col-md-2 mb-2">
                    <button type="submit" class="btn btn-primary">Add Student</button>
                </div>
            </div>
        </form>
    </div>
</div>

<div class="card mb-4">
    <div class="card-header">
        <h5>Bulk Import Students (CSV)</h5>
    </div>
    <div class="card-body">
        <form method="POST" action="{{ url_for('students.bulk_import') }}" enctype="multipart/form-data">
            <div class="row">
                <div class="col-md-6">
                    <input type="file" name="csv_file" class="form-control" accept=".csv" required>
                </div>
                <div class="col-md-3">
                    <button type="submit" class="btn btn-success">Import CSV</button>
                </div>
                <div class="col-md-3">
                    <a href="{{ url_for('students.export_template') }}" class="btn btn-info">Download Template</a>
                </div>
            </div>
        </form>
    </div>
</div>

<div class="card">
    <div class="card-header">
        <h5>Student List</h5>
    </div>
    <div class="card-body">
        <table class="table table-striped" id="studentTable">
            <thead>
                <tr><th>User ID</th><th>Full Name</th><th>Group</th><th>Parent Phone</th><th>Parent Email</th><th>Status</th><th>Actions</th></tr>
            </thead>
            <tbody>
                {% for student in students %}
                <tr>
                    <td>{{ student.user_id }}</td>
                    <td>{{ student.full_name }}</td>
                    <td>{{ student.group_name or '-' }}</td>
                    <td>{{ student.parent_phone or '-' }}</td>
                    <td>{{ student.parent_email or '-' }}</td>
                    <td>
                        <span class="badge {{ 'bg-success' if student.is_active else 'bg-secondary' }}">
                            {{ 'Active' if student.is_active else 'Inactive' }}
                        </span>
                    </td>
                    <td>
                        <button class="btn btn-sm btn-warning" data-bs-toggle="modal" data-bs-target="#editModal{{ student.id }}">Edit</button>
                        <form method="POST" action="{{ url_for('students.delete_student', student_id=student.id) }}" style="display:inline;">
                            <button type="submit" class="btn btn-sm btn-danger" onclick="return confirm('Delete this student?')">Delete</button>
                        </form>
                    </td>
                </tr>
                
                <!-- Edit Modal -->
                <div class="modal fade" id="editModal{{ student.id }}" tabindex="-1">
                    <div class="modal-dialog">
                        <div class="modal-content">
                            <form method="POST" action="{{ url_for('students.edit_student', student_id=student.id) }}">
                                <div class="modal-header">
                                    <h5 class="modal-title">Edit Student</h5>
                                    <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                                </div>
                                <div class="modal-body">
                                    <input type="text" name="user_id" class="form-control mb-2" value="{{ student.user_id }}" required>
                                    <input type="text" name="full_name" class="form-control mb-2" value="{{ student.full_name }}" required>
                                    <input type="text" name="group_name" class="form-control mb-2" value="{{ student.group_name or '' }}">
                                    <input type="text" name="parent_phone" class="form-control mb-2" value="{{ student.parent_phone or '' }}">
                                    <input type="email" name="parent_email" class="form-control mb-2" value="{{ student.parent_email or '' }}">
                                    <input type="text" name="own_phone" class="form-control mb-2" value="{{ student.own_phone or '' }}">
                                    <input type="email" name="own_email" class="form-control mb-2" value="{{ student.own_email or '' }}">
                                    <input type="text" name="photo_url" class="form-control mb-2" value="{{ student.photo_url or '' }}">
                                    <div class="form-check">
                                        <input type="checkbox" name="is_active" class="form-check-input" {% if student.is_active %}checked{% endif %}>
                                        <label class="form-check-label">Active</label>
                                    </div>
                                </div>
                                <div class="modal-footer">
                                    <button type="submit" class="btn btn-primary">Save</button>
                                </div>
                            </form>
                        </div>
                    </div>
                </div>
                {% endfor %}
            </tbody>
        </table>
    </div>
</div>

<script>
$(document).ready(function() {
    $('#studentTable').DataTable();
});
</script>
{% endblock %}
''',

    "attendance/static/main.js": '''// Socket.IO connection for real-time updates
var socket = io();

socket.on('connect', function() {
    console.log('Connected to WebSocket');
});

socket.on('attendance_update', function(data) {
    showToast('New attendance record added!', 'info');
    if(typeof loadSummary === 'function') loadSummary();
    if(typeof loadLiveFeed === 'function') loadLiveFeed();
});

function showToast(message, type) {
    var toastHtml = '<div class="toast align-items-center text-white bg-' + (type === 'info' ? 'primary' : 'success') + ' border-0 show" role="alert">';
    toastHtml += '<div class="d-flex"><div class="toast-body">' + message + '</div>';
    toastHtml += '<button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>';
    toastHtml += '</div></div>';
    
    $('.toast-container').append(toastHtml);
    setTimeout(function() {
        $('.toast').last().remove();
    }, 3000);
}
''',

    "attendance/requirements.txt": '''Flask==2.3.0
Flask-SQLAlchemy==3.0.5
Flask-Login==0.6.2
Flask-SocketIO==5.3.4
Flask-Migrate==4.0.5
python-socketio==5.9.0
APScheduler==3.10.4
pyzk==0.3.7
requests==2.31.0
twilio==8.10.0
python-dotenv==1.0.0
psycopg2-binary==2.9.9
pytz==2023.3
gunicorn==21.2.0
eventlet==0.33.3
''',

    "attendance/.env.example": '''DATABASE_URL=postgresql://username:password@localhost:5432/attendance_db
SECRET_KEY=your-super-secret-key-change-this
SCHOOL_NAME=TechCounty Academy

# SMS Configuration (Termii or Twilio)
SMS_PROVIDER=termii
TERMII_API_KEY=your-termii-api-key
TERMII_SENDER_ID=TechCounty
TWILIO_ACCOUNT_SID=your-twilio-sid
TWILIO_AUTH_TOKEN=your-twilio-token
TWILIO_PHONE_NUMBER=+1234567890

# Email Configuration (SMTP)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM_NAME=TechCounty Attendance

# Admin Credentials
ADMIN_USERNAME=admin
ADMIN_PASSWORD=change-this-password

# Polling Interval (minutes)
POLLING_INTERVAL_MINUTES=3
''',

    "attendance/Procfile": '''web: gunicorn --worker-class eventlet -w 1 app:app
''',

    "attendance/README.md": '''# TechCounty Attendance Management System

## Complete Attendance System with ZKTeco Integration

### Features
- ZKTeco device integration (polling + push mode)
- Real-time SMS & Email notifications
- Live dashboard with Socket.IO
- Student/Device management
- CSV bulk import/export
- PostgreSQL database

### Installation

1. Extract the zip file and navigate to project:
```bash
cd attendance