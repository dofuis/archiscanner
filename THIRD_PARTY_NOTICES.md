# Third-party notices

## Tesseract OCR

Packaged Fast Farm builds include the local 64-bit Tesseract OCR installation and the French `fra` model. `prepare-tesseract.ps1` stages the installed engine and downloads the French model from `tessdata_fast` if it is missing.

- Tesseract OCR: <https://github.com/tesseract-ocr/tesseract>, Apache License 2.0.
- French OCR model: <https://github.com/tesseract-ocr/tessdata_fast>, Apache License 2.0.
- Windows build source: <https://github.com/tesseract-ocr/tesseract/releases>.

## Dosoft

This application bundles and adapts Dosoft, an independent Dofus account-switching utility, from [LuframeCode/dosoft](https://github.com/LuframeCode/dosoft) at commit `10f64df641061970f81c7cb735c684ba859ae498`. The included source and original assets are distributed under Apache License 2.0; see [dosoft/LICENSE](dosoft/LICENSE). Dorganizer uses its own branding. LuframeCode is the author of the upstream Dosoft project.
