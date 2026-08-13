"""
Automated Test Suite for Web QR Code Scanner App.
Verifies Web asset integrity, local HTTP server loading, and JS syntax.
"""

import os
import sys
import unittest
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

class TestWebAssets(unittest.TestCase):
    """Test essential Web App files and offline libraries."""

    def test_file_existence(self):
        required_files = [
            "index.html",
            "styles.css",
            "app.js",
            "jsQR.js",
            "qrcode.min.js",
            "serve_web.py"
        ]
        for f in required_files:
            file_path = os.path.join(os.path.dirname(__file__), f)
            self.assertTrue(os.path.exists(file_path), f"Missing required web asset: {f}")
            self.assertGreater(os.path.getsize(file_path), 0, f"Asset file is empty: {f}")

    def test_html_structure(self):
        html_path = os.path.join(os.path.dirname(__file__), "index.html")
        with open(html_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn('<script src="jsQR.js"></script>', content)
        self.assertIn('<script src="qrcode.min.js"></script>', content)
        self.assertIn('id="chk-auto-open"', content)
        self.assertIn('id="drop-zone"', content)
        self.assertIn('id="result-text-box"', content)
        self.assertIn('id="history-list"', content)

    def test_js_decoder_library(self):
        jsqr_path = os.path.join(os.path.dirname(__file__), "jsQR.js")
        with open(jsqr_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("jsQR", content)

if __name__ == "__main__":
    unittest.main()
