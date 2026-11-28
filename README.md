# PDF Clipboard Cleaner

[Versión en Español](./README.es.md)

Lightweight Windows background daemon with a system-tray icon that monitors the clipboard and automatically cleans formatting artifacts from text copied out of PDFs, without altering regular text or source code.

## Main Features

- **Smart dehyphenation (`clean_pdf_text`):** Rejoins words split across lines in both lowercase and uppercase (`morato-\nrio` -> `moratorio`, `PENALIZA-\nCIONES` -> `PENALIZACIONES`), including across page or column breaks.
- **Preservation of valid hyphens:** Keeps hyphens intact in URLs, domains, emails, CLI flags (`--enable-mpfr-strict`), alphanumeric codes (`B-14`, `RTX-9000`), numeric ranges (`25-52`), and compound prefixes (`líquido-aire`).
- **Ligature, Mojibake & whitespace normalization:** Repairs broken UTF-8/Windows-1252 encoding (`CAPÃ TULO` -> `CAPÍTULO`, `â€œhÃbridosâ€` -> `“híbridos”`, `PÃ¡g.` -> `Pág.`), expands Unicode typographic ligatures (`ﬁ`, `ﬂ`, `ﬀ`, `ﬃ`, `ﬄ`, `ﬅ`, `ﬆ`), resolves *soft hyphens* (`\u00ad`), converts tabs into spaces outside tables/code, and collapses expanded letter tracking (`A N Á L I S I S` -> `ANÁLISIS`).
- **Header, footer & divider filtering:** Strips repetitive page markers (`Página X de Y`, `Page X of Y`, `ISSN`, `DOI:`, `Folio Notarial`) and horizontal dividers (`---`, `— — —`) embedded in copied selections.
- **Structure preservation:**
  - Keeps real paragraph breaks (`\n\n`), bullet/numbered/alphabetical lists (`•`, `1.`, `a)`), footnote markers (`¹`, `[1]`), and hierarchical indentation (`0`, `4`, and `8` spaces) for nested multi-level lists (`1.` -> `a)` -> `-`).
  - Separates numbered or uppercase headings from the body text.
  - Detects tabular rows with aligned columns, maps empty intermediate cells by horizontal column position (`\t\t`), and outputs tab-separated (`\t`) rows.
  - Leaves source code blocks and multiline shell commands (e.g., `sudo`, `docker`, `journalctl`, lines ending in `\`) untouched.
- **System-tray control (`ClipboardCleanerDaemon`):** Runs silently via `pythonw` with a tray icon to toggle **Active**, **Pause**, or **Quit**.

## Stack

- **Language:** Python 3.11+ (`uv`)
- **Libraries:** `pyperclip`, `pystray`, `Pillow`

## Local Setup

1. Clone the repository and install dependencies with `uv` (or `pip`):

```powershell
git clone https://github.com/MarwiVex/pdf-clipboard-cleaner.git
cd pdf-clipboard-cleaner
uv sync
```

*(Alternatively, with `pip`: `pip install pyperclip pystray pillow`)*

2. Run the daemon silently in the background from your Windows session:

```powershell
uv run pythonw pdf_clipboard_cleaner.pyw
```

*(Or directly by double-clicking `pdf_clipboard_cleaner.pyw` in File Explorer.)*

3. Run the unit tests:

```powershell
uv run pytest
```

## Credits & License

Created by **Roberto León Landeros** ([MarwiVex](https://github.com/MarwiVex)).  
Licensed under the [MIT License](./LICENSE).
