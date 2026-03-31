#!/usr/bin/env python3
import sys
import subprocess
import os
import time
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QPushButton, QComboBox, QLineEdit, 
                             QTextEdit, QScrollArea, QFileDialog, QMessageBox)
from PyQt5.QtCore import QThread, pyqtSignal, Qt
from PyQt5.QtGui import QFont

class FlashWorker(QThread):
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(int, int)
    progress_signal = pyqtSignal(int, int)  # success_count, total_count
    
    def __init__(self, device_configs):
        super().__init__()
        self.device_configs = device_configs
        
    def run(self):
        success_count = 0
        for i, config in enumerate(self.device_configs, 1):
            device_id = config['device']
            country = config['country']
            locale = config['locale']
            folder = config['folder']
            
            self.log_signal.emit(f"\n🎯 DEVICE {i}/{len(self.device_configs)}: {device_id}")
            self.log_signal.emit(f"🌍 Country: {country} | Locale: {locale}")
            self.log_signal.emit(f"📁 Folder: {folder}")
            self.log_signal.emit("─" * 60)
            
            if self.flash_device(device_id, country, locale, folder):
                success_count += 1
            
            self.progress_signal.emit(success_count, len(self.device_configs))
                
        self.finished_signal.emit(success_count, len(self.device_configs))
    
    def flash_device(self, device_id, country, locale, folder):
        try:
            # Change to APK folder
            original_dir = os.getcwd()
            os.chdir(folder)
            
            # Make setup script executable
            setup_script = "./setup_aaa_android.sh"
            if os.path.exists(setup_script):
                os.chmod(setup_script, 0o755)
                self.log_signal.emit("🔧 Made setup script executable")
            
            # Kill and restart ADB server
            self.log_signal.emit("🔄 Killing ADB server...")
            subprocess.run(['adb', 'kill-server'], capture_output=True)
            time.sleep(2)
            
            self.log_signal.emit("🚀 Starting ADB server...")
            subprocess.run(['adb', 'start-server'], capture_output=True)
            time.sleep(3)
            
            # Set environment
            env = os.environ.copy()
            env['ANDROID_SERIAL'] = device_id
            
            # Run bash script
            cmd = ["./setup_aaa_android.sh", "-s", device_id, "-c", country, "-l", locale]
            self.log_signal.emit(f"🚀 Command: {' '.join(cmd)}")
            
            # Execute with real-time output
            process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, 
                                     stderr=subprocess.STDOUT, text=True, bufsize=1)
            
            for line in process.stdout:
                self.log_signal.emit(line.rstrip())
            
            process.wait()
            os.chdir(original_dir)
            
            if process.returncode == 0:
                self.log_signal.emit(f"✅ Device {device_id} flashed successfully")
                return True
            else:
                self.log_signal.emit(f"❌ Device {device_id} failed with code {process.returncode}")
                return False
                
        except Exception as e:
            self.log_signal.emit(f"❌ Error flashing {device_id}: {str(e)}")
            return False

class DeviceConfigWidget(QWidget):
    def __init__(self, device_id):
        super().__init__()
        self.device_id = device_id
        self.initUI()
        
    def initUI(self):
        layout = QHBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 15, 20, 15)
        
        # Device ID with styling
        device_label = QLabel(f"📱 {self.device_id}")
        device_label.setMinimumWidth(150)
        device_label.setStyleSheet("""
            QLabel {
                font-weight: bold;
                font-size: 12px;
                color: #2c3e50;
                padding: 8px;
                background-color: #ecf0f1;
                border-radius: 6px;
                border-left: 4px solid #3498db;
            }
        """)
        layout.addWidget(device_label)
        
        # Locale selection with styling
        locale_container = QWidget()
        locale_layout = QVBoxLayout(locale_container)
        locale_layout.setContentsMargins(0, 0, 0, 0)
        locale_layout.setSpacing(5)
        
        locale_label = QLabel("🌍 Locale")
        locale_label.setStyleSheet("font-weight: bold; color: #34495e; font-size: 11px;")
        locale_layout.addWidget(locale_label)
        
        self.locale_combo = QComboBox()
        self.locale_combo.addItems(["US (en-US)", "GB (en-GB)", "CA (en-CA)", "DE (de-DE)", "FR (fr-FR)"])
        self.locale_combo.setCurrentText("GB (en-GB)")
        self.locale_combo.setStyleSheet("""
            QComboBox {
                padding: 8px 12px;
                border: 2px solid #bdc3c7;
                border-radius: 6px;
                background-color: white;
                font-size: 11px;
                min-width: 120px;
            }
            QComboBox:hover {
                border-color: #3498db;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
        """)
        locale_layout.addWidget(self.locale_combo)
        layout.addWidget(locale_container)
        
        # Folder selection with styling
        folder_container = QWidget()
        folder_layout = QVBoxLayout(folder_container)
        folder_layout.setContentsMargins(0, 0, 0, 0)
        folder_layout.setSpacing(5)
        
        folder_label = QLabel("📁 APK Folder")
        folder_label.setStyleSheet("font-weight: bold; color: #34495e; font-size: 11px;")
        folder_layout.addWidget(folder_label)
        
        folder_input_layout = QHBoxLayout()
        folder_input_layout.setSpacing(8)
        
        self.folder_input = QLineEdit()
        self.folder_input.setPlaceholderText("Select APK folder...")
        self.folder_input.setMinimumWidth(300)
        self.folder_input.setStyleSheet("""
            QLineEdit {
                padding: 8px 12px;
                border: 2px solid #bdc3c7;
                border-radius: 6px;
                background-color: white;
                font-size: 11px;
            }
            QLineEdit:focus {
                border-color: #3498db;
            }
        """)
        folder_input_layout.addWidget(self.folder_input)
        
        self.browse_btn = QPushButton("Browse")
        self.browse_btn.clicked.connect(self.browse_folder)
        self.browse_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 6px;
                font-weight: bold;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
            QPushButton:pressed {
                background-color: #21618c;
            }
        """)
        folder_input_layout.addWidget(self.browse_btn)
        
        folder_layout.addLayout(folder_input_layout)
        layout.addWidget(folder_container)
        
    def browse_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, f"Select APK folder for {self.device_id}",
            "/home/ANT.AMAZON.COM/kushalll/Videos/v10 - working with one after the other build /2025-10-06_11-31-02"
        )
        if folder:
            # Check if setup script exists
            setup_script = os.path.join(folder, "setup_aaa_android.sh")
            if os.path.exists(setup_script):
                self.folder_input.setText(folder)
            else:
                QMessageBox.warning(
                    self, "Invalid Folder",
                    f"setup_aaa_android.sh not found in:\n{folder}"
                )
    
    def get_config(self):
        # Parse locale
        locale_text = self.locale_combo.currentText()
        if "US" in locale_text:
            country, locale = "US", "en-US"
        elif "GB" in locale_text:
            country, locale = "GB", "en-GB"
        elif "CA" in locale_text:
            country, locale = "CA", "en-CA"
        elif "DE" in locale_text:
            country, locale = "DE", "de-DE"
        elif "FR" in locale_text:
            country, locale = "FR", "fr-FR"
        else:
            country, locale = "US", "en-US"
            
        return {
            'device': self.device_id,
            'country': country,
            'locale': locale,
            'folder': self.folder_input.text()
        }

class DeviceSpecificGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.device_widgets = []
        self.initUI()
        
    def initUI(self):
        self.setWindowTitle("🔧 Device-Specific Flash Tool")
        self.setGeometry(100, 100, 1000, 750)
        
        # Set application style
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f8f9fa;
            }
            QScrollArea {
                border: none;
                background-color: white;
                border-radius: 8px;
            }
            QTextEdit {
                border: 2px solid #dee2e6;
                border-radius: 8px;
                background-color: #212529;
                color: #00ff00;
                font-family: 'Courier New', monospace;
                padding: 10px;
            }
        """)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setSpacing(20)
        layout.setContentsMargins(25, 25, 25, 25)
        
        # Header with gradient background
        header_widget = QWidget()
        header_widget.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #667eea, stop:1 #764ba2);
                border-radius: 12px;
                padding: 20px;
            }
        """)
        header_layout = QVBoxLayout(header_widget)
        
        header = QLabel("🔧 Device-Specific Flash Configuration")
        header.setFont(QFont("Arial", 18, QFont.Bold))
        header.setStyleSheet("color: white; padding: 10px;")
        header.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(header)
        
        subtitle = QLabel("Configure and flash multiple Android devices simultaneously")
        subtitle.setFont(QFont("Arial", 11))
        subtitle.setStyleSheet("color: #e8e8e8; padding-bottom: 5px;")
        subtitle.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(subtitle)
        
        layout.addWidget(header_widget)
        
        # Statistics panel
        self.stats_widget = QWidget()
        self.stats_widget.setStyleSheet("""
            QWidget {
                background-color: white;
                border: 2px solid #e9ecef;
                border-radius: 10px;
                padding: 15px;
            }
        """)
        stats_layout = QHBoxLayout(self.stats_widget)
        stats_layout.setSpacing(30)
        
        # Connected devices stat
        self.connected_stat = self.create_stat_widget("📱", "Connected", "0", "#3498db")
        stats_layout.addWidget(self.connected_stat)
        
        # Configured devices stat  
        self.configured_stat = self.create_stat_widget("⚙️", "Configured", "0", "#f39c12")
        stats_layout.addWidget(self.configured_stat)
        
        # Flashed devices stat
        self.flashed_stat = self.create_stat_widget("✅", "Flashed", "0", "#27ae60")
        stats_layout.addWidget(self.flashed_stat)
        
        # Failed devices stat
        self.failed_stat = self.create_stat_widget("❌", "Failed", "0", "#e74c3c")
        stats_layout.addWidget(self.failed_stat)
        
        stats_layout.addStretch()
        layout.addWidget(self.stats_widget)
        
        # Device list area with card styling
        devices_label = QLabel("📱 Connected Devices")
        devices_label.setFont(QFont("Arial", 14, QFont.Bold))
        devices_label.setStyleSheet("color: #2c3e50; margin-bottom: 10px;")
        layout.addWidget(devices_label)
        
        self.device_area = QScrollArea()
        self.device_widget = QWidget()
        self.device_layout = QVBoxLayout(self.device_widget)
        self.device_layout.setSpacing(15)
        self.device_area.setWidget(self.device_widget)
        self.device_area.setWidgetResizable(True)
        self.device_area.setMinimumHeight(200)
        layout.addWidget(self.device_area)
        
        # Buttons with modern styling
        button_layout = QHBoxLayout()
        button_layout.setSpacing(15)
        
        refresh_btn = QPushButton("🔄 Refresh Devices")
        refresh_btn.clicked.connect(self.scan_devices)
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #17a2b8;
                color: white;
                border: none;
                padding: 12px 24px;
                border-radius: 8px;
                font-weight: bold;
                font-size: 12px;
                min-width: 150px;
            }
            QPushButton:hover {
                background-color: #138496;
                transform: translateY(-1px);
            }
            QPushButton:pressed {
                background-color: #117a8b;
            }
        """)
        button_layout.addWidget(refresh_btn)
        
        button_layout.addStretch()
        
        self.flash_btn = QPushButton("🚀 Flash All Devices")
        self.flash_btn.clicked.connect(self.start_flash)
        self.flash_btn.setMinimumHeight(50)
        self.flash_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #28a745, stop:1 #20c997);
                color: white;
                border: none;
                padding: 15px 30px;
                border-radius: 10px;
                font-weight: bold;
                font-size: 14px;
                min-width: 200px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #218838, stop:1 #1e7e34);
            }
            QPushButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #1e7e34, stop:1 #155724);
            }
            QPushButton:disabled {
                background-color: #6c757d;
                color: #adb5bd;
            }
        """)
        button_layout.addWidget(self.flash_btn)
        
        layout.addLayout(button_layout)
        
        # Log area with terminal styling
        log_label = QLabel("📝 Operation Logs")
        log_label.setFont(QFont("Arial", 14, QFont.Bold))
        log_label.setStyleSheet("color: #2c3e50; margin-top: 10px; margin-bottom: 5px;")
        layout.addWidget(log_label)
        
        self.log_text = QTextEdit()
        self.log_text.setFont(QFont("Courier New", 10))
        self.log_text.setMaximumHeight(220)
        layout.addWidget(self.log_text)
        
        # Status bar with styling
        self.status_bar = self.statusBar()
        self.status_bar.setStyleSheet("""
            QStatusBar {
                background-color: #343a40;
                color: white;
                font-weight: bold;
                padding: 5px;
            }
        """)
        self.status_bar.showMessage("Ready")
        
        # Initial scan
        self.scan_devices()
    
    def create_stat_widget(self, icon, label, value, color):
        widget = QWidget()
        widget.setStyleSheet(f"""
            QWidget {{
                background-color: {color}15;
                border-left: 4px solid {color};
                border-radius: 6px;
                padding: 10px;
            }}
        """)
        layout = QVBoxLayout(widget)
        layout.setSpacing(5)
        layout.setContentsMargins(15, 10, 15, 10)
        
        # Icon and value row
        top_layout = QHBoxLayout()
        icon_label = QLabel(icon)
        icon_label.setStyleSheet("font-size: 20px;")
        top_layout.addWidget(icon_label)
        
        top_layout.addStretch()
        
        value_label = QLabel(value)
        value_label.setStyleSheet(f"font-size: 24px; font-weight: bold; color: {color};")
        value_label.setObjectName(f"{label.lower()}_value")
        top_layout.addWidget(value_label)
        
        layout.addLayout(top_layout)
        
        # Label
        label_widget = QLabel(label)
        label_widget.setStyleSheet(f"font-size: 12px; color: {color}; font-weight: bold;")
        layout.addWidget(label_widget)
        
        return widget
    
    def update_stats(self):
        connected_count = len(self.device_widgets)
        configured_count = sum(1 for w in self.device_widgets if w.folder_input.text().strip())
        
        # Update connected and configured counts
        self.connected_stat.findChild(QLabel, "connected_value").setText(str(connected_count))
        self.configured_stat.findChild(QLabel, "configured_value").setText(str(configured_count))
        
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
                    # Create card container for each device
                    card_widget = QWidget()
                    card_widget.setStyleSheet("""
                        QWidget {
                            background-color: white;
                            border: 1px solid #e9ecef;
                            border-radius: 10px;
                            margin: 5px;
                        }
                        QWidget:hover {
                            border-color: #3498db;
                            box-shadow: 0 4px 8px rgba(52, 152, 219, 0.1);
                        }
                    """)
                    
                    card_layout = QVBoxLayout(card_widget)
                    card_layout.setContentsMargins(15, 15, 15, 15)
                    
                    device_widget = DeviceConfigWidget(device_id)
                    card_layout.addWidget(device_widget)
                    
                    self.device_widgets.append(device_widget)
                    self.device_layout.addWidget(card_widget)
                
                self.flash_btn.setEnabled(True)
                self.status_bar.showMessage(f"✅ Found {len(devices)} device(s) ready for configuration")
                self.update_stats()
            else:
                no_devices_widget = QWidget()
                no_devices_widget.setStyleSheet("""
                    QWidget {
                        background-color: #fff3cd;
                        border: 1px solid #ffeaa7;
                        border-radius: 10px;
                        padding: 30px;
                        margin: 20px;
                    }
                """)
                no_devices_layout = QVBoxLayout(no_devices_widget)
                
                no_devices_icon = QLabel("⚠️")
                no_devices_icon.setAlignment(Qt.AlignCenter)
                no_devices_icon.setStyleSheet("font-size: 48px; margin-bottom: 10px;")
                no_devices_layout.addWidget(no_devices_icon)
                
                no_devices = QLabel("No devices found")
                no_devices.setAlignment(Qt.AlignCenter)
                no_devices.setStyleSheet("font-size: 16px; font-weight: bold; color: #856404; margin-bottom: 5px;")
                no_devices_layout.addWidget(no_devices)
                
                instruction = QLabel("Connect your Android devices via USB and click 'Refresh Devices'")
                instruction.setAlignment(Qt.AlignCenter)
                instruction.setStyleSheet("font-size: 12px; color: #856404;")
                no_devices_layout.addWidget(instruction)
                
                self.device_layout.addWidget(no_devices_widget)
                self.flash_btn.setEnabled(False)
                self.status_bar.showMessage("❌ No devices detected")
                self.update_stats()
                
        except Exception as e:
            error_widget = QWidget()
            error_widget.setStyleSheet("""
                QWidget {
                    background-color: #f8d7da;
                    border: 1px solid #f5c6cb;
                    border-radius: 10px;
                    padding: 20px;
                    margin: 20px;
                }
            """)
            error_layout = QVBoxLayout(error_widget)
            
            error_icon = QLabel("❌")
            error_icon.setAlignment(Qt.AlignCenter)
            error_icon.setStyleSheet("font-size: 36px; margin-bottom: 10px;")
            error_layout.addWidget(error_icon)
            
            error_label = QLabel(f"Error scanning devices: {str(e)}")
            error_label.setAlignment(Qt.AlignCenter)
            error_label.setStyleSheet("font-weight: bold; color: #721c24;")
            error_layout.addWidget(error_label)
            
            self.device_layout.addWidget(error_widget)
            self.flash_btn.setEnabled(False)
    
    def start_flash(self):
        # Get configurations from all device widgets
        device_configs = []
        for widget in self.device_widgets:
            config = widget.get_config()
            if not config['folder']:
                QMessageBox.warning(
                    self, "Missing Folder",
                    f"Please select APK folder for device {config['device']}"
                )
                return
            device_configs.append(config)
        
        if not device_configs:
            return
        
        # Disable UI
        self.flash_btn.setEnabled(False)
        for widget in self.device_widgets:
            widget.setEnabled(False)
        
        self.status_bar.showMessage("Flashing in progress...")
        
        # Clear logs
        self.log_text.clear()
        self.log_text.append(f"🚀 Starting flash process for {len(device_configs)} device(s)")
        self.log_text.append("=" * 60)
        
        # Start worker thread
        self.worker = FlashWorker(device_configs)
        self.worker.log_signal.connect(self.append_log)
        self.worker.finished_signal.connect(self.flash_finished)
        self.worker.progress_signal.connect(self.update_flash_progress)
        self.worker.start()
    
    def append_log(self, message):
        self.log_text.append(message)
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def update_flash_progress(self, success_count, total_count):
        failed_count = (total_count - success_count) if total_count > success_count else 0
        self.flashed_stat.findChild(QLabel, "flashed_value").setText(str(success_count))
        self.failed_stat.findChild(QLabel, "failed_value").setText(str(failed_count))
    
    def flash_finished(self, success_count, total_count):
        # Re-enable UI
        self.flash_btn.setEnabled(True)
        for widget in self.device_widgets:
            widget.setEnabled(True)c   
        
        if success_count == total_count:
            self.status_bar.showMessage(f"✅ All {total_count} devices flashed successfully!")
            self.log_text.append(f"\n🎉 SUCCESS: {success_count}/{total_count} devices flashed!")
        else:
            self.status_bar.showMessage(f"⚠️ {success_count}/{total_count} devices flashed")
            self.log_text.append(f"\n⚠️ PARTIAL SUCCESS: {success_count}/{total_count} devices flashed")

def main():
    app = QApplication(sys.argv)
    window = DeviceSpecificGUI()
    window.show()
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()
