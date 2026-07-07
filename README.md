# 📄 Universal MarkItDown Converter (GUI)

**A desktop GUI wrapper for the original [microsoft/markitdown](https://github.com/microsoft/markitdown): a Python tool for converting files and office documents to Markdown.**

Designed by Anurag Sharma (Anurag-TM), this lightweight application makes Microsoft's powerful command-line conversion library accessible to everyone. Convert Documents (PDF, Word, Excel), Images, Audio, Video, and Data files into clean Markdown (`.md`) format with just a few clicks—no terminal, coding, or Python experience required!

---

## ⚠️ Acknowledgements & Credits
The core conversion engine is entirely the work of Microsoft. I did not create the underlying `markitdown` library. My contribution to this project is solely the custom graphical interface and the Windows setup installer designed to help non-technical users access this tool easily. All credit for the markdown conversion logic goes to the original developers at Microsoft. 

---

## 💡 What Does This App Do? 

Imagine you have a Microsoft Word document (`.docx`), a PDF report, or an Excel spreadsheet full of text, headers, and tables. You need to convert all that text into a clean **Markdown** file so you can use it in apps like Notion, Obsidian, or feed it into an AI.

* **❌ Without This App:** To use Microsoft's conversion tool, you would have to open a black command prompt terminal, configure Python environments, and write out complex terminal commands without making a single typo.
* **✅ With This App:** You double-click the desktop icon, a clean window opens, you click **Browse** to select your file, and click **CONVERT**. Your document is instantly turned into a beautifully formatted Markdown file.

### Supported Formats
* **Documents:** Word (`.docx`), PDF (`.pdf`), PowerPoint (`.pptx`)
* **Spreadsheets:** Excel (`.xlsx`), Data sheets (`.csv`, `.json`)
* **Media:** Extracts text from Images (`.jpg`, `.png`) or transcribes Audio/Video files (`.mp3`, `.mp4`)
* **Archives:** ZIP files (`.zip`)

---

## 🤖 Why AI Loves Markdown (The Token Efficiency Secret)

If you use Large Language Models (like ChatGPT, Claude, or Gemini) to summarize, analyze, or extract data from your documents, converting them to Markdown first is essential:

### 1. Eliminating "Token Exhaustion"
When you upload a standard `.docx` or `.pdf` directly to an AI, it is forced to read thousands of hidden XML tags, styling codes, and layout coordinates. 
* **The Problem:** All of that invisible junk consumes your limited "token window." It costs you more money (if using an API) and limits how much actual text the AI can process. 
* **The Solution:** MarkItDown strips away 100% of the useless styling data, leaving only the pure text. You save thousands of tokens, allowing you to feed much larger documents into the AI.

### 2. Higher Accuracy & Fewer Hallucinations
AI models are natively trained on Markdown. They inherently understand that `#` means a main title, `##` is a subtitle, and `| Text |` is a table. When you provide a clean `.md` file, the AI instantly understands the structural hierarchy of your document without getting confused by weird page breaks.

### 3. Perfectly Preserved Tables
Extracting tabular data from a PDF usually results in a chaotic wall of broken text. MarkItDown intelligently preserves tables, ensuring that the AI can actually read and analyze your structured data perfectly.

---

## 🚀 How to Install and Run 

You do not need Python installed on your computer to use this app.

1. Go to the **[Releases](../../releases/latest)** section on the right side of this GitHub page.
2. Download the `MarkItDown_Setup.exe` file.
3. Double-click the downloaded file to run the installation wizard. 
4. A shortcut will be placed on your Desktop. Open it and start converting!

---

## 🛠️ Troubleshooting Installation Errors

### Error: "VCRUNTIME140.dll was not found" or "MSVCP140.dll is missing"
If you see this system error when trying to open the app, your computer lacks the standard Microsoft background files required to run Python-compiled applications.
* **The Fix:** Download and install the official **[Visual C++ Redistributable from Microsoft](https://aka.ms/vs/17/release/vc_redist.x64.exe)**. Once installed, re-open the app and it will work perfectly!

### Antivirus / Windows Defender Warnings
Because this app is freshly compiled and open-source (not digitally signed with an expensive corporate certificate), Windows Defender might flag it with a blue screen saying "Windows protected your PC." 
* **The Fix:** Click **More info** and then click **Run anyway**. The app is entirely safe, and you can verify the source code right here in the repository.

---

## 💻 For Developers (Building from Source)

If you want to edit the GUI code or build the standalone `.exe` yourself:

1. Clone this repository to your local machine.
2. Create a clean Python virtual environment and activate it.
3. Install the dependencies: 
   ```cmd
   pip install "markitdown[all]" pyinstaller pillow
