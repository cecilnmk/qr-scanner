/**
 * Web QR Code Scanner Pro - Client-side Application Logic
 * Supports Drag & Drop, Clipboard Paste (Cmd+V / Ctrl+V), Camera, and Auto-Open Links.
 */

document.addEventListener('DOMContentLoaded', () => {
  // DOM Elements
  const chkAutoOpen = document.getElementById('chk-auto-open');
  const tabBtnFile = document.getElementById('tab-btn-file');
  const tabBtnCamera = document.getElementById('tab-btn-camera');
  const tabBtnGen = document.getElementById('tab-btn-gen');
  const tabFile = document.getElementById('tab-file');
  const tabCamera = document.getElementById('tab-camera');
  const tabGen = document.getElementById('tab-gen');

  const dropZone = document.getElementById('drop-zone');
  const btnSelectFile = document.getElementById('btn-select-file');
  const fileInput = document.getElementById('file-input');

  const webcamVideo = document.getElementById('webcam-video');
  const btnToggleCam = document.getElementById('btn-toggle-cam');
  const cameraSelect = document.getElementById('camera-select');

  const resultTextBox = document.getElementById('result-text-box');
  const urlBadge = document.getElementById('url-badge');
  const btnOpenUrl = document.getElementById('btn-open-url');
  const btnCopyText = document.getElementById('btn-copy-text');
  const btnSearchGoogle = document.getElementById('btn-search-google');
  const toastBanner = document.getElementById('toast-banner');
  const historyList = document.getElementById('history-list');
  const btnClearHistory = document.getElementById('btn-clear-history');

  const genInput = document.getElementById('gen-input');
  const btnGenerate = document.getElementById('btn-generate');
  const qrGenOutput = document.getElementById('qr-gen-output');
  const btnDownloadQr = document.getElementById('btn-download-qr');

  // App State
  let lastScannedText = '';
  let lastOpenedUrl = '';
  let lastOpenedTime = 0;
  let cameraStream = null;
  let isCameraScanning = false;

  // Offscreen Canvas for QR decoding
  const offscreenCanvas = document.createElement('canvas');
  const canvasCtx = offscreenCanvas.getContext('2d', { willReadFrequently: true });

  // --- URL Detection Helpers ---
  function isUrl(str) {
    if (!str || typeof str !== 'string') return false;
    const trimmed = str.trim();
    const urlPattern = /^(?:http|ftp)s?:\/\/(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+(?:[A-Z]{2,6}\.?|[A-Z0-9-]{2,}\.?)|localhost|\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})(?::\d+)?(?:\/?|[/?]\S+)$/i;
    const loosePattern = /^(?:https?:\/\/)?(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,6}(?::\d+)?(?:\/[^\s]*)?$/i;
    return urlPattern.test(trimmed) || (loosePattern.test(trimmed) && trimmed.includes('.'));
  }

  function normalizeUrl(str) {
    const trimmed = str.trim();
    if (!/^https?:\/\//i.test(trimmed)) {
      return 'https://' + trimmed;
    }
    return trimmed;
  }

  // --- Tab Switcher ---
  function switchTab(activeBtn, activeTab) {
    [tabBtnFile, tabBtnCamera, tabBtnGen].forEach(btn => btn.classList.remove('active'));
    [tabFile, tabCamera, tabGen].forEach(tab => tab.classList.remove('active'));
    activeBtn.classList.add('active');
    activeTab.classList.add('active');

    if (activeTab !== tabCamera && isCameraScanning) {
      stopCamera();
    }
  }

  tabBtnFile.addEventListener('click', () => switchTab(tabBtnFile, tabFile));
  tabBtnCamera.addEventListener('click', () => switchTab(tabBtnCamera, tabCamera));
  tabBtnGen.addEventListener('click', () => switchTab(tabBtnGen, tabGen));

  // --- Image Decoding via jsQR ---
  function decodeImage(imageElement) {
    offscreenCanvas.width = imageElement.naturalWidth || imageElement.width;
    offscreenCanvas.height = imageElement.naturalHeight || imageElement.height;
    canvasCtx.drawImage(imageElement, 0, 0, offscreenCanvas.width, offscreenCanvas.height);

    const imageData = canvasCtx.getImageData(0, 0, offscreenCanvas.width, offscreenCanvas.height);
    if (typeof jsQR !== 'undefined') {
      const code = jsQR(imageData.data, imageData.width, imageData.height);
      if (code && code.data) {
        return code.data;
      }
    }
    return null;
  }

  function handleImageFile(file) {
    if (!file || !file.type.startsWith('image/')) return;
    const reader = new FileReader();
    reader.onload = (e) => {
      const img = new Image();
      img.onload = () => {
        const decodedText = decodeImage(img);
        if (decodedText) {
          processScanResult(decodedText, '圖片檔案');
        } else {
          alert('圖片中未找到有效的 QR Code！');
        }
      };
      img.src = e.target.result;
    };
    reader.readAsDataURL(file);
  }

  // --- Drag and Drop Handlers ---
  dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('dragover');
  });

  dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('dragover');
  });

  dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragover');
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleImageFile(e.dataTransfer.files[0]);
    }
  });

  dropZone.addEventListener('click', () => fileInput.click());
  btnSelectFile.addEventListener('click', (e) => {
    e.stopPropagation();
    fileInput.click();
  });

  fileInput.addEventListener('change', (e) => {
    if (e.target.files && e.target.files[0]) {
      handleImageFile(e.target.files[0]);
    }
  });

  // --- Global Clipboard Paste (Cmd+V / Ctrl+V) ---
  document.addEventListener('paste', (e) => {
    const items = (e.clipboardData || e.originalEvent.clipboardData).items;
    for (let item of items) {
      if (item.type.indexOf('image') === 0) {
        const blob = item.getAsFile();
        handleImageFile(blob);
        break;
      }
    }
  });

  // --- Camera Scanner ---
  async function startCamera() {
    try {
      cameraStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
      webcamVideo.srcObject = cameraStream;
      webcamVideo.setAttribute('playsinline', true);
      webcamVideo.play();
      isCameraScanning = true;
      btnToggleCam.textContent = '⏸ 停止鏡頭';
      btnToggleCam.classList.remove('btn-primary');
      btnToggleCam.classList.add('btn-danger');

      requestAnimationFrame(scanCameraFrame);
    } catch (err) {
      console.error('Camera access error:', err);
      alert('無法開啟攝影機，請確認權限設定。');
    }
  }

  function stopCamera() {
    if (cameraStream) {
      cameraStream.getTracks().forEach(track => track.stop());
      cameraStream = null;
    }
    isCameraScanning = false;
    btnToggleCam.textContent = '▶ 啟動鏡頭 (Start Camera)';
    btnToggleCam.classList.add('btn-primary');
    btnToggleCam.classList.remove('btn-danger');
  }

  btnToggleCam.addEventListener('click', () => {
    if (isCameraScanning) {
      stopCamera();
    } else {
      startCamera();
    }
  });

  function scanCameraFrame() {
    if (!isCameraScanning) return;

    if (webcamVideo.readyState === webcamVideo.HAVE_ENOUGH_DATA) {
      offscreenCanvas.width = webcamVideo.videoWidth;
      offscreenCanvas.height = webcamVideo.videoHeight;
      canvasCtx.drawImage(webcamVideo, 0, 0, offscreenCanvas.width, offscreenCanvas.height);
      const imageData = canvasCtx.getImageData(0, 0, offscreenCanvas.width, offscreenCanvas.height);

      if (typeof jsQR !== 'undefined') {
        const code = jsQR(imageData.data, imageData.width, imageData.height);
        if (code && code.data) {
          processScanResult(code.data, '即時鏡頭');
        }
      }
    }
    setTimeout(() => requestAnimationFrame(scanCameraFrame), 100);
  }

  // --- Result Handler & Auto-Open ---
  function processScanResult(content, source = 'Web') {
    lastScannedText = content;
    const isWebUrl = isUrl(content);

    // Update Result Text Box
    resultTextBox.innerHTML = `<strong>${content}</strong>`;
    btnCopyText.disabled = false;
    btnSearchGoogle.disabled = false;

    if (isWebUrl) {
      urlBadge.style.display = 'inline-block';
      btnOpenUrl.disabled = false;
      const targetUrl = normalizeUrl(content);

      // Auto-Open logic with 5s debounce
      if (chkAutoOpen.checked) {
        const now = Date.now();
        if (targetUrl !== lastOpenedUrl || (now - lastOpenedTime) > 5000) {
          lastOpenedUrl = targetUrl;
          lastOpenedTime = now;
          
          showToast(`🌐 已為您自動開啟網頁：${targetUrl}`);
          window.open(targetUrl, '_blank');
        }
      }
    } else {
      urlBadge.style.display = 'none';
      btnOpenUrl.disabled = true;
    }

    // Save to History
    saveHistoryItem({
      content,
      isUrl: isWebUrl,
      source,
      timestamp: new Date().toLocaleString()
    });
  }

  function showToast(message) {
    toastBanner.querySelector('span').textContent = message;
    toastBanner.style.display = 'flex';
    setTimeout(() => {
      toastBanner.style.display = 'none';
    }, 4000);
  }

  btnOpenUrl.addEventListener('click', () => {
    if (lastScannedText && isUrl(lastScannedText)) {
      window.open(normalizeUrl(lastScannedText), '_blank');
    }
  });

  btnCopyText.addEventListener('click', () => {
    if (lastScannedText) {
      navigator.clipboard.writeText(lastScannedText);
      alert('已將內容複製到剪貼簿！');
    }
  });

  btnSearchGoogle.addEventListener('click', () => {
    if (lastScannedText) {
      window.open(`https://www.google.com/search?q=${encodeURIComponent(lastScannedText)}`, '_blank');
    }
  });

  // --- History Manager ---
  function getHistory() {
    return JSON.parse(localStorage.getItem('qr_scan_history') || '[]');
  }

  function saveHistoryItem(item) {
    let list = getHistory();
    // Avoid duplicate consecutive entries
    if (list.length > 0 && list[0].content === item.content) return;
    list.unshift(item);
    if (list.length > 100) list = list.slice(0, 100);
    localStorage.setItem('qr_scan_history', JSON.stringify(list));
    renderHistory();
  }

  function renderHistory() {
    const list = getHistory();
    if (list.length === 0) {
      historyList.innerHTML = '<div style="color: var(--text-muted); text-align: center; padding: 20px;">尚無歷史紀錄</div>';
      return;
    }

    historyList.innerHTML = list.map((item, idx) => `
      <div class="history-item" data-idx="${idx}">
        <div class="history-meta">
          <span>${item.source} · ${item.timestamp}</span>
          <span style="color: ${item.isUrl ? '#34d399' : '#94a3b8'}">${item.isUrl ? '🌐 網址' : '📝 文字'}</span>
        </div>
        <div class="history-content">${item.content}</div>
      </div>
    `).join('');

    document.querySelectorAll('.history-item').forEach(el => {
      el.addEventListener('click', () => {
        const idx = el.getAttribute('data-idx');
        const item = list[idx];
        if (item) {
          processScanResult(item.content, item.source);
        }
      });
    });
  }

  btnClearHistory.addEventListener('click', () => {
    if (confirm('確定要清除所有歷史紀錄嗎？')) {
      localStorage.removeItem('qr_scan_history');
      renderHistory();
    }
  });

  renderHistory();

  // --- QR Code Generator ---
  btnGenerate.addEventListener('click', () => {
    const text = genInput.value.trim();
    if (!text) return;

    qrGenOutput.innerHTML = '';
    if (typeof qrcode !== 'undefined') {
      try {
        const typeNumber = 0; // auto-detect
        const errorCorrectionLevel = 'L';
        const qr = qrcode(typeNumber, errorCorrectionLevel);
        qr.addData(text);
        qr.make();
        qrGenOutput.innerHTML = qr.createImgTag(6, 10);

        const img = qrGenOutput.querySelector('img');
        if (img) {
          img.style.borderRadius = '8px';
          btnDownloadQr.style.display = 'inline-flex';
          btnDownloadQr.onclick = () => {
            const link = document.createElement('a');
            link.download = 'qrcode.png';
            link.href = img.src;
            link.click();
          };
        }
      } catch (err) {
        console.error('QR generate error:', err);
      }
    }
  });
});
