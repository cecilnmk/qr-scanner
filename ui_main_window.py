"""
PyQt6 Main Window UI for Windows QR Code Scanner Application.
"""

import os
import sys
import time
import logging
from typing import Optional, List

try:
    from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize, QUrl
    from PyQt6.QtGui import QIcon, QImage, QPixmap, QFont, QColor, QKeySequence, QAction, QDesktopServices
    from PyQt6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
        QLabel, QPushButton, QTabWidget, QTextEdit, QLineEdit, QListWidget,
        QListWidgetItem, QCheckBox, QSpinBox, QComboBox, QFileDialog,
        QSplitter, QGroupBox, QFrame, QMessageBox, QTableWidget, QTableWidgetItem,
        QHeaderView, QStyleFactory
    )
    PYQT6_AVAILABLE = True
except ImportError:
    PYQT6_AVAILABLE = False

from scanner_core import ScanItem, HistoryManager, AutoOpenHandler, QRDecoderEngine, is_valid_url, normalize_url
from screen_capture import ScreenSnipperOverlay

logger = logging.getLogger("QRScannerUI")


if PYQT6_AVAILABLE:
    class CameraThread(QThread):
        """Background thread for continuous webcam frame capture and QR decoding."""

        frame_processed = pyqtSignal(object, str, object)  # (qimage_frame, decoded_text, bbox)

        def __init__(self, camera_index: int = 0):
            super().__init__()
            self.camera_index = camera_index
            self.running = False
            self.decoder = QRDecoderEngine()

        def run(self):
            import cv2
            cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
            if not cap.isOpened():
                cap = cv2.VideoCapture(self.camera_index)

            self.running = True
            while self.running:
                ret, frame = cap.read()
                if not ret or frame is None:
                    time.sleep(0.03)
                    continue

                # Flip horizontally for natural mirror feel
                frame = cv2.flip(frame, 1)

                # Decode frame
                decoded_text, bbox = self.decoder.decode_frame(frame)

                # Draw bounding box on frame if detected
                if bbox is not None and decoded_text:
                    try:
                        import numpy as np
                        if isinstance(bbox, np.ndarray):
                            pts = bbox.astype(int)
                            cv2.polylines(frame, [pts], True, (0, 255, 0), 3)
                    except Exception:
                        pass

                # Convert OpenCV BGR frame to QImage
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                h, w, ch = rgb_frame.shape
                bytes_per_line = ch * w
                qimg = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)

                self.frame_processed.emit(qimg.copy(), decoded_text or "", bbox)
                time.sleep(0.03)  # ~30 FPS

            cap.release()

        def stop(self):
            self.running = False
            self.wait()


    class DragDropLabel(QLabel):
        """Label widget supporting drag and drop of image files."""

        file_dropped = pyqtSignal(str)

        def __init__(self, text: str = "", parent=None):
            super().__init__(text, parent)
            self.setAcceptDrops(True)
            self.setAlignment(Qt.AlignmentFlag.AlignCenter)

        def dragEnterEvent(self, event):
            if event.mimeData().hasUrls():
                event.acceptProposedAction()

        def dropEvent(self, event):
            urls = event.mimeData().urls()
            if urls:
                file_path = urls[0].toLocalFile()
                if file_path.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.webp', '.tiff')):
                    self.file_dropped.emit(file_path)


    class MainWindow(QMainWindow):
        """Main Window UI Application."""

        def __init__(self):
            super().__init__()
            self.setWindowTitle("Windows QR Code Scanner Pro - 自動開網頁版")
            self.resize(1050, 680)
            self.setMinimumSize(850, 550)

            # Core Services
            self.decoder_engine = QRDecoderEngine()
            self.auto_open_handler = AutoOpenHandler(debounce_seconds=5.0)
            self.history_manager = HistoryManager()
            self.camera_thread: Optional[CameraThread] = None
            self.auto_copy_clipboard = False

            # Setup Stylesheet
            self.apply_dark_theme()

            # Main Widget & Layout
            main_widget = QWidget()
            self.setCentralWidget(main_widget)
            main_layout = QVBoxLayout(main_widget)
            main_layout.setContentsMargins(15, 15, 15, 15)
            main_layout.setSpacing(12)

            # Header Bar
            header_layout = self.create_header_bar()
            main_layout.addLayout(header_layout)

            # Splitter: Left = Scan Tools, Right = Results & History
            splitter = QSplitter(Qt.Orientation.Horizontal)
            
            # Left Panel (Tabs)
            left_panel = self.create_left_tabs()
            splitter.addWidget(left_panel)

            # Right Panel (Latest Result & History)
            right_panel = self.create_right_panel()
            splitter.addWidget(right_panel)

            splitter.setSizes([600, 450])
            main_layout.addWidget(splitter, 1)

            # Refresh history UI
            self.refresh_history_ui()

        def apply_dark_theme(self):
            """Apply sleek modern dark theme styling."""
            dark_stylesheet = """
            QMainWindow, QWidget {
                background-color: #1a1c23;
                color: #e2e8f0;
                font-family: "Segoe UI", Microsoft JhengHei, PingFang TC, sans-serif;
                font-size: 13px;
            }
            QGroupBox {
                border: 1px solid #2d3748;
                border-radius: 8px;
                margin-top: 10px;
                font-weight: bold;
                color: #38bdf8;
                padding-top: 15px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QPushButton {
                background-color: #0284c7;
                color: #ffffff;
                border: none;
                padding: 8px 16px;
                border-radius: 6px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #0369a1;
            }
            QPushButton:pressed {
                background-color: #075985;
            }
            QPushButton:disabled {
                background-color: #334155;
                color: #64748b;
            }
            QPushButton#btn_accent {
                background-color: #10b981;
            }
            QPushButton#btn_accent:hover {
                background-color: #059669;
            }
            QPushButton#btn_danger {
                background-color: #ef4444;
            }
            QPushButton#btn_danger:hover {
                background-color: #dc2626;
            }
            QTabWidget::pane {
                border: 1px solid #2d3748;
                border-radius: 8px;
                background-color: #1e293b;
            }
            QTabBar::tab {
                background-color: #0f172a;
                color: #94a3b8;
                padding: 10px 18px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                font-weight: 600;
            }
            QTabBar::tab:selected {
                background-color: #1e293b;
                color: #38bdf8;
                border-bottom: 2px solid #38bdf8;
            }
            QLineEdit, QTextEdit, QComboBox, QSpinBox {
                background-color: #0f172a;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 6px 10px;
                color: #f8fafc;
            }
            QLineEdit:focus, QTextEdit:focus {
                border: 1px solid #38bdf8;
            }
            QTableWidget {
                background-color: #0f172a;
                border: 1px solid #334155;
                gridline-color: #1e293b;
                border-radius: 6px;
            }
            QHeaderView::section {
                background-color: #1e293b;
                color: #38bdf8;
                padding: 6px;
                border: none;
                font-weight: bold;
            }
            QCheckBox {
                color: #f1f5f9;
                spacing: 6px;
            }
            """
            self.setStyleSheet(dark_stylesheet)

        def create_header_bar(self) -> QHBoxLayout:
            layout = QHBoxLayout()
            
            title_label = QLabel("⚡ Windows QR Code Scanner Pro")
            title_font = QFont("Segoe UI", 16, QFont.Weight.Bold)
            title_label.setFont(title_font)
            title_label.setStyleSheet("color: #38bdf8;")

            subtitle_label = QLabel("自動開網頁 · 相機 · 螢幕截圖 · 剪貼簿")
            subtitle_label.setStyleSheet("color: #94a3b8; font-size: 12px; margin-left: 10px;")

            layout.addWidget(title_label)
            layout.addWidget(subtitle_label)
            layout.addStretch()

            # Global Auto-Open Toggle
            self.chk_auto_open = QCheckBox("🌐 自動開啟網頁 (Auto-Open Links)")
            self.chk_auto_open.setChecked(True)
            self.chk_auto_open.setStyleSheet("font-weight: bold; font-size: 13px; color: #10b981;")
            self.chk_auto_open.toggled.connect(self.on_auto_open_toggled)
            layout.addWidget(self.chk_auto_open)

            return layout

        def create_left_tabs(self) -> QTabWidget:
            tabs = QTabWidget()

            # Tab 1: Camera Live Scan
            tabs.addTab(self.create_camera_tab(), "📷 相機 Live 掃描")

            # Tab 2: Screen Snippet Scan
            tabs.addTab(self.create_screen_tab(), "🖥️ 螢幕區域截圖掃描")

            # Tab 3: Image File & Clipboard Scan
            tabs.addTab(self.create_file_tab(), "📁 圖片檔案 / 剪貼簿")

            # Tab 4: QR Code Generator
            tabs.addTab(self.create_generator_tab(), "✨ 產生 QR Code")

            return tabs

        def create_camera_tab(self) -> QWidget:
            widget = QWidget()
            layout = QVBoxLayout(widget)

            self.camera_view = QLabel("相機未開啟\n請點擊下方按鈕啟動相機")
            self.camera_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.camera_view.setStyleSheet("""
                background-color: #090d16;
                border: 2px dashed #334155;
                border-radius: 8px;
                color: #64748b;
                font-size: 14px;
            """)
            self.camera_view.setMinimumSize(400, 300)
            layout.addWidget(self.camera_view, 1)

            controls_layout = QHBoxLayout()

            self.combo_camera = QComboBox()
            self.combo_camera.addItems(["相機 0 (Camera 0)", "相機 1 (Camera 1)", "相機 2 (Camera 2)"])
            controls_layout.addWidget(self.combo_camera)

            self.btn_toggle_camera = QPushButton("▶ 啟動相機 (Start Camera)")
            self.btn_toggle_camera.setObjectName("btn_accent")
            self.btn_toggle_camera.clicked.connect(self.toggle_camera)
            controls_layout.addWidget(self.btn_toggle_camera)

            layout.addLayout(controls_layout)
            return widget

        def create_screen_tab(self) -> QWidget:
            widget = QWidget()
            layout = QVBoxLayout(widget)

            info_label = QLabel("直接擷取電腦螢幕上的 QR Code（支援網頁、文件、聊天軟體中的 QR Code）")
            info_label.setWordWrap(True)
            info_label.setStyleSheet("color: #94a3b8;")
            layout.addWidget(info_label)

            btn_snippet = QPushButton("✂ 圈選螢幕區域掃描 (Select Screen Region)")
            btn_snippet.setFixedHeight(50)
            btn_snippet.setStyleSheet("font-size: 15px; font-weight: bold; background-color: #0284c7;")
            btn_snippet.clicked.connect(self.start_screen_snippet)
            layout.addWidget(btn_snippet)

            btn_fullscreen = QPushButton("🖥 掃描整個螢幕 (Scan Full Screen)")
            btn_fullscreen.setFixedHeight(45)
            btn_fullscreen.clicked.connect(self.scan_full_screen)
            layout.addWidget(btn_fullscreen)

            self.screen_preview = QLabel("截圖預覽區域")
            self.screen_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.screen_preview.setStyleSheet("""
                background-color: #090d16;
                border: 1px solid #334155;
                border-radius: 8px;
                color: #64748b;
            """)
            layout.addWidget(self.screen_preview, 1)

            return widget

        def create_file_tab(self) -> QWidget:
            widget = QWidget()
            layout = QVBoxLayout(widget)

            # Drag & Drop Zone
            self.drop_label = DragDropLabel("拖曳圖片檔案至此處\n或點擊下方按鈕選取圖片\n(PNG, JPG, WEBP, BMP)")
            self.drop_label.setStyleSheet("""
                background-color: #090d16;
                border: 2px dashed #38bdf8;
                border-radius: 8px;
                color: #94a3b8;
                font-size: 14px;
                padding: 30px;
            """)
            self.drop_label.file_dropped.connect(self.scan_image_file)
            layout.addWidget(self.drop_label, 1)

            btn_layout = QHBoxLayout()

            btn_open_file = QPushButton("📁 選擇圖片檔案 (Open File)")
            btn_open_file.clicked.connect(self.browse_image_file)
            btn_layout.addWidget(btn_open_file)

            btn_clipboard = QPushButton("📋 從剪貼簿讀取 (Paste Clipboard)")
            btn_clipboard.setObjectName("btn_accent")
            btn_clipboard.clicked.connect(self.scan_clipboard)
            btn_layout.addWidget(btn_clipboard)

            layout.addLayout(btn_layout)
            return widget

        def create_generator_tab(self) -> QWidget:
            widget = QWidget()
            layout = QVBoxLayout(widget)

            lbl_input = QLabel("輸入要產生 QR Code 的文字或網址：")
            layout.addWidget(lbl_input)

            self.txt_gen_input = QLineEdit("https://www.google.com")
            layout.addWidget(self.txt_gen_input)

            btn_gen = QPushButton("✨ 產生 QR Code (Generate)")
            btn_gen.clicked.connect(self.generate_qr_code)
            layout.addWidget(btn_gen)

            self.lbl_gen_output = QLabel("產生結果預覽")
            self.lbl_gen_output.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.lbl_gen_output.setStyleSheet("background-color: #090d16; border: 1px solid #334155; border-radius: 8px;")
            layout.addWidget(self.lbl_gen_output, 1)

            btn_save = QPushButton("💾 儲存 QR Code 圖片")
            btn_save.clicked.connect(self.save_generated_qr)
            layout.addWidget(btn_save)

            return widget

        def create_right_panel(self) -> QWidget:
            panel = QWidget()
            layout = QVBoxLayout(panel)
            layout.setContentsMargins(5, 0, 0, 0)

            # Latest Result Card
            group_latest = QGroupBox("📌 最新掃描結果 (Latest Result)")
            latest_layout = QVBoxLayout(group_latest)

            self.lbl_url_badge = QLabel("🌐 網址 (URL)")
            self.lbl_url_badge.setStyleSheet("""
                background-color: #065f46; color: #34d399; font-weight: bold;
                padding: 3px 8px; border-radius: 4px; max-width: 100px;
            """)
            self.lbl_url_badge.hide()
            latest_layout.addWidget(self.lbl_url_badge)

            self.txt_result = QTextEdit()
            self.txt_result.setPlaceholderText("尚未掃描到任何 QR Code...")
            self.txt_result.setMaximumHeight(90)
            latest_layout.addWidget(self.txt_result)

            action_layout = QHBoxLayout()
            
            self.btn_open_url = QPushButton("🌐 開啟網頁 (Open Link)")
            self.btn_open_url.setObjectName("btn_accent")
            self.btn_open_url.clicked.connect(self.open_current_url)
            action_layout.addWidget(self.btn_open_url)

            self.btn_copy_text = QPushButton("📋 複製文字 (Copy)")
            self.btn_copy_text.clicked.connect(self.copy_current_text)
            action_layout.addWidget(self.btn_copy_text)

            self.btn_search_web = QPushButton("🔍 搜尋 (Search)")
            self.btn_search_web.clicked.connect(self.search_current_text)
            action_layout.addWidget(self.btn_search_web)

            latest_layout.addLayout(action_layout)
            layout.addWidget(group_latest)

            # Scan History Table
            group_history = QGroupBox("📜 歷史紀錄 (Scan History)")
            hist_layout = QVBoxLayout(group_history)

            self.table_history = QTableWidget(0, 3)
            self.table_history.setHorizontalHeaderLabels(["時間", "類型", "內容 / 網址"])
            self.table_history.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            self.table_history.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            self.table_history.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
            self.table_history.cellDoubleClicked.connect(self.on_history_double_click)
            hist_layout.addWidget(self.table_history)

            hist_btn_layout = QHBoxLayout()
            btn_clear_hist = QPushButton("🗑 清除歷史紀錄")
            btn_clear_hist.setObjectName("btn_danger")
            btn_clear_hist.clicked.connect(self.clear_history)
            hist_btn_layout.addWidget(btn_clear_hist)

            hist_layout.addLayout(hist_btn_layout)
            layout.addWidget(group_history, 1)

            return panel

        # --- Logic & Handlers ---

        def on_auto_open_toggled(self, checked: bool):
            self.auto_open_handler.enabled = checked

        def toggle_camera(self):
            if self.camera_thread and self.camera_thread.running:
                self.stop_camera()
            else:
                self.start_camera()

        def start_camera(self):
            cam_idx = self.combo_camera.currentIndex()
            self.camera_thread = CameraThread(camera_index=cam_idx)
            self.camera_thread.frame_processed.connect(self.on_camera_frame)
            self.camera_thread.start()
            self.btn_toggle_camera.setText("⏸ 停止相機 (Stop Camera)")
            self.btn_toggle_camera.setObjectName("btn_danger")
            self.apply_dark_theme()

        def stop_camera(self):
            if self.camera_thread:
                self.camera_thread.stop()
                self.camera_thread = None
            self.camera_view.setText("相機已關閉")
            self.btn_toggle_camera.setText("▶ 啟動相機 (Start Camera)")
            self.btn_toggle_camera.setObjectName("btn_accent")
            self.apply_dark_theme()

        def on_camera_frame(self, qimg: QImage, decoded_text: str, bbox):
            # Display camera preview frame
            pixmap = QPixmap.fromImage(qimg)
            self.camera_view.setPixmap(pixmap.scaled(
                self.camera_view.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            ))

            if decoded_text:
                self.process_scan_result(decoded_text, source="Webcam")

        def start_screen_snippet(self):
            self.hide()
            time.sleep(0.2)  # Short delay for window to hide
            self.overlay = ScreenSnipperOverlay()
            self.overlay.snippet_captured.connect(self.on_snippet_captured)
            self.overlay.start_capture()

        def on_snippet_captured(self, pixmap: QPixmap):
            self.show()
            self.screen_preview.setPixmap(pixmap.scaled(
                self.screen_preview.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            ))
            # Save temporary pixmap to file and decode
            temp_path = "temp_snippet.png"
            pixmap.save(temp_path, "PNG")
            decoded_text, _ = self.decoder_engine.decode_image_file(temp_path)
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    pass

            if decoded_text:
                self.process_scan_result(decoded_text, source="Screen Snippet")
            else:
                QMessageBox.information(self, "掃描結果", "所選區域中未找到有效的 QR Code。")

        def scan_full_screen(self):
            screen = QApplication.primaryScreen()
            if screen:
                pixmap = screen.grabWindow(0)
                temp_path = "temp_fullscreen.png"
                pixmap.save(temp_path, "PNG")
                decoded_text, _ = self.decoder_engine.decode_image_file(temp_path)
                if os.path.exists(temp_path):
                    try:
                        os.remove(temp_path)
                    except Exception:
                        pass
                
                if decoded_text:
                    self.process_scan_result(decoded_text, source="Full Screen")
                else:
                    QMessageBox.information(self, "掃描結果", "全螢幕中未找到有效的 QR Code。")

        def browse_image_file(self):
            file_path, _ = QFileDialog.getOpenFileName(
                self, "選擇 QR Code 圖片", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
            )
            if file_path:
                self.scan_image_file(file_path)

        def scan_image_file(self, file_path: str):
            pix = QPixmap(file_path)
            if not pix.isNull():
                self.drop_label.setPixmap(pix.scaled(
                    self.drop_label.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                ))
            decoded_text, _ = self.decoder_engine.decode_image_file(file_path)
            if decoded_text:
                self.process_scan_result(decoded_text, source="Image File")
            else:
                QMessageBox.information(self, "掃描結果", "圖片中未找到有效的 QR Code。")

        def scan_clipboard(self):
            clipboard = QApplication.clipboard()
            pixmap = clipboard.pixmap()
            if not pixmap.isNull():
                temp_path = "temp_clipboard.png"
                pixmap.save(temp_path, "PNG")
                decoded_text, _ = self.decoder_engine.decode_image_file(temp_path)
                if os.path.exists(temp_path):
                    try:
                        os.remove(temp_path)
                    except Exception:
                        pass
                
                if decoded_text:
                    self.process_scan_result(decoded_text, source="Clipboard")
                    return
            
            # Check text clipboard in case user copied image path
            text = clipboard.text()
            if text and os.path.exists(text):
                self.scan_image_file(text)
                return

            QMessageBox.warning(self, "剪貼簿讀取", "剪貼簿中未找到有效的圖片或 QR Code。")

        def process_scan_result(self, content: str, source: str = "Webcam"):
            """Core handler for new scan detection."""
            item = ScanItem(content=content, source=source)
            
            # Update UI Result display
            self.txt_result.setPlainText(content)
            if item.is_url:
                self.lbl_url_badge.show()
                self.btn_open_url.setEnabled(True)
            else:
                self.lbl_url_badge.hide()

            # Auto Copy if configured
            if self.auto_copy_clipboard:
                QApplication.clipboard().setText(content)

            # Auto Open URL if enabled
            if item.is_url and self.auto_open_handler.should_open(item.normalized_url):
                self.auto_open_handler.open_url(item.normalized_url)

            # Add to History & refresh
            self.history_manager.add_item(item)
            self.refresh_history_ui()

        def refresh_history_ui(self):
            self.table_history.setRowCount(0)
            items = self.history_manager.items
            for row, item in enumerate(items):
                self.table_history.insertRow(row)
                self.table_history.setItem(row, 0, QTableWidgetItem(item.timestamp))
                
                type_str = "🌐 網頁 URL" if item.is_url else "📝 一般文字"
                self.table_history.setItem(row, 1, QTableWidgetItem(type_str))
                self.table_history.setItem(row, 2, QTableWidgetItem(item.content))

        def on_history_double_click(self, row: int, col: int):
            item_text = self.table_history.item(row, 2).text()
            if item_text:
                self.txt_result.setPlainText(item_text)
                if is_valid_url(item_text):
                    QDesktopServices.openUrl(QUrl(normalize_url(item_text)))

        def open_current_url(self):
            text = self.txt_result.toPlainText().strip()
            if text and is_valid_url(text):
                webbrowser.open(normalize_url(text))

        def copy_current_text(self):
            text = self.txt_result.toPlainText().strip()
            if text:
                QApplication.clipboard().setText(text)
                QMessageBox.information(self, "複製成功", "已將內容複製到剪貼簿。")

        def search_current_text(self):
            text = self.txt_result.toPlainText().strip()
            if text:
                url = f"https://www.google.com/search?q={urllib.parse.quote(text)}"
                webbrowser.open(url)

        def clear_history(self):
            reply = QMessageBox.question(self, "確認清除", "確定要清除所有歷史紀錄嗎？",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.history_manager.clear()
                self.refresh_history_ui()

        def generate_qr_code(self):
            text = self.txt_gen_input.text().strip()
            if not text:
                return

            try:
                import qrcode
                qr = qrcode.QRCode(
                    version=1,
                    error_correction=qrcode.constants.ERROR_CORRECT_L,
                    box_size=10,
                    border=4,
                )
                qr.add_data(text)
                qr.make(fit=True)
                img = qr.make_image(fill_color="black", back_color="white")
                
                temp_path = "temp_generated_qr.png"
                img.save(temp_path)

                pix = QPixmap(temp_path)
                self.lbl_gen_output.setPixmap(pix.scaled(
                    250, 250,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                ))
            except Exception as e:
                logger.error(f"Error generating QR code: {e}")

        def save_generated_qr(self):
            file_path, _ = QFileDialog.getSaveFileName(self, "儲存 QR Code 圖片", "qrcode.png", "PNG Images (*.png)")
            if file_path and os.path.exists("temp_generated_qr.png"):
                import shutil
                shutil.copy("temp_generated_qr.png", file_path)
                QMessageBox.information(self, "儲存成功", f"QR Code 已儲存至：\n{file_path}")

        def closeEvent(self, event):
            self.stop_camera()
            event.accept()
else:
    class MainWindow:
        pass
