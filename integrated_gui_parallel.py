#!/usr/bin/env python3
import sys
import subprocess
import os
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QPushButton, QLabel, QTextEdit, 
                            QComboBox, QCheckBox, QProgressBar, QMessageBox,
                            QFrame, QScrollArea, QSizePolicy, QSpacerItem, QSplitter, QGroupBox, QGridLayout, QLineEdit, QTabWidget, QFileDialog, QSpinBox)

# Notification system detection
NOTIFICATIONS_ENABLED = False
NOTIFICATION_METHOD = None

# Try plyer first
try:
    from plyer import notification
    NOTIFICATIONS_ENABLED = True
    NOTIFICATION_METHOD = "plyer"
except ImportError:
    pass

# Fallback to notify-send for Linux
if not NOTIFICATIONS_ENABLED and sys.platform.startswith('linux'):
    try:
        result = subprocess.run(['which', 'notify-send'], capture_output=True)
        if result.returncode == 0:
            NOTIFICATIONS_ENABLED = True
            NOTIFICATION_METHOD = "notify-send"
    except:
        pass

if not NOTIFICATIONS_ENABLED:
    print("⚠️  Warning: No notification system available. Install 'plyer' or 'libnotify' (notify-send)")

def send_notification(title, message, timeout=5):
    """Send system notification using available method"""
    if not NOTIFICATIONS_ENABLED:
        return
    
    try:
        if NOTIFICATION_METHOD == "plyer":
            notification.notify(
                title=title,
                message=message,
                app_name="Android Flash Tool",
                timeout=timeout
            )
        elif NOTIFICATION_METHOD == "notify-send":
            # Use notify-send for Linux
            subprocess.run([
                'notify-send',
                '-u', 'normal',
                '-t', str(timeout * 1000),  # milliseconds
                '-a', 'Android Flash Tool',
                title,
                message
            ], check=False)
    except Exception as e:
        print(f"⚠️  Notification error: {e}")
from PyQt5.QtCore import QThread, pyqtSignal, Qt, QTimer
from PyQt5.QtGui import QFont, QIcon, QPixmap
from AutoDownload import DownloadManager
from organize_apks import main as organize_files
import config_loader
from url_cache_manager import url_cache

class IntegratedWorker(QThread):
    progress_signal = pyqtSignal(str, int)
    phase_signal = pyqtSignal(str, str)  # phase, status
    finished_signal = pyqtSignal(bool, str)
    device_log_signal = pyqtSignal(str)
    
    def __init__(self, download_locales, device_configs, custom_urls=None, max_parallel=3):
        super().__init__()
        self.download_locales = download_locales
        self.device_configs = device_configs
        self.custom_urls = custom_urls or {}
        self.download_path = None
        self.log_file = None
        self.log_buffer = []  # Store logs in memory too
        self.max_parallel = max_parallel
        self.log_lock = threading.Lock()
        
    def run(self):
        try:
            # Phase 1: Download
            self.phase_signal.emit("download", "running")
            self.progress_signal.emit("Starting download process...", 5)
            
            download_manager = DownloadManager(
                progress_callback=lambda msg, pct: self.progress_signal.emit(msg, int(pct * 0.4)),
                custom_urls=self.custom_urls
            )
            success, result = download_manager.download_files(self.download_locales)
            
            if not success:
                self.finished_signal.emit(False, f"Download failed: {result}")
                return
                
            self.download_path = result
            self.phase_signal.emit("download", "complete")
            
            # Initialize log file
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            self.log_file = os.path.join(self.download_path, f"flash_log_{timestamp}.txt")
            self.write_log("=" * 80)
            self.write_log(f"FLASH LOG - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            self.write_log("=" * 80)
            self.write_log(f"\nCONFIGURATION")
            self.write_log("-" * 80)
            self.write_log(f"Locales: {', '.join(self.download_locales)}")
            self.write_log(f"Devices: {len(self.device_configs)}")
            self.write_log(f"Custom URLs: {list(self.custom_urls.keys()) if self.custom_urls else 'None'}")
            self.write_log(f"Download Path: {self.download_path}")
            self.write_log("")
            
            # Phase 2: Organize
            self.phase_signal.emit("organize", "running")
            self.progress_signal.emit("Organizing downloaded files...", 45)
            self.write_log("\nPHASE 2: ORGANIZE")
            self.write_log("-" * 80)
            
            organize_success = organize_files(self.download_path)
            if not organize_success:
                self.write_log("❌ File organization failed")
                self.close_log()
                self.finished_signal.emit(False, "File organization failed")
                return
            
            self.write_log("✅ Files organized successfully")
            self.phase_signal.emit("organize", "complete")
            
            # Phase 3: Flash devices (PARALLEL)
            self.phase_signal.emit("flash", "running")
            self.progress_signal.emit("Starting parallel device flash...", 50)
            self.write_log("\nPHASE 3: FLASH DEVICES (PARALLEL)")
            self.write_log("-" * 80)
            
            # Start ADB server once
            self.device_log_signal.emit("\n🚀 Starting ADB server...")
            self.write_log("🚀 Starting ADB server...")
            subprocess.run(['adb', 'kill-server'], capture_output=True)
            time.sleep(2)
            subprocess.run(['adb', 'start-server'], capture_output=True)
            time.sleep(3)
            
            success_count, passed_devices, failed_devices = self.flash_all_devices()
            
            self.phase_signal.emit("flash", "complete")
            self.progress_signal.emit("Process completed!", 100)
            
            # Write summary
            self.write_log("\n" + "=" * 80)
            self.write_log("SUMMARY")
            self.write_log("=" * 80)
            self.write_log(f"Total Devices: {len(self.device_configs)}")
            self.write_log(f"Passed: {success_count}")
            self.write_log(f"Failed: {len(failed_devices)}")
            if passed_devices:
                self.write_log(f"\n✅ Passed Devices: {', '.join(passed_devices)}")
            if failed_devices:
                self.write_log(f"❌ Failed Devices: {', '.join(failed_devices)}")
            self.write_log(f"\nLog saved to: {self.log_file}")
            self.close_log()
            
            # Build detailed message with DSNs
            if success_count == len(self.device_configs):
                message = f"✅ All {success_count} devices flashed successfully!\n\n"
                message += "Passed Devices:\n"
                for dsn in passed_devices:
                    message += f"  ✓ {dsn}\n"
                message += f"\n📝 Log saved to:\n{self.log_file}"
                self.finished_signal.emit(True, message)
            else:
                message = f"⚠️ {success_count}/{len(self.device_configs)} devices flashed\n\n"
                if passed_devices:
                    message += "✅ Passed Devices:\n"
                    for dsn in passed_devices:
                        message += f"  ✓ {dsn}\n"
                    message += "\n"
                if failed_devices:
                    message += "❌ Failed Devices:\n"
                    for dsn in failed_devices:
                        message += f"  ✗ {dsn}\n"
                message += f"\n📝 Log saved to:\n{self.log_file}"
                self.finished_signal.emit(True, message)
                
        except Exception as e:
            self.write_log(f"\n❌ FATAL ERROR: {str(e)}")
            self.close_log()
            self.finished_signal.emit(False, str(e))
    
    def write_log(self, message):
        """Write to both log file and buffer"""
        self.log_buffer.append(message)
        if self.log_file:
            try:
                with open(self.log_file, 'a', encoding='utf-8') as f:
                    f.write(message + '\n')
            except:
                pass
    
    def close_log(self):
        """Finalize log file"""
        if self.log_file:
            self.write_log(f"\nLog completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            self.write_log("=" * 80)
    
    def flash_all_devices(self):
        """Flash devices in parallel"""
        total_devices = len(self.device_configs)
        success_count = 0
        passed_devices = []
        failed_devices = []
        completed = 0
        
        def flash_single_device(config, device_num):
            """Flash a single device (runs in thread)"""
            device_id = config['device']
            country = config['country']
            locale = config['locale']
            
            # Determine folder path
            if config['folder'] == 'auto':
                folder_path = os.path.join(self.download_path, f"locale_{locale.replace('-', '_')}")
            else:
                folder_path = config['folder']
            
            # Thread-safe logging
            with self.log_lock:
                log_msg = f"\n🎯 Starting Device {device_num}/{total_devices}: {device_id}"
                self.device_log_signal.emit(log_msg)
                self.write_log(log_msg)
                
                log_msg = f"🌍 Country: {country} | Locale: {locale}"
                self.device_log_signal.emit(log_msg)
                self.write_log(log_msg)
                
                log_msg = f"📁 Folder: {folder_path}"
                self.device_log_signal.emit(log_msg)
                self.write_log(log_msg)
                
                log_msg = "─" * 60
                self.device_log_signal.emit(log_msg)
                self.write_log(log_msg)
            
            # Flash the device
            result = self.flash_device(device_id, country, locale, folder_path, device_num, total_devices)
            
            return result, device_id
        
        # Flash devices in parallel
        log_msg = f"\n⚡ Starting parallel flash (max {self.max_parallel} devices at once)..."
        self.device_log_signal.emit(log_msg)
        self.write_log(log_msg)
        
        with ThreadPoolExecutor(max_workers=self.max_parallel) as executor:
            # Submit all flash jobs
            futures = {
                executor.submit(flash_single_device, config, i): (config, i)
                for i, config in enumerate(self.device_configs, 1)
            }
            
            # Process completed flashes
            for future in as_completed(futures):
                config, device_num = futures[future]
                device_id = config['device']
                completed += 1
                
                try:
                    result, dev_id = future.result()
                    
                    with self.log_lock:
                        if result:
                            success_count += 1
                            passed_devices.append(dev_id)
                            log_msg = f"\n✅ [{completed}/{total_devices}] {dev_id} PASSED"
                        else:
                            failed_devices.append(dev_id)
                            log_msg = f"\n❌ [{completed}/{total_devices}] {dev_id} FAILED"
                        
                        self.device_log_signal.emit(log_msg)
                        self.write_log(log_msg)
                    
                    # Update progress
                    progress_pct = 50 + int((completed / total_devices) * 45)
                    self.progress_signal.emit(f"Completed {completed}/{total_devices} devices", progress_pct)
                    
                except Exception as e:
                    failed_devices.append(device_id)
                    with self.log_lock:
                        log_msg = f"\n❌ [{completed}/{total_devices}] {device_id} ERROR: {str(e)}"
                        self.device_log_signal.emit(log_msg)
                        self.write_log(log_msg)
        
        # Final summary notification
        if NOTIFICATIONS_ENABLED:
            send_notification(
                title="🎉 Batch Flash Complete",
                message=f"Processed {total_devices} devices: {success_count} passed, {len(failed_devices)} failed",
                timeout=10
            )
                
        return success_count, passed_devices, failed_devices
    
    def flash_device(self, device_id, country, locale, folder_path, device_num=1, total_devices=1):
        try:
            if not os.path.exists(folder_path):
                log_msg = f"[{device_id}] ❌ Folder not found: {folder_path}"
                self.device_log_signal.emit(log_msg)
                self.write_log(log_msg)
                
                if NOTIFICATIONS_ENABLED:
                    send_notification(
                        title="❌ Flash Failed",
                        message=f"Device {device_id} - Folder not found ({device_num}/{total_devices})",
                        timeout=5
                    )
                return False
                
            # Change to folder
            original_dir = os.getcwd()
            os.chdir(folder_path)
            
            # Make setup script executable
            setup_script = "./setup_aaa_android.sh"
            if os.path.exists(setup_script):
                os.chmod(setup_script, 0o755)
                log_msg = f"[{device_id}] 🔧 Made setup script executable"
                self.device_log_signal.emit(log_msg)
                self.write_log(log_msg)
            else:
                log_msg = f"[{device_id}] ❌ setup_aaa_android.sh not found"
                self.device_log_signal.emit(log_msg)
                self.write_log(log_msg)
                os.chdir(original_dir)
                
                if NOTIFICATIONS_ENABLED:
                    send_notification(
                        title="❌ Flash Failed",
                        message=f"Device {device_id} - Script not found ({device_num}/{total_devices})",
                        timeout=5
                    )
                return False
            
            # Set environment with device serial
            env = os.environ.copy()
            env['ANDROID_SERIAL'] = device_id
            
            # Run flash command
            cmd = ["./setup_aaa_android.sh", "-s", device_id, "-c", country, "-l", locale]
            log_msg = f"[{device_id}] 🚀 Command: {' '.join(cmd)}"
            self.device_log_signal.emit(log_msg)
            self.write_log(log_msg)
            
            process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, 
                                     stderr=subprocess.STDOUT, text=True, bufsize=1)
            
            for line in process.stdout:
                line = line.rstrip()
                prefixed_line = f"[{device_id}] {line}"
                self.device_log_signal.emit(prefixed_line)
                self.write_log(prefixed_line)
            
            process.wait()
            os.chdir(original_dir)
            
            if process.returncode == 0:
                log_msg = f"[{device_id}] ✅ Device flashed successfully"
                self.device_log_signal.emit(log_msg)
                self.write_log(log_msg)
                
                if NOTIFICATIONS_ENABLED:
                    send_notification(
                        title="✅ Flash Complete",
                        message=f"Device {device_id} flashed successfully ({device_num}/{total_devices})",
                        timeout=5
                    )
                return True
            else:
                log_msg = f"[{device_id}] ❌ Flash failed with code {process.returncode}"
                self.device_log_signal.emit(log_msg)
                self.write_log(log_msg)
                
                if NOTIFICATIONS_ENABLED:
                    send_notification(
                        title="❌ Flash Failed",
                        message=f"Device {device_id} failed with code {process.returncode} ({device_num}/{total_devices})",
                        timeout=5
                    )
                return False
                
        except Exception as e:
            log_msg = f"[{device_id}] ❌ Error: {str(e)}"
            self.device_log_signal.emit(log_msg)
            self.write_log(log_msg)
            
            if NOTIFICATIONS_ENABLED:
                send_notification(
                    title="❌ Flash Error",
                    message=f"Device {device_id} - {str(e)[:50]} ({device_num}/{total_devices})",
                    timeout=5
                )
            try:
                os.chdir(original_dir)
            except:
                pass
            return False

class DeviceConfigWidget(QWidget):
    def __init__(self, device_id):
        super().__init__()
        self.device_id = device_id
        self.initUI()
        
    def initUI(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 10, 15, 10)
        layout.setSpacing(20)
        
        # Enhanced device styling
        self.setStyleSheet("""
            QWidget {
                background: rgba(255, 255, 255, 0.9);
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                margin: 5px;
            }
            QWidget:hover {
                border-color: #007acc;
                background: rgba(0, 120, 204, 0.05);
            }
        """)
        
        # Device ID with enhanced styling
        device_label = QLabel(f"{self.device_id}")
        device_label.setMinimumWidth(180)
        device_label.setFont(QFont('Segoe UI', 11, QFont.Bold))
        device_label.setStyleSheet("""
            QLabel {
                color: #007acc;
                padding: 8px;
                background: rgba(0, 120, 204, 0.1);
                border-radius: 5px;
                border: none;
            }
        """)
        layout.addWidget(device_label)
        
        # Locale selection with enhanced styling
        locale_container = QWidget()
        locale_layout = QHBoxLayout(locale_container)
        locale_layout.setContentsMargins(0, 0, 0, 0)
        
        locale_icon = QLabel("Locale:")
        locale_icon.setFont(QFont('Segoe UI', 10, QFont.Bold))
        locale_layout.addWidget(locale_icon)
        
        self.locale_combo = QComboBox()
        self.locale_combo.addItems(["Select download locales first"])
        self.locale_combo.setEnabled(False)
        self.locale_combo.setFont(QFont('Segoe UI', 10))
        self.locale_combo.setStyleSheet("""
            QComboBox {
                padding: 8px 12px;
                border: 2px solid #e0e0e0;
                border-radius: 5px;
                background: white;
                min-width: 150px;
            }
            QComboBox:hover {
                border-color: #007acc;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
        """)
        locale_layout.addWidget(self.locale_combo)
        layout.addWidget(locale_container)
        

        
    def get_config(self):
        # Parse locale from dropdown text
        locale_text = self.locale_combo.currentText()
        
        # Try to match with config locales
        for locale_config in config_loader.get_locales():
            if locale_config['code'] in locale_text or locale_config['display_name'] in locale_text:
                return {
                    'device': self.device_id,
                    'country': locale_config['code'],
                    'locale': locale_config['locale'],
                    'folder': 'auto'
                }
        
        # Fallback to US
        return {
            'device': self.device_id,
            'country': 'US',
            'locale': 'en-US',
            'folder': 'auto'
        }

class IntegratedGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.device_widgets = []
        self.initUI()
        
    def initUI(self):
        self.setWindowTitle("Amazon Android Build & Flash Suite")
        
        # Get screen geometry for responsive sizing
        screen = QApplication.desktop().screenGeometry()
        screen_width = screen.width()
        screen_height = screen.height()
        
        # Set minimum size and initial size based on screen
        min_width = min(1000, int(screen_width * 0.7))
        min_height = min(700, int(screen_height * 0.75))
        self.setMinimumSize(min_width, min_height)
        
        # Initial window size (85% of screen, but not larger than 1600x1100)
        initial_width = min(int(screen_width * 0.85), 1600)
        initial_height = min(int(screen_height * 0.85), 1100)
        
        # Center the window
        x = (screen_width - initial_width) // 2
        y = (screen_height - initial_height) // 2
        self.setGeometry(x, y, initial_width, initial_height)
        
        # Enable window controls (minimize, maximize, close)
        self.setWindowFlags(Qt.Window | Qt.WindowMinimizeButtonHint | 
                           Qt.WindowMaximizeButtonHint | Qt.WindowCloseButtonHint)
        
        # Enhanced professional styling with responsive design
        self.setStyleSheet("""
            QMainWindow { 
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, 
                    stop:0 #f8f9fa, stop:1 #e9ecef); 
            }
            QGroupBox {
                font-weight: bold; 
                border: 2px solid #007acc;
                border-radius: 10px; 
                margin-top: 12px;
                padding-top: 10px;
                background: rgba(255, 255, 255, 0.9);
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 8px 0 8px;
                color: #007acc;
                font-size: 12px;
            }
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, 
                    stop:0 #007acc, stop:1 #005a99);
                color: white;
                border: none;
                padding: 12px 24px;
                border-radius: 6px;
                font-weight: bold;
                font-size: 11px;
                min-height: 20px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, 
                    stop:0 #0088dd, stop:1 #0066aa);
            }
            QPushButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, 
                    stop:0 #005a99, stop:1 #004477);
            }
            QPushButton:disabled {
                background: #cccccc;
                color: #666666;
            }
            QProgressBar {
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                text-align: center;
                font-weight: bold;
                background: #f5f5f5;
                min-height: 25px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, 
                    stop:0 #4CAF50, stop:1 #45a049);
                border-radius: 6px;
            }
            QTextEdit {
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                padding: 8px;
                background: white;
                font-family: 'Consolas', 'Monaco', monospace;
                font-size: 10px;
            }
            QScrollArea {
                border: none;
                background: transparent;
            }
            QScrollBar:vertical {
                background: #f0f0f0;
                width: 12px;
                border-radius: 6px;
            }
            QScrollBar::handle:vertical {
                background: #c0c0c0;
                border-radius: 6px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background: #a0a0a0;
            }
        """)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Create responsive layout
        self.main_layout = QVBoxLayout(central_widget)
        self.main_layout.setSpacing(15)
        self.main_layout.setContentsMargins(20, 20, 20, 20)
        
        # Create splitter for responsive design
        self.main_splitter = QSplitter(Qt.Vertical)
        self.main_layout.addWidget(self.main_splitter)
        
        # Top section (header + controls)
        top_widget = QWidget()
        top_layout = QVBoxLayout(top_widget)
        top_layout.setSpacing(15)
        
        # Professional Header with Amazon branding
        header_widget = QWidget()
        header_widget.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #232f3e, stop:1 #007acc);
                border-radius: 12px;
                padding: 15px;
            }
        """)
        header_layout = QVBoxLayout(header_widget)
        
        title = QLabel('Amazon Android Build & Flash Suite')
        title.setFont(QFont('Segoe UI', 18, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("QLabel { color: white; padding: 3px; }")
        
        subtitle = QLabel('Professional Device Management & Deployment Platform')
        subtitle.setFont(QFont('Segoe UI', 10))
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("QLabel { color: #e6f3ff; padding: 2px; }")
        
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        top_layout.addWidget(header_widget)
        
        # Create Tab Widget
        self.tab_widget = QTabWidget()
        self.tab_widget.setStyleSheet("""
            QTabWidget::pane {
                border: 2px solid #007acc;
                border-radius: 8px;
                background: white;
            }
            QTabBar::tab {
                background: #e0e0e0;
                color: #333;
                padding: 12px 30px;
                margin-right: 2px;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                font-weight: bold;
                min-width: 150px;
            }
            QTabBar::tab:selected {
                background: #007acc;
                color: white;
            }
            QTabBar::tab:hover {
                background: #0088dd;
                color: white;
            }
        """)
        
        # TAB 1: Main Configuration
        tab1 = QWidget()
        tab1_layout = QVBoxLayout(tab1)
        tab1_layout.setSpacing(15)
        
        # Create horizontal layout for main content
        content_splitter = QSplitter(Qt.Horizontal)
        
        # Left panel for configuration
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setSpacing(15)
        
        # Download Configuration with enhanced styling
        download_group = QGroupBox("Build Configuration & Locale Selection")
        download_group.setFont(QFont('Segoe UI', 11, QFont.Bold))
        download_layout = QVBoxLayout()
        download_layout.setSpacing(15)
        
        # Create scroll area for checkboxes
        checkbox_scroll = QScrollArea()
        checkbox_scroll.setWidgetResizable(True)
        checkbox_scroll.setMinimumHeight(120)
        checkbox_scroll.setMaximumHeight(180)
        checkbox_scroll.setStyleSheet("""
            QScrollArea {
                border: 1px solid #e0e0e0;
                border-radius: 5px;
                background: white;
            }
        """)
        
        # Create styled checkboxes with descriptions in a responsive grid
        checkbox_container = QWidget()
        checkbox_layout = QGridLayout(checkbox_container)
        checkbox_layout.setSpacing(15)
        
        # Dynamic checkbox generation from config
        self.locale_checkboxes = {}
        locales = config_loader.get_locales()
        
        for idx, locale_config in enumerate(locales):
            row = idx // 3  # 3 columns instead of 2
            col = idx % 3
            
            container = QWidget()
            layout = QVBoxLayout(container)
            layout.setContentsMargins(0, 0, 0, 0)
            
            checkbox = QCheckBox(f"{locale_config.get('flag', '')} {locale_config['display_name']} ({locale_config['locale']})")
            checkbox.setFont(QFont('Segoe UI', 11, QFont.Bold))
            checkbox.stateChanged.connect(self.update_device_locales)
            
            desc = QLabel(locale_config.get('description', ''))
            desc.setStyleSheet("QLabel { color: #666; font-size: 10px; margin-left: 20px; }")
            
            layout.addWidget(checkbox)
            layout.addWidget(desc)
            
            checkbox_layout.addWidget(container, row, col)
            self.locale_checkboxes[locale_config['code']] = checkbox
        
        checkbox_scroll.setWidget(checkbox_container)
        download_layout.addWidget(checkbox_scroll)
        download_group.setLayout(download_layout)
        left_layout.addWidget(download_group)
        
        # Device Configuration with professional styling
        device_group = QGroupBox("Connected Device Management")
        device_group.setFont(QFont('Segoe UI', 11, QFont.Bold))
        device_layout = QVBoxLayout()
        
        # Enhanced refresh button
        refresh_btn = QPushButton("Refresh")
        refresh_btn.setFont(QFont('Segoe UI', 9, QFont.Bold))
        refresh_btn.setMinimumHeight(25)
        refresh_btn.clicked.connect(self.scan_devices)
        device_layout.addWidget(refresh_btn)
        
        # Device list area with enhanced styling
        self.device_area = QScrollArea()
        self.device_area.setStyleSheet("""
            QScrollArea {
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                background: white;
            }
        """)
        self.device_widget = QWidget()
        self.device_layout = QVBoxLayout(self.device_widget)
        self.device_area.setWidget(self.device_widget)
        self.device_area.setWidgetResizable(True)
        self.device_area.setMinimumHeight(180)
        device_layout.addWidget(self.device_area)
        
        device_group.setLayout(device_layout)
        left_layout.addWidget(device_group)
        
        # Parallel Flash Settings
        parallel_group = QGroupBox("⚡ Parallel Flash Settings")
        parallel_group.setFont(QFont('Segoe UI', 10, QFont.Bold))
        parallel_layout = QHBoxLayout()
        
        parallel_label = QLabel("Max Parallel Devices:")
        parallel_label.setFont(QFont('Segoe UI', 9))
        parallel_layout.addWidget(parallel_label)
        
        self.parallel_spin = QSpinBox()
        self.parallel_spin.setMinimum(1)
        self.parallel_spin.setMaximum(50)
        self.parallel_spin.setValue(50)  # Default: flash all devices
        self.parallel_spin.setFont(QFont('Segoe UI', 9))
        self.parallel_spin.setStyleSheet("""
            QSpinBox {
                padding: 5px;
                border: 2px solid #e0e0e0;
                border-radius: 4px;
                min-width: 60px;
            }
            QSpinBox:focus {
                border-color: #28a745;
            }
        """)
        self.parallel_spin.setToolTip("Number of devices to flash simultaneously (1-50, default: all)")
        parallel_layout.addWidget(self.parallel_spin)
        parallel_layout.addStretch()
        
        parallel_group.setLayout(parallel_layout)
        left_layout.addWidget(parallel_group)
        
        # Buttons side by side
        button_container = QWidget()
        button_layout = QHBoxLayout(button_container)
        button_layout.setSpacing(10)
        button_layout.setContentsMargins(0, 0, 0, 0)
        
        # Refresh button
        refresh_btn2 = QPushButton("Refresh")
        refresh_btn2.setMinimumHeight(30)
        refresh_btn2.setFont(QFont('Segoe UI', 10, QFont.Bold))
        refresh_btn2.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #007acc, stop:1 #005a9e);
                color: white;
                border: none;
                border-radius: 8px;
                padding: 8px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #0088dd, stop:1 #007acc);
            }
        """)
        refresh_btn2.clicked.connect(self.scan_devices)
        button_layout.addWidget(refresh_btn2)
        
        # Professional start button
        self.start_btn = QPushButton("Execute")
        self.start_btn.setMinimumHeight(30)
        self.start_btn.setFont(QFont('Segoe UI', 10, QFont.Bold))
        self.start_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #28a745, stop:1 #1e7e34);
                color: white;
                border: none;
                border-radius: 8px;
                padding: 8px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #34ce57, stop:1 #28a745);
            }
            QPushButton:disabled {
                background: #cccccc;
                color: #666666;
            }
        """)
        self.start_btn.clicked.connect(self.start_process)
        button_layout.addWidget(self.start_btn)
        
        left_layout.addWidget(button_container)
        
        # Add left panel to splitter
        content_splitter.addWidget(left_panel)
        
        # Right panel for progress and logs
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setSpacing(15)
        
        # Progress section
        progress_group = QGroupBox("Pipeline Execution Status")
        progress_group.setFont(QFont('Segoe UI', 11, QFont.Bold))
        progress_layout = QVBoxLayout()
        
        # Professional phase indicators - HORIZONTAL LAYOUT
        phase_widget = QWidget()
        phase_widget.setStyleSheet("""
            QWidget {
                background: rgba(255, 255, 255, 0.8);
                border-radius: 8px;
                padding: 5px;
            }
        """)
        phase_layout = QHBoxLayout(phase_widget)
        phase_layout.setSpacing(10)
        
        self.phase1_label = QLabel("① Download")
        self.phase2_label = QLabel("② Organize")
        self.phase3_label = QLabel("③ Flash")
        
        for label in [self.phase1_label, self.phase2_label, self.phase3_label]:
            label.setFont(QFont('Segoe UI', 9, QFont.Bold))
            label.setStyleSheet("""
                QLabel {
                    padding: 5px 10px;
                    border: 2px solid #e0e0e0;
                    border-radius: 5px;
                    background: white;
                    color: #666;
                }
            """)
            label.setAlignment(Qt.AlignCenter)
            phase_layout.addWidget(label)
        
        progress_layout.addWidget(phase_widget)
        
        # Enhanced progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimumHeight(25)
        progress_layout.addWidget(self.progress_bar)
        
        # Status label
        self.status_label = QLabel("Ready to start...")
        self.status_label.setFont(QFont('Segoe UI', 9))
        self.status_label.setStyleSheet("""
            QLabel {
                padding: 5px;
                background: rgba(0, 120, 204, 0.1);
                border-radius: 5px;
                color: #007acc;
            }
        """)
        progress_layout.addWidget(self.status_label)
        
        progress_group.setLayout(progress_layout)
        right_layout.addWidget(progress_group)
        
        # Enhanced log area
        log_group = QGroupBox("Execution Logs & Output")
        log_group.setFont(QFont('Segoe UI', 11, QFont.Bold))
        log_layout = QVBoxLayout()
        
        self.log_text = QTextEdit()
        self.log_text.setMinimumHeight(200)
        self.log_text.setReadOnly(True)
        self.log_text.setPlainText("System ready. Select locales and devices to begin...")
        log_layout.addWidget(self.log_text)
        
        log_group.setLayout(log_layout)
        right_layout.addWidget(log_group)
        
        # Add right panel to splitter
        content_splitter.addWidget(right_panel)
        
        # Set splitter proportions (40% left, 60% right)
        content_splitter.setSizes([400, 600])
        
        # Add content splitter to tab1
        tab1_layout.addWidget(content_splitter)
        
        # Store reference for resize event
        self.content_splitter = content_splitter
        
        # TAB 2: Advanced Settings (Custom URLs)
        tab2 = QWidget()
        tab2_layout = QVBoxLayout(tab2)
        tab2_layout.setSpacing(15)
        tab2_layout.setContentsMargins(20, 20, 20, 20)
        
        # Custom URLs section
        self.custom_urls_group = QGroupBox("Custom Build URLs")
        self.custom_urls_group.setFont(QFont('Segoe UI', 11, QFont.Bold))
        self.custom_urls_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 2px solid #ff9800;
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 15px;
                background: rgba(255, 152, 0, 0.05);
            }
            QGroupBox::title {
                color: #ff9800;
                padding: 0 8px;
            }
        """)
        
        custom_urls_layout = QVBoxLayout()
        custom_urls_layout.setSpacing(15)
        custom_urls_layout.setContentsMargins(15, 15, 15, 15)
        
        # Helper text
        helper_label = QLabel("💡 Provide S3 URLs for selected locales. Locales with defaults (US, GB, CA) are optional to override.")
        helper_label.setStyleSheet("QLabel { color: #666; font-size: 10px; font-style: italic; padding: 5px; }")
        helper_label.setWordWrap(True)
        custom_urls_layout.addWidget(helper_label)
        
        # Scroll area for dynamic URL fields
        url_scroll = QScrollArea()
        url_scroll.setWidgetResizable(True)
        url_scroll.setMinimumHeight(300)
        url_scroll.setStyleSheet("""
            QScrollArea {
                border: 1px solid #e0e0e0;
                border-radius: 5px;
                background: white;
            }
        """)
        
        # Create a grid for layout
        grid_widget = QWidget()
        self.url_grid_layout = QGridLayout(grid_widget)
        self.url_grid_layout.setSpacing(15)
        self.url_grid_layout.setContentsMargins(10, 10, 10, 10)
        
        # BMW URL (always shown)
        bmw_label = QLabel("BMW Build:")
        bmw_label.setFont(QFont('Segoe UI', 10, QFont.Bold))
        bmw_label.setMinimumWidth(120)
        self.bmw_url_input = QLineEdit()
        self.bmw_url_input.setMinimumWidth(500)
        self.bmw_url_input.setPlaceholderText("Optional: Override default BMW URL")
        self.bmw_url_input.setStyleSheet("QLineEdit { font-size: 10px; padding: 8px; min-height: 30px; }")
        self.url_grid_layout.addWidget(bmw_label, 0, 0)
        self.url_grid_layout.addWidget(self.bmw_url_input, 0, 1)
        
        # Alexa URL (always shown)
        alexa_label = QLabel("Alexa Build:")
        alexa_label.setFont(QFont('Segoe UI', 10, QFont.Bold))
        alexa_label.setMinimumWidth(120)
        self.alexa_url_input = QLineEdit()
        self.alexa_url_input.setMinimumWidth(500)
        self.alexa_url_input.setPlaceholderText("Optional: Override default Alexa URL")
        self.alexa_url_input.setStyleSheet("QLineEdit { font-size: 10px; padding: 8px; min-height: 30px; }")
        self.url_grid_layout.addWidget(alexa_label, 1, 0)
        self.url_grid_layout.addWidget(self.alexa_url_input, 1, 1)
        
        # Dynamic locale URL fields (will be populated by update_device_locales)
        self.locale_url_widgets = {}
        row = 2
        
        for locale_config in config_loader.get_locales():
            code = locale_config['code']
            has_default = bool(locale_config.get('default_url', '').strip())
            
            label = QLabel(f"{locale_config['flag']} {code} Locale:")
            label.setFont(QFont('Segoe UI', 10, QFont.Bold))
            label.setMinimumWidth(120)
            
            input_field = QLineEdit()
            input_field.setMinimumWidth(500)
            input_field.setStyleSheet("QLineEdit { font-size: 10px; padding: 8px; min-height: 30px; }")
            
            # Load cached URL if available
            cached_url = url_cache.get_url(code)
            if cached_url:
                input_field.setText(cached_url)
            
            # Save URL to cache when text changes
            input_field.textChanged.connect(lambda text, c=code: url_cache.set_url(c, text))
            
            if has_default:
                input_field.setPlaceholderText(f"Optional: Override default {code} URL")
                label.setStyleSheet("QLabel { color: #2e7d32; }")  # Green for has default
            else:
                input_field.setPlaceholderText(f"⚠️ REQUIRED: Provide {code} locale URL")
                label.setStyleSheet("QLabel { color: #d32f2f; }")  # Red for required
            
            self.url_grid_layout.addWidget(label, row, 0)
            self.url_grid_layout.addWidget(input_field, row, 1)
            
            # Store references
            self.locale_url_widgets[code] = {
                'label': label,
                'input': input_field,
                'has_default': has_default
            }
            
            # Initially hide all locale fields
            label.setVisible(False)
            input_field.setVisible(False)
            
            row += 1
        
        url_scroll.setWidget(grid_widget)
        custom_urls_layout.addWidget(url_scroll)
        custom_urls_layout.addStretch()
        
        self.custom_urls_group.setLayout(custom_urls_layout)
        tab2_layout.addWidget(self.custom_urls_group)
        
        # Add tabs to tab widget
        self.tab_widget.addTab(tab1, "Main Configuration")
        self.tab_widget.addTab(tab2, "Custom URLs")
        
        # TAB 3: Direct Flash (Launch separate GUI)
        tab3 = QWidget()
        tab3_layout = QVBoxLayout(tab3)
        tab3_layout.setSpacing(30)
        tab3_layout.setContentsMargins(50, 50, 50, 50)
        
        # Center content
        tab3_layout.addStretch()
        
        # Header
        direct_flash_header = QLabel("🔧 Direct Flash Tool")
        direct_flash_header.setFont(QFont('Arial', 20, QFont.Bold))
        direct_flash_header.setStyleSheet("color: #2c3e50; padding: 20px;")
        direct_flash_header.setAlignment(Qt.AlignCenter)
        tab3_layout.addWidget(direct_flash_header)
        
        # Description
        description = QLabel("Use this tool to flash devices with pre-downloaded builds.\nNo download or organize phase required.")
        description.setFont(QFont('Arial', 12))
        description.setStyleSheet("color: #666; padding: 10px;")
        description.setAlignment(Qt.AlignCenter)
        description.setWordWrap(True)
        tab3_layout.addWidget(description)
        
        # Launch button
        launch_btn = QPushButton("🚀 Launch Direct Flash Tool")
        launch_btn.setMinimumHeight(60)
        launch_btn.setMinimumWidth(300)
        launch_btn.setFont(QFont('Arial', 14, QFont.Bold))
        launch_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #667eea, stop:1 #764ba2);
                color: white;
                border: none;
                padding: 20px 40px;
                border-radius: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #5568d3, stop:1 #6a3f8f);
            }
            QPushButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #4a5bc4, stop:1 #5d3680);
            }
        """)
        launch_btn.clicked.connect(self.launch_direct_flash_tool)
        
        # Center the button
        button_container = QWidget()
        button_layout = QHBoxLayout(button_container)
        button_layout.addStretch()
        button_layout.addWidget(launch_btn)
        button_layout.addStretch()
        tab3_layout.addWidget(button_container)
        
        # Info text
        info_text = QLabel("This will open a separate window with the device-specific flash tool.")
        info_text.setFont(QFont('Arial', 10))
        info_text.setStyleSheet("color: #999; padding: 10px; font-style: italic;")
        info_text.setAlignment(Qt.AlignCenter)
        tab3_layout.addWidget(info_text)
        
        tab3_layout.addStretch()
        
        self.tab_widget.addTab(tab3, "Direct Flash")
        
        # TAB 4: Download Only (Launch separate GUI)
        tab4 = QWidget()
        tab4_layout = QVBoxLayout(tab4)
        tab4_layout.setSpacing(30)
        tab4_layout.setContentsMargins(50, 50, 50, 50)
        
        # Center content
        tab4_layout.addStretch()
        
        # Header
        download_only_header = QLabel("📥 Download Only Tool")
        download_only_header.setFont(QFont('Arial', 20, QFont.Bold))
        download_only_header.setStyleSheet("color: #2c3e50; padding: 20px;")
        download_only_header.setAlignment(Qt.AlignCenter)
        tab4_layout.addWidget(download_only_header)
        
        # Description
        download_description = QLabel("Use this tool to download and organize builds only.\nNo device flashing required.")
        download_description.setFont(QFont('Arial', 12))
        download_description.setStyleSheet("color: #666; padding: 10px;")
        download_description.setAlignment(Qt.AlignCenter)
        download_description.setWordWrap(True)
        tab4_layout.addWidget(download_description)
        
        # Launch button
        download_launch_btn = QPushButton("🚀 Launch Download Only Tool")
        download_launch_btn.setMinimumHeight(60)
        download_launch_btn.setMinimumWidth(300)
        download_launch_btn.setFont(QFont('Arial', 14, QFont.Bold))
        download_launch_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #3498db, stop:1 #2ecc71);
                color: white;
                border: none;
                padding: 20px 40px;
                border-radius: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #2980b9, stop:1 #27ae60);
            }
            QPushButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #2471a3, stop:1 #229954);
            }
        """)
        download_launch_btn.clicked.connect(self.launch_download_only_tool)
        
        # Center the button
        download_button_container = QWidget()
        download_button_layout = QHBoxLayout(download_button_container)
        download_button_layout.addStretch()
        download_button_layout.addWidget(download_launch_btn)
        download_button_layout.addStretch()
        tab4_layout.addWidget(download_button_container)
        
        # Info text
        download_info_text = QLabel("This will open a separate window with the download-only tool.")
        download_info_text.setFont(QFont('Arial', 10))
        download_info_text.setStyleSheet("color: #999; padding: 10px; font-style: italic;")
        download_info_text.setAlignment(Qt.AlignCenter)
        tab4_layout.addWidget(download_info_text)
        
        tab4_layout.addStretch()
        
        self.tab_widget.addTab(tab4, "Download Only")
        
        # Add tab widget to top layout
        top_layout.addWidget(self.tab_widget)
        
        # Add top widget to main splitter
        self.main_splitter.addWidget(top_widget)
        
        # Add top widget to main splitter
        self.main_splitter.addWidget(top_widget)
        
        # Status bar
        self.status_bar = self.statusBar()
        self.status_bar.showMessage("Ready - Select build locales and scan for devices")
        
        # Initial device scan
        self.scan_devices()
        
    def resizeEvent(self, event):
        """Handle window resize events for responsive design"""
        super().resizeEvent(event)
        
        # Adjust layout based on window size
        if self.width() < 1000:
            # Switch to vertical layout for smaller screens
            if hasattr(self, 'content_splitter'):
                self.content_splitter.setOrientation(Qt.Vertical)
        else:
            # Use horizontal layout for larger screens
            if hasattr(self, 'content_splitter'):
                self.content_splitter.setOrientation(Qt.Horizontal)
                
    def update_device_locales(self):
        """Update device locale options based on selected download locales"""
        available_locales = []
        
        # Dynamic locale checking from config
        for code, checkbox in self.locale_checkboxes.items():
            locale_config = config_loader.get_locale_by_code(code)
            if checkbox.isChecked() and locale_config:
                available_locales.append(f"{code} ({locale_config['locale']})")
                
                # Show URL field in Tab 2 for this locale
                if code in self.locale_url_widgets:
                    self.locale_url_widgets[code]['label'].setVisible(True)
                    self.locale_url_widgets[code]['input'].setVisible(True)
            else:
                # Hide URL field in Tab 2 for this locale
                if code in self.locale_url_widgets:
                    self.locale_url_widgets[code]['label'].setVisible(False)
                    self.locale_url_widgets[code]['input'].setVisible(False)
        
        # Update all device widgets
        for widget in self.device_widgets:
            current_selection = widget.locale_combo.currentText()
            widget.locale_combo.clear()
            if available_locales:
                widget.locale_combo.addItems(available_locales)
                # Try to restore previous selection if still available
                index = widget.locale_combo.findText(current_selection)
                if index >= 0:
                    widget.locale_combo.setCurrentIndex(index)
            else:
                widget.locale_combo.addItem("Select download locales first")
                widget.locale_combo.setEnabled(False)
                return
            widget.locale_combo.setEnabled(True)
        
    def scan_devices(self):
        try:
            result = subprocess.run(['adb', 'devices'], capture_output=True, text=True)
            devices = []
            for line in result.stdout.split('\n')[1:]:
                if line.strip() and 'device' in line:
                    device_id = line.split()[0]
                    devices.append(device_id)
            
            # Clear existing widgets
            for widget in self.device_widgets:
                widget.setParent(None)
            self.device_widgets.clear()
            
            if devices:
                for device_id in devices:
                    device_widget = DeviceConfigWidget(device_id)
                    self.device_widgets.append(device_widget)
                    self.device_layout.addWidget(device_widget)
                
                # Update locale options for new devices
                self.update_device_locales()
                
                self.start_btn.setEnabled(True)
                self.status_bar.showMessage(f"{len(devices)} device(s) detected and ready for deployment")
            else:
                no_devices = QLabel("No Android devices detected")
                no_devices.setStyleSheet("""
                    QLabel {
                        color: #dc3545;
                        font-weight: bold;
                        font-size: 12px;
                        padding: 20px;
                        background: rgba(220, 53, 69, 0.1);
                        border-radius: 8px;
                        border: 2px dashed #dc3545;
                    }
                """)
                no_devices.setAlignment(Qt.AlignCenter)
                self.device_layout.addWidget(no_devices)
                self.start_btn.setEnabled(False)
                self.status_bar.showMessage("No devices found - Connect devices via ADB")
                
        except Exception as e:
            error_label = QLabel(f"❌ Error scanning devices: {str(e)}")
            self.device_layout.addWidget(error_label)
            self.start_btn.setEnabled(False)
    
    def validate_configuration(self):
        # Get selected download locales dynamically from config
        download_locales = []
        for code, checkbox in self.locale_checkboxes.items():
            if checkbox.isChecked():
                download_locales.append(code)
        
        if not download_locales:
            return False, "Please select at least one locale to download!"
        
        if not self.device_widgets:
            return False, "No devices found!"
        
        # Check if required URLs are provided for locales without defaults
        missing_urls = []
        for code in download_locales:
            locale_config = config_loader.get_locale_by_code(code)
            if locale_config:
                has_default = bool(locale_config.get('default_url', '').strip())
                if not has_default and code in self.locale_url_widgets:
                    # No default URL, check if user provided one
                    custom_url = self.locale_url_widgets[code]['input'].text().strip()
                    if not custom_url:
                        missing_urls.append(f"{locale_config['flag']} {code}")
        
        if missing_urls:
            return False, f"⚠️ Required URLs missing for: {', '.join(missing_urls)}\n\nPlease provide URLs in Tab 2 (Custom URLs)"
        
        # Check device configurations (warnings only shown in error dialog now)
        warnings = []
        for widget in self.device_widgets:
            config = widget.get_config()
            if config['country'] not in download_locales:
                warnings.append(f"Device {config['device']} needs {config['country']} locale but it's not selected for download")
        
        # Show warnings in validation error if any
        if warnings:
            return False, "⚠️ Locale Mismatch:\n\n" + "\n".join(warnings)
        
        return True, download_locales
    
    def start_process(self):
        # Validate configuration
        valid, result = self.validate_configuration()
        if not valid:
            QMessageBox.warning(self, "Configuration Error", result)
            return
        
        download_locales = result
        
        # Get device configurations
        device_configs = []
        for widget in self.device_widgets:
            device_configs.append(widget.get_config())
        
        # Collect custom URLs from Tab 2 dynamically
        custom_urls = {}
        bmw_url = self.bmw_url_input.text().strip()
        if bmw_url:
            custom_urls['BMW'] = bmw_url
        
        alexa_url = self.alexa_url_input.text().strip()
        if alexa_url:
            custom_urls['Alexa'] = alexa_url
        
        # Collect locale custom URLs dynamically
        for code, checkbox in self.locale_checkboxes.items():
            if checkbox.isChecked() and code in self.locale_url_widgets:
                url = self.locale_url_widgets[code]['input'].text().strip()
                if url:
                    custom_urls[code] = url
        
        # Disable UI
        self.start_btn.setEnabled(False)
        for widget in self.device_widgets:
            widget.setEnabled(False)
        
        # Reset progress
        self.progress_bar.setValue(0)
        self.log_text.clear()
        self.log_text.append("🚀 Starting integrated process...")
        self.log_text.append(f"Download locales: {', '.join(download_locales)}")
        self.log_text.append(f"Devices to flash: {len(device_configs)}")
        self.log_text.append(f"Max parallel devices: {self.parallel_spin.value()}")
        if custom_urls:
            self.log_text.append(f"Custom URLs provided: {', '.join(custom_urls.keys())}")
        self.log_text.append("=" * 60)
        
        # Start worker with parallel setting
        max_parallel = self.parallel_spin.value()
        self.worker = IntegratedWorker(download_locales, device_configs, custom_urls, max_parallel)
        self.worker.progress_signal.connect(self.update_progress)
        self.worker.phase_signal.connect(self.update_phase)
        self.worker.device_log_signal.connect(self.append_log)
        self.worker.finished_signal.connect(self.process_finished)
        self.worker.start()
    
    def update_progress(self, message, value):
        self.status_label.setText(message)
        self.progress_bar.setValue(value)
    
    def update_phase(self, phase, status):
        if phase == "download":
            if status == "running":
                self.phase1_label.setText("① Download ⏳")
            elif status == "complete":
                self.phase1_label.setText("① Download ✅")
        elif phase == "organize":
            if status == "running":
                self.phase2_label.setText("② Organize ⏳")
            elif status == "complete":
                self.phase2_label.setText("② Organize ✅")
        elif phase == "flash":
            if status == "running":
                self.phase3_label.setText("③ Flash ⏳")
            elif status == "complete":
                self.phase3_label.setText("③ Flash ✅")
    
    def append_log(self, message):
        self.log_text.append(message)
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def process_finished(self, success, message):
        # Re-enable UI
        self.start_btn.setEnabled(True)
        for widget in self.device_widgets:
            widget.setEnabled(True)
        
        if success:
            self.status_bar.showMessage("✅ Process completed successfully!")
            QMessageBox.information(self, "Success", message)
        else:
            self.status_bar.showMessage("❌ Process failed!")
            QMessageBox.critical(self, "Error", message)
    
    # ========================================
    # DIRECT FLASH TOOL LAUNCHER (Tab 3)
    # ========================================
    
    def launch_direct_flash_tool(self):
        """Launch the device_specific_gui_parallel.py as a separate process"""
        try:
            script_path = os.path.join(os.path.dirname(__file__), "device_specific_gui_parallel.py")
            
            if not os.path.exists(script_path):
                QMessageBox.critical(
                    self, "Error",
                    f"device_specific_gui_parallel.py not found at:\n{script_path}"
                )
                return
            
            # Launch as separate process
            subprocess.Popen([sys.executable, script_path])
            
            QMessageBox.information(
                self, "Launched",
                "Direct Flash Tool has been launched in a separate window."
            )
            
        except Exception as e:
            QMessageBox.critical(
                self, "Error",
                f"Failed to launch Direct Flash Tool:\n{str(e)}"
            )
    
    def launch_download_only_tool(self):
        """Launch the download_only_gui.py as a separate process"""
        try:
            script_path = os.path.join(os.path.dirname(__file__), "download_only_gui.py")
            
            if not os.path.exists(script_path):
                QMessageBox.critical(
                    self, "Error",
                    f"download_only_gui.py not found at:\n{script_path}"
                )
                return
            
            # Launch as separate process
            subprocess.Popen([sys.executable, script_path])
            
            QMessageBox.information(
                self, "Launched",
                "Download Only Tool has been launched in a separate window."
            )
            
        except Exception as e:
            QMessageBox.critical(
                self, "Error",
                f"Failed to launch Download Only Tool:\n{str(e)}"
            )

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    window = IntegratedGUI()
    window.show()
    
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()
