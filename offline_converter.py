"""Local file conversion with streaming paths and a process-friendly progress callback."""

import argparse
import csv
import datetime as dt
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import zipfile


TEXT = {'.txt', '.text', '.md', '.markdown', '.json', '.jsonl', '.xml'}
STRUCTURED = {'.pdf', '.docx', '.pptx', '.html', '.htm'}
IMAGES = {'.jpg', '.jpeg', '.png', '.gif', '.bmp'}
MEDIA = {'.mp3', '.wav', '.m4a', '.mp4', '.flac', '.mov', '.mkv', '.ogg'}
SUPPORTED = TEXT | STRUCTURED | IMAGES | MEDIA | {'.csv', '.xlsx', '.zip'}
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def timestamp(seconds):
    seconds = max(0, int(seconds))
    return f'{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}'


def transcribe_local(path, out, progress, options):
    """Decode bounded audio chunks locally and transcribe using a provisioned model."""
    model_path = Path(options.get('speech_model') or '')
    if not all((model_path / name).is_file() for name in ('model.bin', 'config.json', 'tokenizer.json')):
        raise RuntimeError('Select a local CTranslate2 Whisper model folder containing model.bin, config.json and tokenizer.json.')
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise RuntimeError('Local transcription requires ffmpeg on PATH.')
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    try:
        import numpy as np
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError('Local transcription requires faster-whisper and numpy.') from exc
    progress('Loading local speech model', True)
    model = WhisperModel(str(model_path.resolve()), device='cpu', compute_type='int8', local_files_only=True)
    rate, overlap = 16000, 2
    chunk_bytes = 30 * rate * 2
    step_bytes = (30 - overlap) * rate * 2
    command = [ffmpeg, '-nostdin', '-v', 'error', '-protocol_whitelist', 'file,pipe',
               '-i', str(path.resolve()), '-vn', '-ac', '1', '-ar', str(rate), '-f', 's16le', 'pipe:1']
    def read_bytes(stream, count):
        pieces = bytearray()
        while len(pieces) < count:
            part = stream.read(count - len(pieces))
            if not part:
                break
            pieces.extend(part)
        return bytes(pieces)
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    try:
        current = read_bytes(process.stdout, chunk_bytes)
        if not current:
            raise RuntimeError('No audio samples were decoded from this file.')
        offset, language = 0, options.get('language') or None
        while current:
            following = read_bytes(process.stdout, step_bytes)
            audio = np.frombuffer(current, dtype=np.int16).astype(np.float32) / 32768.0
            segments, info = model.transcribe(audio, language=language, beam_size=3, condition_on_previous_text=False)
            language = language or info.language
            start = 0 if offset == 0 else overlap / 2
            end = len(audio) / rate - (overlap / 2 if following else 0)
            for segment in segments:
                midpoint = (segment.start + segment.end) / 2
                if start <= midpoint < end and segment.text.strip():
                    out.write(f'[{timestamp(offset + segment.start)}] {segment.text.strip()}\n\n')
            progress(f'Transcribed through {timestamp(offset + end)}')
            if not following:
                break
            current = current[-overlap * rate * 2:] + following
            offset += 30 - overlap
        if process.wait() != 0:
            raise RuntimeError('ffmpeg could not decode the complete media file.')
    finally:
        process.stdout.close()
        if process.poll() is None:
            process.terminate()
            process.wait()


def ocr_image(path_or_bytes, options):
    executable = shutil.which('tesseract')
    if not executable:
        raise RuntimeError('Offline OCR requires Tesseract on PATH and its local language data.')
    source = '-' if isinstance(path_or_bytes, bytes) else str(path_or_bytes)
    result = subprocess.run([executable, source, 'stdout', '-l', options.get('ocr_language') or 'eng'],
                            input=path_or_bytes if isinstance(path_or_bytes, bytes) else None,
                            capture_output=True, creationflags=NO_WINDOW)
    if result.returncode:
        raise RuntimeError('Tesseract failed: ' + result.stderr.decode('utf-8', errors='replace')[:500])
    return result.stdout.decode('utf-8', errors='replace').strip()


def ocr_local_image(path, options):
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError('Image OCR requires the local Pillow package.') from exc
    with Image.open(path) as image, io.BytesIO() as buffer:
        image.convert('RGB').save(buffer, format='PNG')
        return ocr_image(buffer.getvalue(), options)


class Progress:
    def __init__(self, callback):
        self.callback = callback
        self.last = 0.0

    def __call__(self, message, force=False):
        now = time.monotonic()
        if force or now - self.last >= 0.2:
            self.callback(message)
            self.last = now


def cell(value):
    if value is None:
        return ''
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        value = value.isoformat()
    return str(value).replace('\\', '\\\\').replace('|', '\\|').replace('\r\n', ' ').replace('\n', ' ').replace('\r', ' ')


def write_table(rows, out, progress, label):
    """Write rows as they arrive. The first nonempty row supplies column names."""
    rows = iter(rows)
    for row in rows:
        row = list(row)
        if any(v is not None and str(v) != '' for v in row):
            break
    else:
        return
    width = len(row)
    if not width:
        return
    out.write('| ' + ' | '.join(map(cell, row)) + ' |\n')
    out.write('| ' + ' | '.join(['---'] * width) + ' |\n')
    for n, row in enumerate(rows, 2):
        row = list(row)
        if len(row) > width:
            # Preserve extra values rather than silently dropping them.
            out.write('\n')
            width = len(row)
            out.write('| ' + ' | '.join(f'Column {i + 1}' for i in range(width)) + ' |\n')
            out.write('| ' + ' | '.join(['---'] * width) + ' |\n')
        out.write('| ' + ' | '.join(map(cell, row + [None] * (width - len(row)))) + ' |\n')
        if n % 500 == 0:
            progress(f'{label}: {n:,} rows')
    out.write('\n')


def convert_csv(path, out, progress, encoding):
    csv.field_size_limit(2**31 - 1)
    with path.open('r', encoding=encoding, newline='') as source:
        write_table(csv.reader(source), out, progress, 'CSV')


def convert_xlsx(path, out, progress):
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise RuntimeError('Streaming XLSX requires the local openpyxl package.') from exc
    book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        for sheet in book.worksheets:
            progress(f'Worksheet: {sheet.title}', True)
            out.write(f'## {sheet.title}\n\n')
            write_table(sheet.iter_rows(values_only=True), out, progress, sheet.title)
    finally:
        book.close()


def convert_pdf_text(path, out, progress, options):
    try:
        import pymupdf
    except ImportError:
        if options.get('ocr'):
            raise RuntimeError('PDF OCR requires the local PyMuPDF package.')
        progress('PyMuPDF is unavailable. Falling back to local MarkItDown PDF conversion.', True)
        convert_markitdown(path, out, progress)
        return
    with pymupdf.open(str(path)) as doc:
        for index, page in enumerate(doc, 1):
            out.write(f'## Page {index}\n\n')
            text = page.get_text('text', sort=True)
            if options.get('ocr') and not text.strip():
                progress(f'OCR on PDF page {index}', True)
                text = ocr_image(page.get_pixmap(dpi=150).tobytes('png'), options)
            out.write(text)
            out.write('\n\n')
            progress(f'PDF page {index:,} of {len(doc):,}')


def convert_markitdown(path, out, progress):
    # Explicit local converters avoid URL dispatch and audio transcription.
    try:
        from markitdown import StreamInfo
        from markitdown.converters import PdfConverter, DocxConverter, PptxConverter, HtmlConverter, XlsxConverter
    except ImportError as exc:
        raise RuntimeError('Structured conversion requires the local MarkItDown package and the relevant format extras.') from exc
    converters = {'.pdf': PdfConverter, '.docx': DocxConverter, '.pptx': PptxConverter,
                  '.html': HtmlConverter, '.htm': HtmlConverter, '.xlsx': XlsxConverter}
    ext = path.suffix.lower()
    progress(f'MarkItDown processing {ext} locally; progress is unavailable for this step.', True)
    with path.open('rb') as source:
        result = converters[ext]().convert(source, StreamInfo(extension=ext, filename=path.name, charset='utf-8' if ext in {'.html', '.htm'} else None))
    out.write(result.markdown)


def convert_image(path, out):
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError('Image metadata requires the local Pillow package.') from exc
    with Image.open(path) as image:
        out.write(f'Image size: {image.width} × {image.height}\n\n')
        out.write(f'Format: {image.format or "Unknown"}\n\n')
        from PIL import ExifTags
        exif = image.getexif()
        for key, value in exif.items():
            if ExifTags.TAGS.get(key) in {'DateTime', 'DateTimeOriginal', 'Artist', 'ImageDescription'}:
                out.write(f'{ExifTags.TAGS[key]}: {str(value)[:2000]}\n\n')


def convert_zip(path, out, progress, structured, encoding, options):
    # Spool one member at a time to disk. Nested archives and media are reported as skipped.
    with zipfile.ZipFile(path) as archive, tempfile.TemporaryDirectory(prefix='markitdown-') as temp:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            ext = Path(entry.filename).suffix.lower()
            out.write(f'## File: {entry.filename}\n\n')
            if ext not in SUPPORTED or ext == '.zip' or (ext in MEDIA and not options.get('speech_model')):
                out.write('Skipped: format is unavailable in offline archive mode.\n\n')
                continue
            member = Path(temp) / ('member' + ext)
            progress(f'Extracting {entry.filename}', True)
            try:
                with archive.open(entry) as source, member.open('wb') as dest:
                    shutil.copyfileobj(source, dest, length=1024 * 1024)
                convert(member, out, progress, structured, encoding, options)
                out.write('\n\n')
            finally:
                member.unlink(missing_ok=True)


def convert(path, out, progress, structured=False, encoding='utf-8-sig', options=None):
    options = options or {}
    path = Path(path)
    ext = path.suffix.lower()
    progress(f'Processing {path.name}', True)
    if ext in TEXT:
        with path.open('r', encoding=encoding, newline='') as source:
            while chunk := source.read(1024 * 1024):
                out.write(chunk)
                progress(f'Copied {source.buffer.tell() / 1048576:.1f} MiB')
    elif ext == '.csv':
        convert_csv(path, out, progress, encoding)
    elif ext == '.xlsx' and not structured:
        convert_xlsx(path, out, progress)
    elif ext == '.pdf' and (not structured or options.get('ocr')):
        convert_pdf_text(path, out, progress, options)
    elif ext in STRUCTURED or ext == '.xlsx':
        convert_markitdown(path, out, progress)
    elif ext in IMAGES:
        if options.get('ocr'):
            out.write(ocr_local_image(path, options) + '\n')
        else:
            convert_image(path, out)
    elif ext in MEDIA:
        transcribe_local(path, out, progress, options)
    elif ext == '.zip':
        convert_zip(path, out, progress, structured, encoding, options)
    else:
        raise ValueError(f'{ext or "Unknown format"} is not supported offline. Audio/video transcription requires a separately installed local speech model.')


def worker(input_path, temp_path, structured, encoding, connection, options=None):
    """Child process writes only the temporary file. The GUI publishes it on success."""
    try:
        tempfile.tempdir = str(Path(temp_path).parent)
        progress = Progress(lambda message: connection.send(('progress', message)))
        with open(temp_path, 'w', encoding='utf-8', newline='\n') as out:
            convert(input_path, out, progress, structured, encoding, options)
        connection.send(('done', ''))
    except Exception as exc:
        connection.send(('error', f'{type(exc).__name__}: {exc}'))
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--structured', action='store_true', help='Use MarkItDown for PDF and XLSX')
    parser.add_argument('--encoding', default='utf-8-sig', help='Input text/CSV encoding')
    parser.add_argument('--speech-model', help='Local CTranslate2 Whisper model directory')
    parser.add_argument('--language', help='Speech language code, such as en, or omit for detection')
    parser.add_argument('--ocr', action='store_true', help='OCR images and textless PDF pages in fast mode')
    parser.add_argument('--ocr-language', default='eng', help='Installed Tesseract language code')
    parser.add_argument('--overwrite', action='store_true')
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error('Input and output must differ.')
    if args.output.exists() and not args.overwrite:
        parser.error('Output exists. Use --overwrite to replace it.')
    fd, temp = tempfile.mkstemp(prefix='.markitdown-', suffix='.tmp', dir=args.output.parent)
    os.close(fd)
    try:
        with open(temp, 'w', encoding='utf-8', newline='\n') as out:
            convert(args.input, out, Progress(print), args.structured, args.encoding,
                    {'speech_model': args.speech_model, 'language': args.language,
                     'ocr': args.ocr, 'ocr_language': args.ocr_language})
        os.replace(temp, args.output)
    finally:
        Path(temp).unlink(missing_ok=True)


if __name__ == '__main__':
    main()
