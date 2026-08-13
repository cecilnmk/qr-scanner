"""
Verification script for PyQt6 MainWindow UI.
"""

import sys
import os
import qrcode
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer

from ui_main_window import MainWindow

def verify_app():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()

    # Generate a test QR image file
    test_url = "https://www.wikipedia.org"
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(test_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    temp_img_path = "temp_verification_qr.png"
    img.save(temp_img_path)

    # Test scanning image file via UI
    print("Testing UI image scanning...")
    window.scan_image_file(temp_img_path)

    # Verify result populated in UI
    result_text = window.txt_result.toPlainText().strip()
    assert result_text == test_url, f"Expected {test_url}, got {result_text}"
    assert window.lbl_url_badge.isVisible(), "URL badge should be visible for URL QR codes"
    print("UI Verification Passed: Result text and URL badge correct!")

    # Cleanup temp file
    if os.path.exists(temp_img_path):
        os.remove(temp_img_path)

    # Close window after 1 second
    QTimer.singleShot(1000, app.quit)
    app.exec()

if __name__ == "__main__":
    verify_app()
    print("ALL GUI VERIFICATION TESTS PASSED 100%!")
