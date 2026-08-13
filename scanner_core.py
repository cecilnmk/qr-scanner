"""
Core Engine for Windows QR Code Scanner Application.
Handles QR code detection, URL parsing, auto-open link handling, and scan history.
"""

import os
import re
import sys
import time
import json
import logging
import urllib.parse
import webbrowser
from datetime import datetime
from typing import Optional, List, Dict, Tuple, Any

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("QRScannerCore")

# Standard URL Regex Pattern
URL_REGEX = re.compile(
    r'^(?:http|ftp)s?://'  # http:// or https:// or ftp:// or ftps://
    r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+(?:[A-Z]{2,6}\.?|[A-Z0-9-]{2,}\.?)|'  # domain...
    r'localhost|'  # localhost...
    r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
    r'(?::\d+)?'  # optional port
    r'(?:/?|[/?]\S+)$', re.IGNORECASE
)

# Loose URL pattern for strings like www.google.com or example.com/page
LOOSE_URL_REGEX = re.compile(
    r'^(?:https?://)?'
    r'(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,6}'
    r'(?::\d+)?(?:/[^\s]*)?$', re.IGNORECASE
)


def is_valid_url(text: str) -> bool:
    """Check if the text is a valid web URL."""
    if not text or not isinstance(text, str):
        return False
    text = text.strip()
    if URL_REGEX.match(text):
        return True
    if LOOSE_URL_REGEX.match(text) and ("." in text) and not text.startswith("http"):
        # Check if adding http:// makes it valid
        return URL_REGEX.match("http://" + text) is not None
    return False


def normalize_url(text: str) -> str:
    """Ensure URL has http:// or https:// prefix."""
    text = text.strip()
    if not text.startswith(("http://", "https://", "ftp://", "ftps://")):
        return "https://" + text
    return text


class ScanItem:
    """Data class representing a scanned QR code result."""

    def __init__(self, content: str, source: str = "Webcam", is_url: bool = False, timestamp: Optional[str] = None):
        self.content = content
        self.source = source
        self.is_url = is_url or is_valid_url(content)
        self.normalized_url = normalize_url(content) if self.is_url else content
        self.timestamp = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "source": self.source,
            "is_url": self.is_url,
            "normalized_url": self.normalized_url,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScanItem":
        return cls(
            content=data.get("content", ""),
            source=data.get("source", "Unknown"),
            is_url=data.get("is_url", False),
            timestamp=data.get("timestamp"),
        )


class HistoryManager:
    """Manages scan history storage and retrieval."""

    def __init__(self, file_path: str = "scan_history.json"):
        self.file_path = file_path
        self.items: List[ScanItem] = []
        self.load_history()

    def load_history(self) -> List[ScanItem]:
        """Load history from JSON file."""
        if os.path.exists(self.file_path):
            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.items = [ScanItem.from_dict(d) for d in data]
            except Exception as e:
                logger.error(f"Failed to load scan history: {e}")
                self.items = []
        return self.items

    def save_history(self):
        """Save history to JSON file."""
        try:
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump([item.to_dict() for item in self.items], f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Failed to save scan history: {e}")

    def add_item(self, item: ScanItem):
        """Add a scan item to history."""
        # Avoid duplicate consecutive entries if scanned within 2 seconds
        if self.items:
            last = self.items[0]
            if last.content == item.content and last.source == item.source:
                return
        self.items.insert(0, item)  # Latest first
        # Limit history to 1000 items
        if len(self.items) > 1000:
            self.items = self.items[:1000]
        self.save_history()

    def clear(self):
        """Clear all history."""
        self.items = []
        self.save_history()


class AutoOpenHandler:
    """Handles automatic opening of web links with debounce protection."""

    def __init__(self, debounce_seconds: float = 5.0):
        self.enabled = True
        self.debounce_seconds = debounce_seconds
        self.last_opened_url: Optional[str] = None
        self.last_opened_time: float = 0.0

    def should_open(self, url: str) -> bool:
        """Determine if a URL should be automatically opened."""
        if not self.enabled or not is_valid_url(url):
            return False
        
        norm_url = normalize_url(url)
        now = time.time()
        
        # Debounce logic: don't reopen the same URL within debounce_seconds
        if norm_url == self.last_opened_url and (now - self.last_opened_time) < self.debounce_seconds:
            logger.info(f"Debounced auto-open for: {norm_url}")
            return False
        
        return True

    def open_url(self, url: str) -> bool:
        """Open the URL in the default browser."""
        if not is_valid_url(url):
            return False
        
        norm_url = normalize_url(url)
        try:
            logger.info(f"Opening URL in browser: {norm_url}")
            webbrowser.open(norm_url)
            self.last_opened_url = norm_url
            self.last_opened_time = time.time()
            return True
        except Exception as e:
            logger.error(f"Failed to open URL {norm_url}: {e}")
            return False


class QRDecoderEngine:
    """Decodes QR codes using multiple backend decoders (zxing-cpp, OpenCV, etc.)."""

    def __init__(self):
        self._opencv_detector = None
        self._init_decoders()

    def _init_decoders(self):
        try:
            import cv2
            self._opencv_detector = cv2.QRCodeDetector()
            logger.info("OpenCV QRCodeDetector initialized successfully.")
        except Exception as e:
            logger.warning(f"OpenCV unavailable: {e}")

    def decode_image_file(self, file_path: str) -> Tuple[Optional[str], Optional[Any]]:
        """Decode QR code from an image file path."""
        if not os.path.exists(file_path):
            return None, None

        # Try zxingcpp first if available
        try:
            import zxingcpp
            from PIL import Image
            img = Image.open(file_path)
            results = zxingcpp.read_barcodes(img)
            for res in results:
                if res.text:
                    return res.text, None
        except Exception:
            pass

        # Try OpenCV next
        try:
            import cv2
            img = cv2.imread(file_path)
            if img is not None:
                return self.decode_frame(img)
        except Exception as e:
            logger.error(f"Error decoding image file with OpenCV: {e}")

        # Try PIL + pyzbar
        try:
            from PIL import Image
            from pyzbar.pyzbar import decode
            img = Image.open(file_path)
            decoded = decode(img)
            for obj in decoded:
                if obj.data:
                    return obj.data.decode("utf-8", errors="replace"), None
        except Exception:
            pass

        return None, None

    def decode_frame(self, frame_bgr) -> Tuple[Optional[str], Optional[Any]]:
        """
        Decode QR code from a BGR numpy array frame (OpenCV format).
        Returns tuple of (decoded_text, points_or_bbox).
        """
        if frame_bgr is None:
            return None, None

        # 1. Try zxing-cpp if available (fastest & most accurate)
        try:
            import zxingcpp
            # zxingcpp supports numpy arrays directly
            results = zxingcpp.read_barcodes(frame_bgr)
            for res in results:
                if res.text:
                    pts = None
                    if hasattr(res, 'position'):
                        pos = res.position
                        pts = [(pos.top_left.x, pos.top_left.y),
                               (pos.top_right.x, pos.top_right.y),
                               (pos.bottom_right.x, pos.bottom_right.y),
                               (pos.bottom_left.x, pos.bottom_left.y)]
                    return res.text, pts
        except Exception:
            pass

        # 2. Try OpenCV QRCodeDetector
        try:
            import cv2
            if self._opencv_detector is None:
                self._opencv_detector = cv2.QRCodeDetector()
            
            data, bbox, _ = self._opencv_detector.detectAndDecode(frame_bgr)
            if data:
                return data, bbox
        except Exception:
            pass

        # 3. Try pyzbar if available
        try:
            from pyzbar.pyzbar import decode
            decoded = decode(frame_bgr)
            for obj in decoded:
                if obj.data:
                    return obj.data.decode("utf-8", errors="replace"), obj.rect
        except Exception:
            pass

        return None, None
