"""
Automated Unit and Integration Test Suite for Windows QR Code Scanner Application.
"""

import os
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

# Ensure app root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scanner_core import (
    is_valid_url,
    normalize_url,
    ScanItem,
    HistoryManager,
    AutoOpenHandler,
    QRDecoderEngine,
)


class TestURLUtils(unittest.TestCase):
    """Test URL detection and normalization rules."""

    def test_is_valid_url(self):
        # Valid URLs
        self.assertTrue(is_valid_url("https://www.google.com"))
        self.assertTrue(is_valid_url("http://github.com/user/repo"))
        self.assertTrue(is_valid_url("http://localhost:8080/test"))
        self.assertTrue(is_valid_url("https://sub.domain.co.uk/path?arg=1#top"))
        self.assertTrue(is_valid_url("www.wikipedia.org"))

        # Invalid URLs
        self.assertFalse(is_valid_url("Just plain text string"))
        self.assertFalse(is_valid_url("Hello World 123"))
        self.assertFalse(is_valid_url("12345"))
        self.assertFalse(is_valid_url(""))
        self.assertFalse(is_valid_url(None))

    def test_normalize_url(self):
        self.assertEqual(normalize_url("www.google.com"), "https://www.google.com")
        self.assertEqual(normalize_url("https://github.com"), "https://github.com")
        self.assertEqual(normalize_url("http://example.org"), "http://example.org")


class TestScanItemAndHistory(unittest.TestCase):
    """Test scan items data structure and history manager persistence."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.history_file = os.path.join(self.temp_dir.name, "test_history.json")
        self.history_manager = HistoryManager(file_path=self.history_file)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_scan_item_creation(self):
        item = ScanItem(content="https://www.openai.com", source="Webcam")
        self.assertTrue(item.is_url)
        self.assertEqual(item.normalized_url, "https://www.openai.com")
        self.assertEqual(item.source, "Webcam")

        dict_repr = item.to_dict()
        restored = ScanItem.from_dict(dict_repr)
        self.assertEqual(restored.content, item.content)
        self.assertEqual(restored.is_url, item.is_url)

    def test_history_persistence(self):
        item1 = ScanItem(content="https://www.python.org", source="File")
        item2 = ScanItem(content="Hello World Text", source="Screen")

        self.history_manager.add_item(item1)
        self.history_manager.add_item(item2)

        self.assertEqual(len(self.history_manager.items), 2)
        self.assertEqual(self.history_manager.items[0].content, "Hello World Text")  # Latest first

        # Reload from disk
        new_manager = HistoryManager(file_path=self.history_file)
        self.assertEqual(len(new_manager.items), 2)
        self.assertEqual(new_manager.items[1].content, "https://www.python.org")

    def test_history_clear(self):
        self.history_manager.add_item(ScanItem(content="Test", source="Test"))
        self.history_manager.clear()
        self.assertEqual(len(self.history_manager.items), 0)


class TestAutoOpenHandler(unittest.TestCase):
    """Test automatic browser launcher and debounce logic."""

    def setUp(self):
        self.handler = AutoOpenHandler(debounce_seconds=2.0)

    @patch("webbrowser.open")
    def test_auto_open_valid_url(self, mock_webbrowser):
        url = "https://www.python.org"
        self.assertTrue(self.handler.should_open(url))
        
        opened = self.handler.open_url(url)
        self.assertTrue(opened)
        mock_webbrowser.assert_called_once_with("https://www.python.org")

    @patch("webbrowser.open")
    def test_auto_open_debounce(self, mock_webbrowser):
        url = "https://www.google.com"
        
        # First call -> Should open
        self.assertTrue(self.handler.should_open(url))
        self.handler.open_url(url)

        # Immediate second call -> Should debounce (return False)
        self.assertFalse(self.handler.should_open(url))

    def test_auto_open_non_url(self):
        text = "Random non-URL barcode text"
        self.assertFalse(self.handler.should_open(text))
        self.assertFalse(self.handler.open_url(text))


class TestQRDecoderEngine(unittest.TestCase):
    """Integration test generating synthetic QR code images and decoding them."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.decoder = QRDecoderEngine()

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_qr_image(self, data: str, filename: str) -> str:
        import qrcode
        qr = qrcode.QRCode(version=1, box_size=10, border=4)
        qr.add_data(data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        file_path = os.path.join(self.temp_dir.name, filename)
        img.save(file_path)
        return file_path

    def test_decode_synthetic_url_qr(self):
        test_url = "https://www.antigravity.ai/test-qr-code"
        img_path = self.create_qr_image(test_url, "test_url.png")

        decoded_text, _ = self.decoder.decode_image_file(img_path)
        self.assertIsNotNone(decoded_text, "Failed to decode synthetic QR code image.")
        self.assertEqual(decoded_text.strip(), test_url)
        self.assertTrue(is_valid_url(decoded_text))

    def test_decode_synthetic_text_qr(self):
        test_text = "Windows QR Code Scanner Test 123456"
        img_path = self.create_qr_image(test_text, "test_text.png")

        decoded_text, _ = self.decoder.decode_image_file(img_path)
        self.assertIsNotNone(decoded_text)
        self.assertEqual(decoded_text.strip(), test_text)
        self.assertFalse(is_valid_url(decoded_text))


if __name__ == "__main__":
    unittest.main()
