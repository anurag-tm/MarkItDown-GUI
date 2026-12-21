# MarkItDown Offline

This local prototype extends [MarkItDown-GUI](https://github.com/anurag-tm/MarkItDown-GUI) with streaming conversion, optional local speech recognition and OCR. Conversion does not require an internet connection once the dependencies, model and language files are provisioned.

## Format handling

| Format | Local processing |
| --- | --- |
| Audio and video | FFmpeg decodes audio in overlapping 30-second chunks. Faster Whisper uses a local CTranslate2 model on CPU and writes timestamped text. |
| PDF | PyMuPDF extracts text page by page. Optional Tesseract OCR runs on pages with no extracted text. MarkItDown layout mode is available for text PDFs. |
| Images | Pillow reads dimensions and selected metadata. Enable OCR to extract text with Tesseract. |
| XLSX | openpyxl reads cached cell values in read-only mode. MarkItDown layout mode is available. |
| CSV | Rows stream directly to Markdown. The first nonempty row is the header. |
| DOCX, PPTX, HTML | The corresponding local MarkItDown converter handles document structure. These converters can still use substantial memory. |
| TXT, Markdown, JSON, JSONL, XML | Text is copied in chunks using the selected encoding. JSON and XML remain in their original text format. |
| ZIP | Members are spooled to temporary disk files one at a time. Nested archives are skipped. Media requires a model selection. |

The GUI runs each conversion in a worker process and supports cancellation. Results are published after successful conversion. The structured mode can take longer and use more memory. Fast PDF text can lose tables and reading order. OCR is intended for textless pages and can miss images on mixed text pages. Excel formulas without cached values may be blank.

## Offline setup

Use Python 3.11 or newer with Tkinter. Prepare a compatible wheel directory and local tool and model files on the target machine. The commands below use an existing wheel directory and disable package indexes. Replace the example path with your own.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index --find-links D:\wheelhouse -r requirements-fast.txt
# Optional document layout converters
.\.venv\Scripts\python.exe -m pip install --no-index --find-links D:\wheelhouse -r requirements-structured.txt
# Optional local transcription
.\.venv\Scripts\python.exe -m pip install --no-index --find-links D:\wheelhouse -r requirements-speech.txt
.\.venv\Scripts\python.exe Mark_it_down.py
```

For audio and video, place FFmpeg on PATH and select a local CTranslate2 Whisper model folder in the GUI. The folder must contain model.bin, config.json and tokenizer.json and the other files required by that model. Faster Whisper is called with local-files-only enabled. No model download is attempted by the app. Small quantized models generally use less memory. Accuracy and speed depend on the model and CPU. Video processing transcribes the audio track only.

For OCR, place Tesseract on PATH with the required local language data. Enable local OCR and enter an installed language code such as eng. PDF OCR also requires PyMuPDF. Image OCR uses Pillow and processes the first frame of animated images.

## Command line

```powershell
python offline_converter.py input.mp3 output.md --speech-model D:\models\whisper --language en
python offline_converter.py scan.pdf output.md --ocr --ocr-language eng
python offline_converter.py input.xlsx output.md --structured
python offline_converter.py input.csv output.md --encoding cp1252
python -m unittest -v
python benchmark_csv.py --mib 400
```

Use --overwrite to replace an existing output. OCR takes precedence over structured PDF mode. The benchmark generates and deletes temporary files and needs roughly twice the input size in free disk space. Optional psutil enables sampled memory reporting.

## Windows packaging

Build in a clean environment with the selected dependencies and PyInstaller installed from the offline wheel directory. One-folder builds avoid unpacking a single executable at each launch.

```powershell
.\.venv\Scripts\python.exe -m pip install --no-index --find-links D:\wheelhouse pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm --onedir --windowed --name MarkItDownOffline Mark_it_down.py
```

The Inno Setup script expects dist\MarkItDownOffline. FFmpeg, Tesseract, language data and speech models remain separate local prerequisites. PyInstaller hooks may need adjustments for the installed versions of CTranslate2, faster-whisper and MarkItDown. Test the packaged app on a clean offline Windows machine. Check PyMuPDF and all dependency and model licenses before distribution.

## Validation and limitations

Unit tests cover streaming CSV and Excel, ZIP handling, worker startup, PDF dispatch and audio chunking with a mock speech model and local FFmpeg when available. A real speech model, Tesseract OCR, structured MarkItDown conversion and the packaged GUI require end-to-end validation on a machine with those dependencies. The PDF dispatch tests use a mock PyMuPDF module. Large individual rows, pages and workbook shared strings can still require substantial memory.

The original GUI uses MarkItDown on the Tkinter thread. Upstream [audio transcription](https://github.com/microsoft/markitdown/blob/main/packages/markitdown/src/markitdown/converters/_transcribe_audio.py) calls Google speech recognition. This prototype replaces that path with local transcription.
