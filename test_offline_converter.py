import io
import multiprocessing as mp
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave
import shutil
import zipfile

from offline_converter import Progress, convert, worker


class ConversionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.progress = Progress(lambda message: None)

    def render(self, path, **kwargs):
        out = io.StringIO()
        convert(path, out, self.progress, **kwargs)
        return out.getvalue()

    def test_csv_quoted_newlines_pipes_and_unicode(self):
        path = self.root / 'data.csv'
        path.write_text('\ufeffname,notes\nनमस्ते,"a|b\nnext"\n', encoding='utf-8')
        result = self.render(path)
        self.assertIn('| name | notes |', result)
        self.assertIn('नमस्ते | a\\|b next', result)

    def test_csv_extra_columns_are_preserved(self):
        path = self.root / 'data.csv'
        path.write_text('a,b\n1,2,3\n', encoding='utf-8')
        self.assertIn('| 1 | 2 | 3 |', self.render(path))

    def test_text_encoding_and_newlines(self):
        path = self.root / 'data.txt'
        path.write_bytes('café\r\nnext'.encode('cp1252'))
        self.assertEqual(self.render(path, encoding='cp1252'), 'café\r\nnext')

    def test_zip_spools_and_reports_skipped_members(self):
        path = self.root / 'data.zip'
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr('folder/a.csv', 'x,y\n1,2\n')
            z.writestr('audio.mp3', b'not audio')
            z.writestr('nested.zip', b'not a zip')
        result = self.render(path)
        self.assertIn('## File: folder/a.csv', result)
        self.assertIn('| 1 | 2 |', result)
        self.assertEqual(result.count('Skipped:'), 2)

    def test_xlsx_streaming(self):
        try:
            from openpyxl import Workbook
        except ImportError:
            self.skipTest('openpyxl is not installed')
        path = self.root / 'data.xlsx'
        book = Workbook()
        book.active.title = 'First'
        book.active.append(['name', 'value'])
        book.active.append(['a|b', 42])
        book.create_sheet('Second').append(['only'])
        book.save(path)
        result = self.render(path)
        self.assertIn('## First', result)
        self.assertIn('| a\\|b | 42 |', result)
        self.assertIn('## Second', result)

    def test_spawn_worker(self):
        source = self.root / 'data.csv'
        source.write_text('a,b\n1,2\n', encoding='utf-8')
        output = self.root / 'output.tmp'
        ctx = mp.get_context('spawn')
        receiver, sender = ctx.Pipe(duplex=False)
        process = ctx.Process(target=worker, args=(str(source), str(output), False, 'utf-8-sig', sender))
        process.start()
        sender.close()
        messages = []
        try:
            while True:
                try:
                    if receiver.poll(10):
                        messages.append(receiver.recv())
                    else:
                        self.fail('Worker did not respond')
                except (EOFError, BrokenPipeError):
                    break
        finally:
            receiver.close()
            process.join(10)
            if process.is_alive():
                process.terminate()
                process.join()
            process.close()
        self.assertIn(('done', ''), messages)
        self.assertIn('| 1 | 2 |', output.read_text(encoding='utf-8'))

    def test_unsupported_audio_is_not_transcribed(self):
        with self.assertRaisesRegex(RuntimeError, 'local CTranslate2'):
            self.render(self.root / 'audio.mp3')

    def test_local_audio_chunking_with_mock_model(self):
        try:
            import numpy
        except ImportError:
            self.skipTest('numpy is not installed')
        if not shutil.which('ffmpeg'):
            self.skipTest('ffmpeg is not installed')
        model_dir = self.root / 'model'
        model_dir.mkdir()
        for name in ('model.bin', 'config.json', 'tokenizer.json'):
            (model_dir / name).touch()
        audio = self.root / 'sample.wav'
        with wave.open(str(audio), 'wb') as wav:
            wav.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
            wav.writeframes(b'\0\0' * 16000 * 35)
        calls = []
        class Model:
            def __init__(self, path, **kwargs):
                self.kwargs = kwargs
                calls.append(kwargs)
            def transcribe(self, audio, **kwargs):
                calls.append(len(audio))
                return iter([SimpleNamespace(start=2, end=3, text='hello')]), SimpleNamespace(language='en')
        with patch.dict('sys.modules', {'faster_whisper': SimpleNamespace(WhisperModel=Model)}), patch.dict('os.environ'):
            result = self.render(audio, options={'speech_model': str(model_dir)})
        self.assertTrue(calls[0]['local_files_only'])
        self.assertEqual(len(calls), 3)
        self.assertIn('[00:00:30]', result)
        self.assertEqual(result.count('hello'), 2)

    def test_pdf_text_is_written_page_by_page(self):
        class Document(list):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        pages = Document([SimpleNamespace(get_text=lambda *a, **k: 'First'),
                          SimpleNamespace(get_text=lambda *a, **k: 'Second')])
        pdf = SimpleNamespace(open=lambda path: pages)
        with patch.dict('sys.modules', {'pymupdf': pdf}):
            result = self.render(self.root / 'sample.pdf')
        self.assertEqual(result, '## Page 1\n\nFirst\n\n## Page 2\n\nSecond\n\n')

    def test_pdf_falls_back_to_structured_converter(self):
        with patch.dict('sys.modules', {'pymupdf': None}), patch('offline_converter.convert_markitdown') as fallback:
            self.render(self.root / 'sample.pdf')
            fallback.assert_called_once()

    def test_pdf_ocr_only_for_textless_pages(self):
        class Document(list):
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
        pages = Document([
            SimpleNamespace(get_text=lambda *a, **k: 'Existing text'),
            SimpleNamespace(get_text=lambda *a, **k: '', get_pixmap=lambda **k:
                            SimpleNamespace(tobytes=lambda fmt: b'png')),
        ])
        with patch.dict('sys.modules', {'pymupdf': SimpleNamespace(open=lambda path: pages)}), \
             patch('offline_converter.ocr_image', return_value='Recognized') as ocr:
            result = self.render(self.root / 'sample.pdf', options={'ocr': True})
        self.assertIn('Existing text', result)
        self.assertIn('Recognized', result)
        ocr.assert_called_once_with(b'png', {'ocr': True})


if __name__ == '__main__':
    unittest.main()
