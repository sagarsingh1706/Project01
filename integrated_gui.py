#!/usr/bin/env python3
import sys
import subprocess
import os
import time
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QPushButton, QLabel, QTextEdit, 
                            QComboBox, QCheckBox, QProgressBar, QMessageBox,
                            QFrame, QScrollArea, QSizePolicy, QSpacerItem, QSplitter, QGroupBox, QGridLayout)
from PyQt5.QtCore import QThread, pyqtSignal, Qt, QTimer
from PyQt5.QtGui import QFont, QIcon, QPixmap
from AutoDownload import DownloadManager
from organize_apks import main as organize_files

class IntegratedWorker(QThread):
    progress_signal = pyqtSignal(str, int)
    phase_signal = pyqtSignal(str, str)  # phase, status
    finished_signal = pyqtSignal(bool, str)
    device_log_signal = pyqtSignal(str)
    
    def __init__(self, download_locales, device_configs):
        super().__init__()
        self.download_locales = download_locales
        self.device_configs = device_configs
        self.download_path = None
        
        
    def run(self):
        try:
            # Phase 1: Download
            self.phase_signal.emit("download", "running")
            self.progress_signal.emit("Starting download process...", 5)
            
            download_manager = DownloadManager(
                progress_callback=lambda msg, pct: self.progress_signal.emit(msg, int(pct * 0.4))
            )
            success, result = download_manager.download_files(self.download_locales)
            
            if not success:
                self.finished_signal.emit(False, f"Download failed: {result}")
                return
                
            self.download_path = result
            self.phase_signal.emit("download", "complete")
            
            # Phase 2: Organize
            self.phase_signal.emit("organize", "running")
            self.progress_signal.emit("Organizing downloaded files...", 45)
            
            organize_success = organize_files(self.download_path)
            if not organize_success:
                self.finished_signal.emit(False, "File organization failed")
                return
                
            self.phase_signal.emit("organize", "complete")
            
            # Phase 3: Flash devices
            self.phase_signal.emit("flash", "running")
            self.progress_signal.emit("Starting device flashing...", 50)
            
            success_count = self.flash_all_devices()
            
            self.phase_signal.emit("flash", "complete")
            self.progress_signal.emit("Process completed!", 100)
            
            if success_count == len(self.device_configs):
                self.finished_signal.emit(True, f"All {success_count} devices flashed successfully!")
            else:
                self.finished_signal.emit(True, f"{success_count}/{len(self.device_configs)} devices flashed successfully")
                
        except Exception as e:
            self.finished_signal.emit(False, str(e))
    
    def flash_all_devices(self):
        success_count = 0
        total_devices = len(self.device_configs)
        
        for i, config in enumerate(self.device_configs, 1):
            device_id = config['device']
            country = config['country']
            locale = config['locale']
            
            # Determine folder path
            if config['folder'] == 'auto':
                # Match organize_apks.py naming convention
                folder_path = os.path.join(self.download_path, f"locale_{locale.replace('-', '_')}")
            else:
                folder_path = config['folder']
            
            self.device_log_signal.emit(f"\n🎯 DEVICE {i}/{total_devices}: {device_id}")
            self.device_log_signal.emit(f"🌍 Country: {country} | Locale: {locale}")
            self.device_log_signal.emit(f"📁 Folder: {folder_path}")
            self.device_log_signal.emit("─" * 60)
            
            # Update progress
            base_progress = 50 + (i-1) * (45 // total_devices)
            self.progress_signal.emit(f"Flashing device {i}/{total_devices}: {device_id}", base_progress)
            
            if self.flash_device(device_id, country, locale, folder_path):
                success_count += 1
                
        return success_count
    
    def flash_device(self, device_id, country, locale, folder_path):
        try:
            if not os.path.exists(folder_path):
                self.device_log_signal.emit(f"❌ Folder not found: {folder_path}")
                return False
                
            # Change to folder
            original_dir = os.getcwd()
            os.chdir(folder_path)
            
            # Make setup script executable
            setup_script = "./setup_aaa_android.sh"
            if os.path.exists(setup_script):
                os.chmod(setup_script, 0o755)
                self.device_log_signal.emit("🔧 Made setup script executable")
            else:
                self.device_log_signal.emit("❌ setup_aaa_android.sh not found")
                os.chdir(original_dir)
                return False
            
            # Kill and restart ADB
            self.device_log_signal.emit("🔄 Restarting ADB...")
            subprocess.run(['adb', 'kill-server'], capture_output=True)
            time.sleep(2)
            subprocess.run(['adb', 'start-server'], capture_output=True)
            time.sleep(3)
            
            # Set environment
            env = os.environ.copy()
            env['ANDROID_SERIAL'] = device_id
            
            # Run flash command
            cmd = ["./setup_aaa_android.sh", "-s", device_id, "-c", country, "-l", locale]
            self.device_log_signal.emit(f"🚀 Command: {' '.join(cmd)}")
            
            process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, 
                                     stderr=subprocess.STDOUT, text=True, bufsize=1)
            
            for line in process.stdout:
                self.device_log_signal.emit(line.rstrip())
            
            process.wait()
            os.chdir(original_dir)
            
            if process.returncode == 0:
                self.device_log_signal.emit(f"✅ Device {device_id} flashed successfully")
                return True
            else:
                self.device_log_signal.emit(f"❌ Device {device_id} failed with code {process.returncode}")
                return False
                
        except Exception as e:
            self.device_log_signal.emit(f"❌ Error flashing {device_id}: {str(e)}")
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
        
        # Folder selection with enhanced styling
        folder_container = QWidget()
        folder_layout = QHBoxLayout(folder_container)
        folder_layout.setContentsMargins(0, 0, 0, 0)
        
        folder_icon = QLabel("Folder:")
        folder_icon.setFont(QFont('Segoe UI', 10, QFont.Bold))
        folder_layout.addWidget(folder_icon)
        
        self.folder_combo = QComboBox()
        self.folder_combo.addItems(["Auto-Select", "Custom Folder"])
        self.folder_combo.setFont(QFont('Segoe UI', 10))
        self.folder_combo.setStyleSheet("""
            QComboBox {
                padding: 8px 12px;
                border: 2px solid #e0e0e0;
                border-radius: 5px;
                background: white;
                min-width: 140px;
            }
            QComboBox:hover {
                border-color: #007acc;
            }
        """)
        folder_layout.addWidget(self.folder_combo)
        layout.addWidget(folder_container)
        
    def get_config(self):
        # Parse locale
        locale_text = self.locale_combo.currentText()
        if "US" in locale_text:
            country, locale = "US", "en-US"
        elif "GB" in locale_text:
            country, locale = "GB", "en-GB"
        elif "DE" in locale_text:
            country, locale = "DE", "de-DE"
        elif "FR" in locale_text:
            country, locale = "FR", "fr-FR"
        else:
            country, locale = "US", "en-US"
            
        folder = "auto" if "Auto-Select" in self.folder_combo.currentText() else "custom"
            
        return {
            'device': self.device_id,
            'country': country,
            'locale': locale,
            'folder': folder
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
        min_width = min(800, int(screen_width * 0.6))
        min_height = min(600, int(screen_height * 0.7))
        self.setMinimumSize(min_width, min_height)
        
        # Initial window size (80% of screen, but not larger than 1400x1000)
        initial_width = min(int(screen_width * 0.8), 1400)
        initial_height = min(int(screen_height * 0.8), 1000)
        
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
        
        # Create horizontal layout for main content
        content_splitter = QSplitter(Qt.Horizontal)
        
        # Left panel for configuration
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setSpacing(15)
        
        # Download Configuration with enhanced styling
        download_group = QGroupBox("Build Configuration & Locale Selection")
        download_group.setFont(QFont('Segoe UI', 11, QFont.Bold))
        download_layout = QVBoxLayout()  # Changed to vertical for better mobile layout
        download_layout.setSpacing(15)
        
        # Create styled checkboxes with descriptions in a responsive grid
        checkbox_container = QWidget()
        checkbox_layout = QGridLayout(checkbox_container)
        checkbox_layout.setSpacing(10)
        
        # US checkbox
        us_container = QWidget()
        us_layout = QVBoxLayout(us_container)
        us_layout.setContentsMargins(0, 0, 0, 0)
        self.us_checkbox = QCheckBox("United States (en-US)")
        self.us_checkbox.setFont(QFont('Segoe UI', 10, QFont.Bold))
        self.us_checkbox.stateChanged.connect(self.update_device_locales)
        us_desc = QLabel("North American market build")
        us_desc.setStyleSheet("QLabel { color: #666; font-size: 9px; margin-left: 20px; }")
        us_layout.addWidget(self.us_checkbox)
        us_layout.addWidget(us_desc)
        
        # GB checkbox
        gb_container = QWidget()
        gb_layout = QVBoxLayout(gb_container)
        gb_layout.setContentsMargins(0, 0, 0, 0)
        self.gb_checkbox = QCheckBox("United Kingdom (en-GB)")
        self.gb_checkbox.setFont(QFont('Segoe UI', 10, QFont.Bold))
        self.gb_checkbox.stateChanged.connect(self.update_device_locales)
        gb_desc = QLabel("European market build")
        gb_desc.setStyleSheet("QLabel { color: #666; font-size: 9px; margin-left: 20px; }")
        gb_layout.addWidget(self.gb_checkbox)
        gb_layout.addWidget(gb_desc)
        
        # CA checkbox
        
        ca_container = QWidget()
        ca_layout = QVBoxLayout(ca_container)
        ca_layout.setContentsMargins(0, 0, 0, 0)
        self.ca_checkbox = QCheckBox("Canada (en-CA)")
        self.ca_checkbox.setFont(QFont('Segoe UI', 10, QFont.Bold))
        self.ca_checkbox.stateChanged.connect(self.update_device_locales)
        ca_desc = QLabel("Canadian market build")
        ca_desc.setStyleSheet("QLabel { color: #666; font-size: 9px; margin-left: 20px; }")
        ca_layout.addWidget(self.ca_checkbox)
        ca_layout.addWidget(ca_desc)
        
        checkbox_layout.addWidget(us_container, 0, 0)
        checkbox_layout.addWidget(gb_container, 0, 1)
        checkbox_layout.addWidget(ca_container, 1, 0)
        
        download_layout.addWidget(checkbox_container)
        download_group.setLayout(download_layout)
        left_layout.addWidget(download_group)
        
        # Device Configuration with professional styling
        device_group = QGroupBox("Connected Device Management")
        device_group.setFont(QFont('Segoe UI', 11, QFont.Bold))
        device_layout = QVBoxLayout()
        
        # Enhanced refresh button
        refresh_btn = QPushButton("Scan & Refresh Connected Devices")
        refresh_btn.setFont(QFont('Segoe UI', 10, QFont.Bold))
        refresh_btn.setMinimumHeight(35)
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
        
        # Enhanced validation warnings
        self.warning_label = QLabel("")
        self.warning_label.setStyleSheet("""
            QLabel { 
                color: #ff6600; 
                font-weight: bold; 
                font-size: 11px;
                padding: 8px;
                background: rgba(255, 102, 0, 0.1);
                border-radius: 5px;
                border-left: 4px solid #ff6600;
            }
        """)
        left_layout.addWidget(self.warning_label)
        
        # Professional start button
        self.start_btn = QPushButton("Execute Complete Build & Flash Pipeline")
        self.start_btn.setMinimumHeight(50)
        self.start_btn.setFont(QFont('Segoe UI', 12, QFont.Bold))
        self.start_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #28a745, stop:1 #1e7e34);
                color: white;
                border: none;
                border-radius: 8px;
                padding: 15px;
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
        left_layout.addWidget(self.start_btn)
        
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
        
        # Professional phase indicators
        phase_widget = QWidget()
        phase_widget.setStyleSheet("""
            QWidget {
                background: rgba(255, 255, 255, 0.8);
                border-radius: 8px;
                padding: 8px;
            }
        """)
        phase_layout = QHBoxLayout(phase_widget)
        
        self.phase1_label = QLabel("Phase 1: Download & Build")
        self.phase2_label = QLabel("Phase 2: Organization")
        self.phase3_label = QLabel("Phase 3: Device Flash")
        
        for label in [self.phase1_label, self.phase2_label, self.phase3_label]:
            label.setFont(QFont('Segoe UI', 9, QFont.Bold))
            label.setStyleSheet("""
                QLabel {
                    padding: 6px 10px;
                    border: 2px solid #e0e0e0;
                    border-radius: 6px;
                    background: white;
                    color: #666;
                }
            """)
            phase_layout.addWidget(label)
        
        progress_layout.addWidget(phase_widget)
        
        # Enhanced progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimumHeight(30)
        progress_layout.addWidget(self.progress_bar)
        
        # Status label
        self.status_label = QLabel("Ready to start...")
        self.status_label.setFont(QFont('Segoe UI', 10))
        self.status_label.setStyleSheet("""
            QLabel {
                padding: 8px;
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
        
        # Add content splitter to top widget
        top_layout.addWidget(content_splitter)
        
        # Store reference for resize event
        self.content_splitter = content_splitter
        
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
        if self.us_checkbox.isChecked():
            available_locales.append("US (en-US)")
        if self.gb_checkbox.isChecked():
            available_locales.append("GB (en-GB)")
        if self.ca_checkbox.isChecked():
            available_locales.append("CA (en-CA)")
        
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
        # Get selected download locales
        download_locales = []
        if self.us_checkbox.isChecked():
            download_locales.append("US")
        if self.gb_checkbox.isChecked():
            download_locales.append("GB")
        if self.ca_checkbox.isChecked():
            download_locales.append("CA")
        
        if not download_locales:
            return False, "Please select at least one locale to download!"
        
        if not self.device_widgets:
            return False, "No devices found!"
        
        # Check device configurations
        warnings = []
        for widget in self.device_widgets:
            config = widget.get_config()
            if config['country'] not in download_locales and config['country'] in ['US', 'GB']:
                warnings.append(f"Device {config['device']} needs {config['country']} locale but it's not selected for download")
        
        if warnings:
            self.warning_label.setText("⚠️ " + "; ".join(warnings))
        else:
            self.warning_label.setText("")
        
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
        self.log_text.append("=" * 60)
        
        # Start worker
        self.worker = IntegratedWorker(download_locales, device_configs)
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
                self.phase1_label.setText("Phase 1: Download ⏳")
            elif status == "complete":
                self.phase1_label.setText("Phase 1: Download ✅")
        elif phase == "organize":
            if status == "running":
                self.phase2_label.setText("Phase 2: Organize ⏳")
            elif status == "complete":
                self.phase2_label.setText("Phase 2: Organize ✅")
        elif phase == "flash":
            if status == "running":
                self.phase3_label.setText("Phase 3: Flash ⏳")
            elif status == "complete":
                self.phase3_label.setText("Phase 3: Flash ✅")
    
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

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    window = IntegratedGUI()
    window.show()
    
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()
