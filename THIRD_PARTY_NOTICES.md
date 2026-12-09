# Third-party notices

## Tesseract OCR

Fast Farm bundles the 64-bit Tesseract OCR 5.5.3 Windows build and the French `fra` model from `tessdata_fast`. The Windows installer and model are downloaded by `prepare-tesseract.ps1` during the Windows build. The installer SHA-256 is checked before it runs.

- Tesseract OCR: <https://github.com/tesseract-ocr/tesseract>, Apache License 2.0.
- French OCR model: <https://github.com/tesseract-ocr/tessdata_fast>, Apache License 2.0.
- Windows build source: <https://github.com/tesseract-ocr/tesseract/releases>.
