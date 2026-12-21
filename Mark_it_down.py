"""Desktop interface for the offline converter."""

import multiprocessing as mp
import os
from pathlib import Path
import shutil
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from offline_converter import SUPPORTED, worker


class ConverterApp:
    def __init__(self, root):
        self.root = root
        self.root.title('MarkItDown Offline')
        self.root.geometry('620x440')
        self.root.minsize(540, 400)
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.input = tk.StringVar()
        self.output = tk.StringVar()
        self.structured = tk.BooleanVar(value=False)
        self.encoding = tk.StringVar(value='utf-8-sig')
        self.speech_model = tk.StringVar()
        self.ocr = tk.BooleanVar(value=False)
        self.ocr_language = tk.StringVar(value='eng')
        self.status = tk.StringVar(value='Ready for local conversion')
        self.process = self.pipe = self.job_dir = None
        self.result = None
        self.cancelled = self.closing = False

        frame = ttk.Frame(root, padding=18)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(0, weight=1)
        ttk.Label(frame, text='MarkItDown Offline', font=('Segoe UI', 16, 'bold')).grid(row=0, column=0, sticky='w')
        ttk.Label(frame, text='Local files · streaming for CSV and Excel').grid(row=1, column=0, sticky='w', pady=(0, 14))
        ttk.Label(frame, text='Input file').grid(row=2, column=0, sticky='w')
        self.input_entry = ttk.Entry(frame, textvariable=self.input)
        self.input_entry.grid(row=3, column=0, sticky='ew', pady=(2, 8))
        self.input_button = ttk.Button(frame, text='Browse', command=self.browse_input)
        self.input_button.grid(row=3, column=1, padx=(8, 0), pady=(2, 8))
        ttk.Label(frame, text='Output folder').grid(row=4, column=0, sticky='w')
        self.output_entry = ttk.Entry(frame, textvariable=self.output)
        self.output_entry.grid(row=5, column=0, sticky='ew', pady=(2, 8))
        self.output_button = ttk.Button(frame, text='Browse', command=self.browse_output)
        self.output_button.grid(row=5, column=1, padx=(8, 0), pady=(2, 8))
        self.mode_button = ttk.Checkbutton(frame, text='Use MarkItDown layout for PDF and Excel', variable=self.structured)
        self.mode_button.grid(row=6, column=0, columnspan=2, sticky='w')
        options = ttk.Frame(frame)
        options.grid(row=7, column=0, columnspan=2, sticky='w', pady=(4, 8))
        ttk.Label(options, text='Text / CSV encoding').pack(side='left', padx=(0, 8))
        self.encoding_box = ttk.Combobox(options, textvariable=self.encoding, values=('utf-8-sig', 'cp1252', 'utf-16'), state='readonly', width=12)
        self.encoding_box.pack(side='left')
        self.ocr_button = ttk.Checkbutton(frame, text='Local OCR for images and textless PDF pages', variable=self.ocr)
        self.ocr_button.grid(row=8, column=0, sticky='w')
        self.ocr_box = ttk.Entry(frame, textvariable=self.ocr_language, width=8)
        self.ocr_box.grid(row=8, column=1, sticky='w')
        ttk.Label(frame, text='Local Whisper model folder (for audio/video)').grid(row=9, column=0, sticky='w', pady=(8, 0))
        self.model_entry = ttk.Entry(frame, textvariable=self.speech_model)
        self.model_entry.grid(row=10, column=0, sticky='ew', pady=(2, 8))
        self.model_button = ttk.Button(frame, text='Browse', command=self.browse_model)
        self.model_button.grid(row=10, column=1, padx=(8, 0))
        self.bar = ttk.Progressbar(frame, mode='indeterminate')
        self.bar.grid(row=11, column=0, columnspan=2, sticky='ew')
        ttk.Label(frame, textvariable=self.status, wraplength=550).grid(row=12, column=0, columnspan=2, sticky='w', pady=(5, 8))
        self.convert_button = ttk.Button(frame, text='Convert', command=self.start)
        self.convert_button.grid(row=13, column=0, sticky='ew')
        self.cancel_button = ttk.Button(frame, text='Cancel', command=self.cancel, state='disabled')
        self.cancel_button.grid(row=13, column=1, padx=(8, 0))
        self.controls = (self.input_entry, self.input_button, self.output_entry, self.output_button,
                         self.mode_button, self.encoding_box, self.convert_button, self.ocr_button,
                         self.ocr_box, self.model_entry, self.model_button)

    def browse_input(self):
        patterns = ' '.join('*' + ext for ext in sorted(SUPPORTED))
        name = filedialog.askopenfilename(filetypes=[('Supported local files', patterns), ('All files', '*')])
        if name:
            self.input.set(name)
            self.output.set(str(Path(name).parent))

    def browse_output(self):
        name = filedialog.askdirectory()
        if name:
            self.output.set(name)

    def browse_model(self):
        name = filedialog.askdirectory(title='Select local CTranslate2 Whisper model')
        if name:
            self.speech_model.set(name)

    def set_busy(self, busy):
        for control in self.controls:
            control.configure(state='disabled' if busy else ('readonly' if control is self.encoding_box else 'normal'))
        self.cancel_button.configure(state='normal' if busy else 'disabled')
        self.bar.start(12) if busy else self.bar.stop()

    def start(self):
        source = Path(self.input.get().strip())
        folder = Path(self.output.get().strip())
        if not self.input.get().strip() or not source.is_file() or not self.output.get().strip() or not folder.is_dir():
            messagebox.showerror('Invalid selection', 'Select an existing input file and output folder.')
            return
        if source.suffix.lower() not in SUPPORTED:
            messagebox.showerror('Unsupported format', 'This format is unavailable offline. Audio and video need a local speech model.')
            return
        self.destination = folder / (source.stem + '.md')
        if source.resolve() == self.destination.resolve():
            messagebox.showerror('Invalid output', 'Choose a different output folder to preserve the input file.')
            return
        self.overwrite = self.destination.exists()
        if self.overwrite and not messagebox.askyesno('Replace file?', f'Replace {self.destination.name}?'):
            return
        self.cancelled = self.closing = False
        self.result = None
        try:
            self.job_dir = Path(tempfile.mkdtemp(prefix='.markitdown-', dir=folder))
            self.temp_output = self.job_dir / 'result.tmp'
            context = mp.get_context('spawn')
            self.pipe, sender = context.Pipe(duplex=False)
            self.process = context.Process(target=worker, args=(str(source.resolve()), str(self.temp_output.resolve()),
                                          self.structured.get(), self.encoding.get(), sender,
                                          {'speech_model': self.speech_model.get(), 'ocr': self.ocr.get(),
                                           'ocr_language': self.ocr_language.get()}))
            self.process.start()
            sender.close()
        except Exception as exc:
            self.cleanup()
            messagebox.showerror('Could not start conversion', str(exc))
            return
        self.status.set('Starting local conversion…')
        self.set_busy(True)
        self.root.after(100, self.poll)

    def poll(self):
        if self.process is None:
            return
        try:
            while self.pipe.poll():
                kind, value = self.pipe.recv()
                if kind == 'progress':
                    self.status.set(value)
                else:
                    self.result = (kind, value)
        except (EOFError, OSError):
            pass
        if self.process.is_alive():
            self.root.after(100, self.poll)
            return
        self.process.join()
        # The final message may arrive between the first poll and process exit.
        try:
            while self.pipe.poll():
                kind, value = self.pipe.recv()
                if kind == 'progress':
                    self.status.set(value)
                else:
                    self.result = (kind, value)
        except (EOFError, OSError):
            pass
        if self.cancelled:
            self.status.set('Cancelled')
        elif self.result and self.result[0] == 'done':
            try:
                if self.destination.exists() and not self.overwrite:
                    if not messagebox.askyesno('Replace file?', f'Replace {self.destination.name}?'):
                        self.status.set('Output discarded')
                        return
                os.replace(self.temp_output, self.destination)
                self.status.set(f'Saved {self.destination.name}')
                if not self.closing:
                    messagebox.showinfo('Conversion complete', str(self.destination))
            except OSError as exc:
                self.status.set('Could not save output')
                messagebox.showerror('Save failed', str(exc))
            finally:
                self.finish()
            return
        else:
            self.status.set('Conversion failed')
            if not self.closing:
                messagebox.showerror('Conversion failed', self.result[1] if self.result else f'Worker exited with code {self.process.exitcode}.')
        self.finish()

    def cleanup(self):
        if self.pipe is not None:
            self.pipe.close()
            self.pipe = None
        if self.process is not None:
            if not self.process.is_alive():
                self.process.close()
            self.process = None
        if self.job_dir is not None:
            shutil.rmtree(self.job_dir, ignore_errors=True)
            self.job_dir = None

    def finish(self):
        self.cleanup()
        self.set_busy(False)
        if self.closing:
            self.root.destroy()

    def cancel(self):
        if self.process is not None:
            self.cancelled = True
            self.status.set('Stopping conversion…')
            self.cancel_button.configure(state='disabled')
            if self.process.is_alive():
                self.process.terminate()

    def close(self):
        if self.process is None:
            self.root.destroy()
        else:
            self.closing = True
            self.cancel()


if __name__ == '__main__':
    mp.freeze_support()
    root = tk.Tk()
    ConverterApp(root)
    root.mainloop()
