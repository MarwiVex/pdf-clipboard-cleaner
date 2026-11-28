# PDF Clipboard Cleaner

[English Version](./README.md)

Daemon ligero en segundo plano para Windows con icono en la bandeja del sistema que monitorea el portapapeles y limpia automáticamente los artefactos de formato al copiar texto desde archivos PDF, sin alterar texto normal ni bloques de código.

## Funcionalidades principales

- **Unión inteligente de palabras partidas (`clean_pdf_text`):** Reconstruye palabras cortadas por guion tanto en minúsculas como en mayúsculas (`morato-\nrio` -> `moratorio`, `PENALIZA-\nCIONES` -> `PENALIZACIONES`), incluso cuando el corte ocurre entre saltos de página o columna.
- **Conservación de guiones válidos:** Mantiene intactos los guiones en URLs, dominios, correos electrónicos, flags de terminal (`--enable-mpfr-strict`), códigos alfanuméricos (`B-14`, `RTX-9000`), rangos numéricos (`25-52`) y prefijos compuestos (`líquido-aire`).
- **Normalización de ligaduras, Mojibake y espaciado:** Repara codificación UTF-8/Windows-1252 corrupta (`CAPÃ TULO` -> `CAPÍTULO`, `â€œhÃbridosâ€` -> `“híbridos”`, `PÃ¡g.` -> `Pág.`), expande ligaduras tipográficas Unicode (`ﬁ`, `ﬂ`, `ﬀ`, `ﬃ`, `ﬄ`, `ﬅ`, `ﬆ`), resuelve guiones suaves (`\u00ad`), convierte tabuladores en espacios fuera de tablas o código y colapsa texto con *tracking* expandido (`A N Á L I S I S` -> `ANÁLISIS`).
- **Filtrado de encabezados, pies y divisores:** Descarta marcadores repetitivos de página (`Página X de Y`, `Page X of Y`, `ISSN`, `DOI:`, `Folio Notarial`) y líneas divisorias (`---`, `— — —`) incrustadas en la selección.
- **Preservación de estructura:**
  - Mantiene saltos de párrafo reales (`\n\n`), listas con viñetas, numeradas o incisos (`•`, `1.`, `a)`), notas al pie (`¹`, `[1]`) y sangría jerárquica (`0`, `4` y `8` espacios) en listas anidadas multinivel (`1.` -> `a)` -> `-`).
  - Separa títulos numerados o en mayúsculas del primer párrafo.
  - Detecta filas tabulares con columnas alineadas, conserva celdas vacías intermedias por posición horizontal de columna (`\t\t`) y las convierte a formato separado por tabuladores (`\t`).
  - Deja intactos los bloques de código fuente y comandos de terminal multilínea (`sudo`, `docker`, `journalctl`, líneas terminadas en `\`).
- **Control en la bandeja del sistema (`ClipboardCleanerDaemon`):** Se ejecuta de forma silenciosa con `pythonw` y ofrece menú en el tray para alternar entre **Activo**, **Pausar** y **Salir**.

## Stack

- **Lenguaje:** Python 3.11+ (`uv`)
- **Librerías:** `pyperclip`, `pystray`, `Pillow`

## Configuración local

1. Clona el repositorio e instala las dependencias con `uv` (o `pip`):

```powershell
git clone https://github.com/MarwiVex/pdf-clipboard-cleaner.git
cd pdf-clipboard-cleaner
uv sync
```

*(Alternativamente con `pip`: `pip install pyperclip pystray pillow`)*

2. Ejecuta el daemon en segundo plano desde tu sesión de Windows:

```powershell
uv run pythonw pdf_clipboard_cleaner.pyw
```

*(O directamente haciendo doble clic sobre `pdf_clipboard_cleaner.pyw` en el Explorador de archivos.)*

3. Ejecuta las pruebas unitarias:

```powershell
uv run pytest
```

## Créditos y Licencia

Creado por **Roberto León Landeros** ([MarwiVex](https://github.com/MarwiVex)).  
Publicado bajo la [Licencia MIT](./LICENSE).
