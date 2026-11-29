# 傅佩榮講道德經・易經

靜態網站：《道德經》八十一章與《易經》六十四卦，每章（卦）依序為**原文 → 白話譯文 → 傅佩榮課程講稿文字版**。

- 原文：通行本（道德經依王弼本；易經含卦辭、彖傳、大象傳、爻辭與小象傳），正體中文。
- 白話譯文：AI 撰寫，僅供參考。
- 講稿：由課程 PDF（長截圖）經 OCR 轉出，再以 OpenCC 轉為台灣正體；可能有少量辨識錯字。講稿著作權屬原作者。

## 目錄

```
index.html            首頁
ddj/  NN.html         道德經各章；intro / qa / summary.html 為導論、每週答疑、總結
yj/   NN.html         易經各卦；intro / keywords.html 為導論、關鍵詞
assets/               style.css、site.js
data/                 ddj_*.json、yj_*.json（原文＋譯文），transcripts_*.json（講稿）
tools/                ocr.py、prepare.py、build.py
```

## 重新產生

```sh
pip install pymupdf rapidocr onnxruntime opencc-python-reimplemented
python tools/ocr.py --all <來源資料夾> 2   # 所有 PDF → data/ocr/*.json（2 個 worker；已完成的會跳過）
python tools/autosave.py 10              # 可選：每 10 分鐘把新的 OCR 結果 commit + push
python tools/prepare.py <來源資料夾>      # data/ocr → data/transcripts_*.json（轉正體、對應章節）
python tools/build.py                    # data/*.json → HTML
```

OCR 可隨時中斷：重跑 `ocr.py --all` 會從未完成的檔案繼續。只改原文、譯文或樣式時，只需執行 `build.py`。
