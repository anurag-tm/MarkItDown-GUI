import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from markitdown import MarkItDown
import os
from PIL import Image, ImageDraw, ImageFont

class MarkItDownGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("MarkItDown")
        # Compact size like Windows language selector
        self.root.geometry("420x480")
        self.root.resizable(False, False)
        self.root.configure(bg="#0d1f1a")

        # === REMOVE DEFAULT FEATHER & SET CUSTOM ICON ===
        self.create_and_set_icon()

        # Colors from your image
        self.colors = {
            'bg': '#0d1f1a',
            'card': '#142b24',
            'accent': '#1a3d32',
            'text': '#e8f0ec',
            'subtext': '#7a9e8e',
            'line': '#2a5c4a',
            'white': '#ffffff',
        }

        self.input_file = tk.StringVar()
        self.output_dir = tk.StringVar()
        self.doc_type = tk.StringVar()
        self.status_text = tk.StringVar(value="Ready")

        self.setup_ui()

    def create_and_set_icon(self):
        """Create a simple icon and set it as window icon (removes feather)"""
        # Create a 64x64 icon with dark green background and white "A"
        icon_size = 64
        img = Image.new('RGBA', (icon_size, icon_size), (13, 31, 26, 255))  # #0d1f1a
        
        draw = ImageDraw.Draw(img)
        
        # Try to use a font, fallback to default
        try:
            font = ImageFont.truetype("arial.ttf", 36)
        except:
            font = ImageFont.load_default()
        
        # Draw "A" in center (white)
        bbox = draw.textbbox((0, 0), "A", font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        x = (icon_size - text_width) // 2
        y = (icon_size - text_height) // 2 - 2
        
        draw.text((x, y), "A", fill=(232, 240, 236, 255), font=font)
        
        # Save temporary icon
        icon_path = os.path.join(os.path.expanduser("~"), ".markitdown_icon.ico")
        img.save(icon_path, format='ICO', sizes=[(64, 64), (32, 32), (16, 16)])
        
        # Set icon - this removes the feather!
        self.root.iconbitmap(icon_path)

    def setup_ui(self):
        # === LOGO AREA (Canvas-drawn like your image) ===
        logo_frame = tk.Frame(self.root, bg=self.colors['bg'], height=140)
        logo_frame.pack(fill="x", padx=0, pady=0)
        logo_frame.pack_propagate(False)

        self.logo_canvas = tk.Canvas(logo_frame, bg=self.colors['bg'], 
                                     highlightthickness=0, height=140, width=420)
        self.logo_canvas.pack(fill="both", expand=True)
        self.draw_logo()

        # === MAIN CARD ===
        card = tk.Frame(self.root, bg=self.colors['card'])
        card.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        # --- File Type ---
        tk.Label(card, text="FILE TYPE", font=("Segoe UI", 8, "bold"), 
                bg=self.colors['card'], fg=self.colors['subtext']).pack(anchor="w", pady=(10, 4))
        
        self.type_dropdown = ttk.Combobox(card, textvariable=self.doc_type, state="readonly", width=40)
        self.type_dropdown['values'] = (
            "All Supported Files",
            "Documents (PDF, DOCX, XLSX, PPTX)",
            "Audio & Video (MP3, WAV, M4A, MP4)",
            "Images (JPG, PNG, GIF, BMP)",
            "Data & Web (CSV, JSON, XML, HTML)",
            "Archives (ZIP)"
        )
        self.type_dropdown.current(0)
        self.type_dropdown.pack(fill="x", pady=(0, 8))

        # --- Input File ---
        tk.Label(card, text="INPUT", font=("Segoe UI", 8, "bold"), 
                bg=self.colors['card'], fg=self.colors['subtext']).pack(anchor="w", pady=(4, 4))
        
        input_frame = tk.Frame(card, bg=self.colors['card'])
        input_frame.pack(fill="x", pady=(0, 8))
        
        self.input_entry = tk.Entry(input_frame, textvariable=self.input_file, 
                                   font=("Segoe UI", 9), bg=self.colors['bg'], 
                                   fg=self.colors['text'], insertbackground=self.colors['text'],
                                   relief="flat", highlightbackground=self.colors['line'], 
                                   highlightthickness=1)
        self.input_entry.pack(side="left", fill="x", expand=True, ipady=5)
        self.input_entry.insert(0, "Select file...")
        self.input_entry.bind('<FocusIn>', self.on_input_focus)
        self.input_entry.bind('<FocusOut>', self.on_input_unfocus)
        
        tk.Button(input_frame, text="...", command=self.browse_input,
                 bg=self.colors['accent'], fg=self.colors['text'], bd=0, 
                 font=("Segoe UI", 9, "bold"), width=4, cursor="hand2").pack(side="right", padx=(6, 0))

        # --- Output Folder ---
        tk.Label(card, text="OUTPUT", font=("Segoe UI", 8, "bold"), 
                bg=self.colors['card'], fg=self.colors['subtext']).pack(anchor="w", pady=(4, 4))
        
        output_frame = tk.Frame(card, bg=self.colors['card'])
        output_frame.pack(fill="x", pady=(0, 10))
        
        self.output_entry = tk.Entry(output_frame, textvariable=self.output_dir, 
                                    font=("Segoe UI", 9), bg=self.colors['bg'], 
                                    fg=self.colors['text'], insertbackground=self.colors['text'],
                                    relief="flat", highlightbackground=self.colors['line'], 
                                    highlightthickness=1)
        self.output_entry.pack(side="left", fill="x", expand=True, ipady=5)
        self.output_entry.insert(0, "Select folder...")
        self.output_entry.bind('<FocusIn>', self.on_output_focus)
        self.output_entry.bind('<FocusOut>', self.on_output_unfocus)
        
        tk.Button(output_frame, text="...", command=self.browse_output,
                 bg=self.colors['accent'], fg=self.colors['text'], bd=0, 
                 font=("Segoe UI", 9, "bold"), width=4, cursor="hand2").pack(side="right", padx=(6, 0))

        # --- Status ---
        status_frame = tk.Frame(card, bg=self.colors['bg'], height=28)
        status_frame.pack(fill="x", pady=(0, 10))
        status_frame.pack_propagate(False)
        
        self.status_label = tk.Label(status_frame, textvariable=self.status_text, 
                                    font=("Segoe UI", 8), bg=self.colors['bg'], 
                                    fg=self.colors['subtext'])
        self.status_label.pack(side="left", padx=8)

        # --- Convert Button ---
        convert_btn = tk.Button(card, text="CONVERT", font=("Segoe UI", 10, "bold"),
                               bg=self.colors['line'], fg=self.colors['white'], bd=0, 
                               height=1, cursor="hand2", command=self.convert_file)
        convert_btn.pack(fill="x", pady=(0, 0))
        
        convert_btn.bind("<Enter>", lambda e: convert_btn.configure(bg="#3a7a62"))
        convert_btn.bind("<Leave>", lambda e: convert_btn.configure(bg=self.colors['line']))

    def draw_logo(self):
        """Draw the ANURAG-TM logo using Canvas"""
        c = self.logo_canvas
        cx, cy = 210, 70
        
        # Laptop screen
        c.create_rectangle(cx-45, cy-35, cx+45, cy+5, outline="#e8f0ec", width=2)
        c.create_rectangle(cx-40, cy-30, cx+40, cy+0, outline="#7a9e8e", width=1)
        c.create_oval(cx-2, cy-32, cx+2, cy-28, fill="#e8f0ec", outline="")
        
        # Keyboard base
        c.create_polygon(cx-55, cy+5, cx+55, cy+5, cx+50, cy+20, cx-50, cy+20, 
                        outline="#e8f0ec", width=2, fill="")
        for i in range(-3, 4):
            c.create_line(cx + i*12, cy+8, cx + i*12, cy+17, fill="#7a9e8e", width=1)
        c.create_rectangle(cx-15, cy+12, cx+15, cy+18, outline="#7a9e8e", width=1)
        
        # ANURAG-TM text
        c.create_text(cx, cy+38, text="ANURAG-TM", font=("Arial", 14, "bold"), 
                     fill="#e8f0ec", anchor="center")
        c.create_line(cx-30, cy+50, cx+30, cy+50, fill="#2a5c4a", width=2)
        c.create_text(cx, cy+62, text="GITHUB", font=("Arial", 8), 
                     fill="#7a9e8e", anchor="center")

    def on_input_focus(self, event):
        if self.input_entry.get() == "Select file...":
            self.input_entry.delete(0, 'end')

    def on_input_unfocus(self, event):
        if self.input_entry.get() == '':
            self.input_entry.insert(0, "Select file...")

    def on_output_focus(self, event):
        if self.output_entry.get() == "Select folder...":
            self.output_entry.delete(0, 'end')

    def on_output_unfocus(self, event):
        if self.output_entry.get() == '':
            self.output_entry.insert(0, "Select folder...")

    def browse_input(self):
        selection = self.doc_type.get()
        filters = {
            "All Supported Files": ("All Supported", "*.pdf;*.docx;*.xlsx;*.pptx;*.mp3;*.wav;*.m4a;*.mp4;*.jpg;*.png;*.gif;*.bmp;*.csv;*.json;*.xml;*.html;*.zip"),
            "Documents (PDF, DOCX, XLSX, PPTX)": ("Documents", "*.pdf;*.docx;*.xlsx;*.pptx"),
            "Audio & Video (MP3, WAV, M4A, MP4)": ("Media", "*.mp3;*.wav;*.m4a;*.mp4"),
            "Images (JPG, PNG, GIF, BMP)": ("Images", "*.jpg;*.jpeg;*.png;*.gif;*.bmp"),
            "Data & Web (CSV, JSON, XML, HTML)": ("Data", "*.csv;*.json;*.xml;*.html"),
            "Archives (ZIP)": ("Archives", "*.zip")
        }
        file_types = [filters.get(selection, filters["All Supported Files"]), ("All Files", "*.*")]
        filename = filedialog.askopenfilename(title="Select File", filetypes=file_types)
        if filename:
            self.input_file.set(filename)
            if not self.output_dir.get() or self.output_dir.get() == "Select folder...":
                self.output_dir.set(os.path.dirname(filename))
            self.status_text.set(f"📄 {os.path.basename(filename)}")

    def browse_output(self):
        directory = filedialog.askdirectory(title="Select Output Folder")
        if directory:
            self.output_dir.set(directory)
            self.status_text.set(f"📂 {os.path.basename(directory)}")

    def convert_file(self):
        input_path = self.input_file.get()
        out_dir = self.output_dir.get()

        if not input_path or input_path == "Select file..." or not out_dir or out_dir == "Select folder...":
            messagebox.showerror("Error", "Please select both input file and output folder.")
            return

        if not os.path.exists(input_path):
            messagebox.showerror("Error", "Selected file does not exist.")
            return

        self.status_text.set("Converting...")
        self.root.update()

        try:
            base_name = os.path.splitext(os.path.basename(input_path))[0]
            output_path = os.path.join(out_dir, f"{base_name}.md")

            md = MarkItDown()
            result = md.convert(input_path)

            with open(output_path, "w", encoding="utf-8") as f:
                f.write(result.text_content)

            self.status_text.set(f"✓ {base_name}.md")
            messagebox.showinfo("Success", f"Converted!\nSaved to:\n{output_path}")

        except Exception as e:
            self.status_text.set("Failed")
            messagebox.showerror("Error", f"Conversion failed:\n{str(e)}")

if __name__ == "__main__":
    root = tk.Tk()
    app = MarkItDownGUI(root)
    root.mainloop()