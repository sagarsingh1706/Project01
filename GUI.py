import sys
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QCheckBox, QPushButton, QLabel, 
                            QProgressBar, QGroupBox, QMessageBox, QStyle, QFrame)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QPropertyAnimation, QEasingCurve
from PyQt5.QtGui import QFont, QPalette, QColor, QIcon, QPixmap, QPainter, QLinearGradient
from AutoDownload import DownloadManager
from organize_apks import main as organize_files
class DownloadThread(QThread):
    progress_signal = pyqtSignal(str, int)
    finished_signal = pyqtSignal(bool, str)
    organization_signal = pyqtSignal(str)

    def __init__(self, locales):
        super().__init__()
        self.locales = locales

    def run(self):
        try:
            download_manager = DownloadManager(
                progress_callback=lambda msg, pct: self.progress_signal.emit(msg, pct)
            )
            success, result = download_manager.download_files(self.locales)
            
            if success:
                self.progress_signal.emit("Starting file organization...", 95)
                try:
                    organize_files(result)  # Pass the download path to organizer
                    self.progress_signal.emit("Organization completed successfully!", 100)
                    self.finished_signal.emit(True, result)
                except Exception as e:
                    self.organization_signal.emit(f"Organization failed: {str(e)}")
                    self.finished_signal.emit(False, str(e))
            else:
                self.finished_signal.emit(False, result)
        except Exception as e:
            self.finished_signal.emit(False, str(e))

class BuildDownloadGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.initUI()

    def initUI(self):
        # Set window properties
        self.setWindowTitle('Build Download Tool')
        self.setGeometry(100, 100, 900, 700)
        self.setMinimumSize(850, 650)
        
        # Clean, simple design
        self.setStyleSheet("""
            QMainWindow {
                background: #2b2b2b;
                color: #ffffff;
            }
            
            QWidget {
                background: transparent;
                color: #ffffff;
                font-family: Arial, sans-serif;
            }
            
            QGroupBox {
                font-weight: bold;
                font-size: 18px;
                border: 2px solid #4a9eff;
                border-radius: 10px;
                margin-top: 15px;
                padding-top: 15px;
                background: #3a3a3a;
                color: #ffffff;
            }
            
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 8px 15px;
                color: #ffffff;
                background: #4a9eff;
                border-radius: 15px;
                font-weight: bold;
                font-size: 16px;
            }
            
            QPushButton {
                background: #ff6b35;
                color: #ffffff;
                border: none;
                padding: 20px 40px;
                border-radius: 10px;
                font-weight: bold;
                font-size: 18px;
                min-height: 30px;
            }
            
            QPushButton:hover {
                background: #ff8c5a;
            }
            
            QPushButton:pressed {
                background: #e55a2b;
            }
            
            QPushButton:disabled {
                background: #666666;
                color: #999999;
            }
            
            QCheckBox {
                spacing: 15px;
                font-size: 16px;
                color: #ffffff;
                font-weight: bold;
                padding: 15px 20px;
                background: #404040;
                border: 2px solid #555555;
                border-radius: 8px;
                margin: 10px;
            }
            
            QCheckBox:hover {
                background: #4a4a4a;
                border-color: #4a9eff;
            }
            
            QCheckBox::indicator {
                width: 24px;
                height: 24px;
                border: 2px solid #888888;
                border-radius: 4px;
                background: #2b2b2b;
            }
            
            QCheckBox::indicator:hover {
                border-color: #4a9eff;
            }
            
            QCheckBox::indicator:checked {
                background: #4a9eff;
                border-color: #4a9eff;
            }
            
            QProgressBar {
                border: 2px solid #555555;
                border-radius: 8px;
                text-align: center;
                height: 35px;
                background: #404040;
                color: #ffffff;
                font-weight: bold;
                font-size: 16px;
            }
            
            QProgressBar::chunk {
                background: #4a9eff;
                border-radius: 6px;
                margin: 1px;
            }
            
            QLabel {
                color: #ffffff;
            }
            
            .title-label {
                background: #3a3a3a;
                border: 3px solid #4a9eff;
                border-radius: 15px;
                padding: 30px;
                font-size: 28px;
                font-weight: bold;
                color: #4a9eff;
            }
            
            .subtitle-label {
                font-size: 18px;
                color: #cccccc;
                font-weight: normal;
                margin: 15px 0;
            }
            
            .status-label {
                background: #404040;
                border: 2px solid #555555;
                border-radius: 8px;
                padding: 25px;
                font-size: 18px;
                color: #ffffff;
                font-weight: bold;
                min-height: 60px;
            }
        """)

        # Create central widget and main layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(30)
        main_layout.setContentsMargins(40, 40, 40, 40)

        # Header
        welcome_label = QLabel('Build Download Tool')
        welcome_label.setProperty("class", "title-label")
        welcome_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(welcome_label)
        
        subtitle = QLabel('Download and organize build files')
        subtitle.setProperty("class", "subtitle-label")
        subtitle.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(subtitle)

        # Locale Selection
        locale_group = QGroupBox("Select Target Locales")
        locale_layout = QVBoxLayout()
        locale_layout.setSpacing(20)
        
        checkbox_container = QHBoxLayout()
        checkbox_container.setSpacing(50)
        
        self.us_checkbox = QCheckBox("United States (US)")
        self.gb_checkbox = QCheckBox("Great Britain (GB)")
        self.ca_checkbox = QCheckBox("Canada (CA)")
        
        checkbox_container.addStretch()
        checkbox_container.addWidget(self.us_checkbox)
        checkbox_container.addWidget(self.gb_checkbox)
        checkbox_container.addWidget(self.ca_checkbox)
        checkbox_container.addStretch()
        
        locale_layout.addLayout(checkbox_container)
        locale_group.setLayout(locale_layout)
        main_layout.addWidget(locale_group)

        # Download Button
        button_layout = QHBoxLayout()
        self.download_button = QPushButton("Start Download")
        self.download_button.setMinimumHeight(70)
        self.download_button.clicked.connect(self.start_download)
        
        button_layout.addStretch()
        button_layout.addWidget(self.download_button)
        button_layout.addStretch()
        main_layout.addLayout(button_layout)

        # Progress Section
        progress_group = QGroupBox("Download Progress")
        progress_layout = QVBoxLayout()
        progress_layout.setSpacing(25)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setFormat("%p% Complete")
        progress_layout.addWidget(self.progress_bar)
        
        self.status_label = QLabel("Ready to start download")
        self.status_label.setProperty("class", "status-label")
        self.status_label.setAlignment(Qt.AlignCenter)
        progress_layout.addWidget(self.status_label)
        
        progress_group.setLayout(progress_layout)
        main_layout.addWidget(progress_group)

        main_layout.addStretch()

    def start_download(self):
        selected_locales = []
        if self.us_checkbox.isChecked():
            selected_locales.append("US")
        if self.gb_checkbox.isChecked():
            selected_locales.append("GB")
        if self.ca_checkbox.isChecked():
            selected_locales.append("CA")

        if not selected_locales:
            msg = QMessageBox(self)
            msg.setWindowTitle("Selection Required")
            msg.setText("Please select at least one locale.")
            msg.setIcon(QMessageBox.Warning)
            msg.setStyleSheet("""
                QMessageBox {
                    background: #3a3a3a;
                    color: #ffffff;
                    border: 2px solid #ff6b35;
                    border-radius: 8px;
                }
                QMessageBox QPushButton {
                    background: #4a9eff;
                    color: #ffffff;
                    border: none;
                    padding: 10px 20px;
                    border-radius: 6px;
                    font-weight: bold;
                    min-width: 100px;
                }
            """)
            msg.exec_()
            return

        self.download_button.setEnabled(False)
        self.download_button.setText("Downloading...")
        self.us_checkbox.setEnabled(False)
        self.gb_checkbox.setEnabled(False)
        self.ca_checkbox.setEnabled(False)
        self.progress_bar.setValue(0)
        self.status_label.setText("Starting download...")

        self.download_thread = DownloadThread(selected_locales)
        self.download_thread.progress_signal.connect(self.update_progress)
        self.download_thread.finished_signal.connect(self.download_finished)
        self.download_thread.start()

    def update_progress(self, status, value):
        self.status_label.setText(status)
        self.progress_bar.setValue(value)

    def download_finished(self, success, message):
        self.download_button.setEnabled(True)
        self.download_button.setText("Start Download")
        self.us_checkbox.setEnabled(True)
        self.gb_checkbox.setEnabled(True)
        self.ca_checkbox.setEnabled(True)

        msg = QMessageBox(self)
        msg.setStyleSheet("""
            QMessageBox {
                background: #3a3a3a;
                color: #ffffff;
                border: 2px solid #4a9eff;
                border-radius: 8px;
                min-width: 400px;
            }
            QMessageBox QPushButton {
                background: #4a9eff;
                color: #ffffff;
                border: none;
                padding: 10px 20px;
                border-radius: 6px;
                font-weight: bold;
                min-width: 100px;
            }
        """)

        if success:
            msg.setWindowTitle("Download Complete")
            msg.setText(f"Download completed successfully!\n\nFiles saved in: {message}")
            msg.setIcon(QMessageBox.Information)
            self.status_label.setText("Download completed")
            self.progress_bar.setValue(100)
        else:
            msg.setWindowTitle("Download Failed")
            msg.setText(f"Download failed: {message}")
            msg.setIcon(QMessageBox.Critical)
            self.status_label.setText("Download failed")
            self.progress_bar.setValue(0)
        
        msg.exec_()

    def organization_status(self, message):
        self.status_label.setText(message)

def main():
    app = QApplication(sys.argv)
    
    # Set application properties
    app.setApplicationName("Build Download & Flash Tool")
    app.setApplicationVersion("2.0")
    app.setOrganizationName("Development Tools")
    
    # Set modern application style
    app.setStyle('Fusion')
    
    # Set application icon (if available)
    try:
        app.setWindowIcon(QIcon("icon.png"))
    except:
        pass
    
    # Create and show the main window
    gui = BuildDownloadGUI()
    gui.show()
    
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()