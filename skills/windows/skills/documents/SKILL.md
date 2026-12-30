---
name: documents
description: Read, make or change PDF, Word, Excel and CSV files on this PC. Use when the user names such a file or wants a report, letter, table or spreadsheet as a file.
---
# Documents

Python with pypdf, python-docx and openpyxl is at `"$LOCALAPPDATA/martin/venv/Scripts/python.exe"` (Git Bash).
If one is missing: `-m pip install pypdf python-docx openpyxl` with that same Python.

- PDF: text with `pypdf.PdfReader(path)`, page by page. No text comes out of a scan: say so, or read the page as a
  picture. pypdf also merges, splits and rotates.
- Word: `docx.Document(path)`; use the real styles ("Heading 1", "List Bullet"), not bold text.
- Excel: `openpyxl.load_workbook(path)`. Formulas come back as text; `data_only=True` gives the values Excel last
  saved. Write formulas, not results, so the sheet keeps working. Saving drops what openpyxl doesn't know (some
  charts, images): for those, make a copy.
- CSV: `csv` with `encoding="utf-8-sig"`, so Excel shows Arabic and accents correctly.

Never overwrite the user's original: save next to it with a clear name, or in `~/Martin/outputs/`. If the file is
open in Office it's locked; ask them to close it.

Open the result yourself to check it (page count, headings, a few cells), then `martin open <file>`.
