"""
Main entry point for Windows QR Code Scanner Application.
"""

import sys
import os

# Ensure current working directory is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def main():
    try:
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import Qt
        from ui_main_window import MainWindow

        # Enable High DPI scaling
        app = QApplication(sys.argv)
        app.setApplicationName("Windows QR Code Scanner Pro")
        app.setOrganizationName("Antigravity")

        window = MainWindow()
        window.show()

        sys.exit(app.exec())
    except ImportError as e:
        print(f"[Error] Required packages are missing: {e}")
        print("Please run: pip install -r requirements.txt")
        sys.exit(1)
    except Exception as e:
        print(f"[Fatal Error] Application crashed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
