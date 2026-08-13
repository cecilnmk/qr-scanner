"""
Screen Capture & Snippet Tool for QR Code Scanning.
Allows selecting a region of the monitor to scan for QR codes.
"""

import sys
import logging
from typing import Optional, Callable
try:
    from PyQt6.QtCore import Qt, QRect, QPoint, pyqtSignal
    from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QPixmap, QScreen
    from PyQt6.QtWidgets import QWidget, QApplication
    PYQT6_AVAILABLE = True
except ImportError:
    PYQT6_AVAILABLE = False

logger = logging.getLogger("ScreenCapture")


if PYQT6_AVAILABLE:
    class ScreenSnipperOverlay(QWidget):
        """Full screen translucent overlay for selecting a rectangular region."""

        snippet_captured = pyqtSignal(QPixmap)

        def __init__(self, parent=None):
            super().__init__(parent)
            self.setWindowFlags(
                Qt.WindowType.FramelessWindowHint |
                Qt.WindowType.WindowStaysOnTopHint |
                Qt.WindowType.Tool
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setCursor(Qt.CursorShape.CrossCursor)
            
            self.begin_point = QPoint()
            self.end_point = QPoint()
            self.is_selecting = False
            self.screen_pixmap: Optional[QPixmap] = None

        def start_capture(self):
            """Grab the entire screen and display overlay."""
            screen = QApplication.primaryScreen()
            if screen:
                self.screen_pixmap = screen.grabWindow(0)
                self.setGeometry(screen.geometry())
                self.showFullScreen()
                self.activateWindow()

        def mousePressEvent(self, event):
            if event.button() == Qt.MouseButton.LeftButton:
                self.begin_point = event.pos()
                self.end_point = event.pos()
                self.is_selecting = True
                self.update()

        def mouseMoveEvent(self, event):
            if self.is_selecting:
                self.end_point = event.pos()
                self.update()

        def mouseReleaseEvent(self, event):
            if event.button() == Qt.MouseButton.LeftButton and self.is_selecting:
                self.is_selecting = False
                self.end_point = event.pos()
                self.close()

                rect = QRect(self.begin_point, self.end_point).normalized()
                if rect.width() > 10 and rect.height() > 10 and self.screen_pixmap:
                    # Crop selected region from grabbed screen pixmap
                    cropped = self.screen_pixmap.copy(rect)
                    self.snippet_captured.emit(cropped)

        def keyPressEvent(self, event):
            if event.key() == Qt.Key.Key_Escape:
                self.is_selecting = False
                self.close()

        def paintEvent(self, event):
            painter = QPainter(self)
            
            # Draw semi-transparent background
            overlay_color = QColor(0, 0, 0, 120)
            painter.fillRect(self.rect(), overlay_color)

            if self.is_selecting:
                rect = QRect(self.begin_point, self.end_point).normalized()
                
                # Clear selected rectangle area (draw original screen pixmap inside rect)
                if self.screen_pixmap:
                    painter.drawPixmap(rect, self.screen_pixmap, rect)

                # Draw bounding box outline
                pen = QPen(QColor(0, 210, 255), 2, Qt.PenStyle.SolidLine)
                painter.setPen(pen)
                painter.drawRect(rect)

                # Draw selection dimensions text
                dim_text = f"{rect.width()} x {rect.height()} px"
                painter.setPen(QColor(255, 255, 255))
                painter.drawText(rect.left() + 5, max(rect.top() - 8, 20), dim_text)
else:
    class ScreenSnipperOverlay:
        pass
