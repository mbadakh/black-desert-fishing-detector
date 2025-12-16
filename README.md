# Fishing Detector

A Python program that monitors your screen to detect whether your character is fishing in-game.

## Setup

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

2. Install Tesseract OCR:
   - Windows: Download from https://github.com/UB-Mannheim/tesseract/wiki
   - Add Tesseract to your PATH or set `pytesseract.pytesseract.tesseract_cmd` in the script

## Usage

Run the detector:
```bash
python fishing_detector.py
```

Press Ctrl+C to stop.

## Text Patterns

### NOT Fishing:
- "Press SPACE near a body of water to start fishing"
- No text detected

### Fishing:
- (To be added as you provide examples)

## Configuration

You can adjust the monitoring interval and screen region in the script.
