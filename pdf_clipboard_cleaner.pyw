"""Daemon silencioso en segundo plano para limpiar saltos de línea rotos de PDFs en el portapapeles."""

from __future__ import annotations

import re
import threading
import time
import pyperclip
import pystray
from PIL import Image, ImageDraw

POLL_INTERVAL_SEC = 0.15

_LIST_ITEM_RE = re.compile(
    r"^\s*(?:"
    r"[-*•●◦▪▫‣⁃–—]\s+"
    r"|(?:\d+(?:\.\d+)*[.)]|\(\d+\))\s+"
    r"|(?:[a-zA-Z][.)]|\([a-zA-Z]\))\s+"
    r"|(?:[¹²³⁴⁵⁶⁷⁸⁹⁰]+|\[\d+\])\s+"
    r")"
)
_DIVIDER_LINE_RE = re.compile(r"^\s*(?:[-–—_*═─]{3,}|(?:[-–—*]\s+){2,}[-–—*])\s*$")
_PAGE_HEADER_FOOTER_RE = re.compile(
    r"^\s*(?:"
    r"(?:p[áa]gina|p[áa]g\.?|page)\s+\d+(?:\s*(?:de|of|/)\s*\d+)?(?:\s*[-–—|·•:].*)?"
    r"|(?:[-–—]\s*)?\d+\s*(?:/|de|of)\s*\d+(?:\s*[-–—])?"
    r"|[-–—]\s*\d+\s*[-–—]"
    r"|.*\|.*(?:p[áa]g(?:ina)?\.?\s*\d+|page\s*\d+|issn\s*\d{4}(?:-\d{3,4})?|folio\b).*"
    r"|(?:folio\s+notarial|expediente|documento\s+confidencial)\b.*(?:\d+|confidencial|p[áa]g).*"
    r"|.*\|\s*folio\s+notarial\b.*"
    r"|doi:\s*10\.\d{4,9}/[-._;()/:A-Za-z0-9]+"
    r")\s*$",
    re.IGNORECASE,
)
_LIGATURES_RE = re.compile(r"[\ufb00-\ufb06]")
_LIGATURES_TABLE = str.maketrans(
    {
        "\ufb00": "ff",
        "\ufb01": "fi",
        "\ufb02": "fl",
        "\ufb03": "ffi",
        "\ufb04": "ffl",
        "\ufb05": "st",
        "\ufb06": "st",
        "\u00a0": " ",
        "\u2007": " ",
        "\u202f": " ",
        "\u2009": " ",
    }
)
_TRACKING_RE = re.compile(r"(?:\b[A-ZÁÉÍÓÚÜÑ]\s){2,}[A-ZÁÉÍÓÚÜÑ]\b")
_URL_OR_EMAIL_TOKEN_RE = re.compile(
    r"(?:https?://|www\.|@|/|\.(?:com|mx|org|net|edu|gob|io|gov|es|co|ar|cl|pe|html?|pdf|php|aspx?|log)(?:[/?#:]|$))",
    re.IGNORECASE,
)
_INCOMPLETE_URL_TOKEN_RE = re.compile(r"^(?:https?://|www\.)\S+[./_?&=]$", re.IGNORECASE)
_CLI_FLAG_TOKEN_RE = re.compile(r"^--?[a-zA-Z0-9][\w-]*-$")
_NUMBERED_HEADING_RE = re.compile(r"^(?:\d+(?:\s*\.\s*\d+)*\.?|[IVXLCDM]+\.)\s+")
_MULTILEVEL_SUBHEADING_RE = re.compile(r"^\d+(?:\.\d+)+\.?\s+[A-ZÁÉÍÓÚÜÑ]")
_AUTHOR_AFFILIATION_RE = re.compile(r".*[¹²³⁴⁵⁶⁷⁸⁹⁰].*\|.*[¹²³⁴⁵⁶⁷⁸⁹⁰].*")
_CAPTION_OR_SECTION_RE = re.compile(
    r"^(?:Tabla|Cuadro|Figura|Gr[áa]fica|Anexo|Ap[ée]ndice|Cl[áa]usula|Cap[íi]tulo|Secci[óo]n)\s+(?:\d+|[IVXLCDM]+|[A-Z]|PRIMERA|SEGUNDA|TERCERA|CUARTA|QUINTA|SEXTA|S[ÉE]PTIMA|OCTAVA|NOVENA|D[ÉE]CIMA)\b",
    re.IGNORECASE,
)
_COMPOUND_PREFIX_RE = re.compile(
    r"\b(?:l[íi]quido|te[óo]rico|f[íi]sico|químico|m[ée]dico|jur[íi]dico|econ[óo]mico|"
    r"pol[íi]tico|hist[óo]rico|t[ée]cnico|socio|costo|norte|sur|este|oeste|post|pre|anti|ex|vice|sub|"
    r"multi|health|exactly|single|double|cross|self|non|well|high|low|full|real|read|write|client|server|peer|zero)-$",
    re.IGNORECASE,
)
_PROSE_STOPWORDS = {
    "de", "del", "la", "las", "el", "los", "en", "y", "e", "o", "u", "a", "al",
    "con", "por", "para", "sin", "sobre", "entre", "hasta", "desde", "hacia",
    "según", "bajo", "ante", "tras", "que", "se", "un", "una", "unos", "unas",
    "su", "sus", "como", "más", "pero", "este", "esta", "estos", "estas", "ese",
    "esa", "son", "fue", "han", "ser", "of", "the", "in", "to", "for", "and",
    "or", "with", "on", "at", "by", "from", "as", "is", "are", "pp.", "p.",
    "vol.", "no.", "ed.", "et", "al.", "fig.", "eq.",
}
_SHELL_CMD_RE = re.compile(
    r"^\s*(?:[$#>]\s+)?(?:sudo|git|docker|kubectl|pip3?|uv|npm|npx|yarn|pnpm|curl|wget|"
    r"systemctl|journalctl|apt(?:-get)?|brew|chmod|chown|export|ssh|scp|tar|make|cmake|gcc|g\+\+|pytest|powershell|pwsh)\b"
)
_CODE_LINE_RE = re.compile(
    r"(?:^\s*(?:def |class |import |from \S+ import |function |const |let |var |return |#include\b|public |private |protected ))|"
    r"(?:^\s*(?:[$#>]\s+)?(?:sudo|git|docker|kubectl|pip3?|uv|npm|npx|yarn|pnpm|curl|wget|systemctl|journalctl|apt(?:-get)?|brew|chmod|chown|export|ssh|scp|tar|make|cmake|gcc|g\+\+|pytest|powershell|pwsh)\b)|"
    r"(?:[{};]\s*$)|(?:\\\s*$)|(?:=>)|(?:^\s*[a-zA-Z_]\w*\s*(?:=|\+=|-=|\*=)\s*[^=])|"
    r"(?:^\s*(?:if|elif|else|for|while|try|except|with)\b.*:\s*$)"
)


def _build_mojibake_map() -> dict[str, str]:
    """Construye tabla de secuencias UTF-8 mal decodificadas como CP1252/Latin-1."""
    mapping: dict[str, str] = {
        "â€œ": "“",
        "â€\x9d": "”",
        "â€”": "—",
        "â€“": "–",
        "â€˜": "‘",
        "â€™": "’",
        "â€¦": "…",
        "â€¢": "•",
        "Ã\xad": "í",
        "Ã\x8d": "Í",
    }
    for codepoint in range(0x00A0, 0x0100):
        ch = chr(codepoint)
        utf8_bytes = ch.encode("utf-8")
        try:
            garbled = utf8_bytes.decode("cp1252")
            if len(garbled) >= 2:
                mapping[garbled] = ch
        except UnicodeDecodeError:
            pass
    return mapping


_MOJIBAKE_MAP = _build_mojibake_map()
_MOJIBAKE_SIGNAL_RE = re.compile(r"(?:Ã.|Â[\xa0-\xff]|â€|(?<=[A-ZÁÉÍÓÚÑ])Ã (?=[A-ZÁÉÍÓÚÑ]{2,})|(?<=[A-Za-záéíóúñ])Ã(?=[a-záéíóúñ]))")


def _fix_mojibake(text: str) -> str:
    """Repara texto UTF-8 decodificado erróneamente como Windows-1252/Latin-1 (incluyendo bytes truncados)."""
    if "Ã" not in text and "Â" not in text and "â€" not in text:
        return text
    fixed = text
    # Reemplazar primero secuencias de 3 caracteres (puntuación tipográfica â€œ, â€”, etc.) y luego de 2 caracteres
    for bad in sorted(_MOJIBAKE_MAP, key=len, reverse=True):
        if bad in fixed:
            fixed = fixed.replace(bad, _MOJIBAKE_MAP[bad])
    # Comilla de cierre truncada: â€ seguida de fin de palabra/espacio/puntuación (cuando se perdió \x9d)
    fixed = re.sub(r"(?<=\S)â€(?=\s|[.,;:!?)}\]]|$)", "”", fixed)
    # 'Í' mayúscula cuyo segundo byte (\x8d) fue convertido en espacio dentro de una palabra en mayúsculas (ej. 'CAPÃ TULO')
    fixed = re.sub(r"(?<=[A-ZÁÉÍÓÚÜÑ])Ã (?=[A-ZÁÉÍÓÚÜÑ]{2,})", "Í", fixed)
    # 'í' minúscula cuyo segundo byte (\xad soft-hyphen) fue eliminado al copiar (ej. 'hÃbridos', 'BoletÃn')
    fixed = re.sub(r"(?<=[A-Za-záéíóúüñ])Ã(?=[a-záéíóúüñ])", "í", fixed)
    return fixed


def _is_code_block(lines: list[str]) -> bool:
    """Detecta si un bloque de líneas corresponde genuinamente a código fuente."""
    if len(lines) < 2:
        return False
    code_hits = sum(1 for ln in lines if _CODE_LINE_RE.search(ln))
    if code_hits == 0:
        return False
    list_hits = sum(1 for ln in lines if _LIST_ITEM_RE.match(ln))
    if list_hits > 0 and code_hits < max(2, len(lines) * 0.5):
        return False
    indented_hits = sum(
        1 for ln in lines if re.match(r"^(?:\s{4,}|\t)", ln) and not _LIST_ITEM_RE.match(ln)
    )
    return code_hits >= max(2, len(lines) * 0.35) or (
        code_hits >= 1 and indented_hits >= max(2, len(lines) * 0.5)
    )


def _is_uppercase_heading(line: str) -> bool:
    """Detecta títulos en mayúsculas, subtítulos multinivel ('1.1. ...'), autores o títulos de tabla."""
    stripped = line.strip()
    if not stripped:
        return False
    if _AUTHOR_AFFILIATION_RE.match(stripped):
        return True
    if _CAPTION_OR_SECTION_RE.match(stripped) and len(stripped) <= 95:
        if stripped.upper().startswith(("TABLA ", "CUADRO ", "FIGURA ", "GRÁFICA ", "GRAFICA ")) or not stripped.endswith("."):
            return True
    if _MULTILEVEL_SUBHEADING_RE.match(stripped) and len(stripped) <= 80 and not stripped.endswith((".", ",", ";", "-")):
        return True
    letters = [ch for ch in stripped if ch.isalpha()]
    if len(letters) < 3:
        return False
    upper_ratio = sum(1 for ch in letters if ch.isupper()) / len(letters)
    if _NUMBERED_HEADING_RE.match(stripped) and upper_ratio >= 0.75:
        return True
    if upper_ratio >= 0.90 and len(stripped) <= 85 and not stripped.endswith((",", ";")):
        words = stripped.split()
        if 1 <= len(words) <= 12:
            return True
    return False


def _is_valid_table_cells(cols: list[str], max_words_per_cell: int = 6, max_avg_words: float = 4.0) -> bool:
    """Verifica que una lista de celdas candidatas no tenga artefactos propios de prosa partida."""
    if len(cols) < 2:
        return False
    for c in cols:
        low = c.lower()
        if low in _PROSE_STOPWORDS:
            return False
        if c.endswith((",", ";")) or c.count("(") != c.count(")") or c.count("[") != c.count("]"):
            return False
    word_counts = [len(c.split()) for c in cols]
    if max(word_counts) > max_words_per_cell or (sum(word_counts) / len(cols)) > max_avg_words:
        return False
    return True


_LVL1_LIST_RE = re.compile(r"^(?:\d+(?:\.\d+)*[.)]|\(\d+\))\s+")
_LVL2_LIST_RE = re.compile(r"^(?:[a-zA-Z][.)]|\([a-zA-Z]\))\s+")
_LVL3_LIST_RE = re.compile(r"^[-*•●◦▪▫‣⁃–—]\s+")


def _is_indented_code_line(raw_line: str) -> bool:
    """Detecta una línea individual de código o comando de terminal indentada con 4+ espacios o tabulador."""
    if not re.match(r"^(?:\s{4,}|\t)", raw_line):
        return False
    stripped = raw_line.strip()
    if _LIST_ITEM_RE.match(stripped):
        return False
    return bool(_CODE_LINE_RE.search(raw_line) or _SHELL_CMD_RE.match(raw_line))


def _split_table_columns_with_spans(raw_line: str) -> list[tuple[str, int]] | None:
    """Si la línea tiene estructura real de columnas tabulares, retorna [(texto_celda, posicion_inicio)]."""
    stripped = raw_line.strip()
    if (
        not stripped
        or _DIVIDER_LINE_RE.match(stripped)
        or _TRACKING_RE.search(stripped)
        or _LIST_ITEM_RE.match(stripped)
        or _is_uppercase_heading(stripped)
        or _is_indented_code_line(raw_line)
        or stripped.endswith(("-", "\\"))
    ):
        return None

    # Caso 1: Separación estándar de tabla (3+ espacios o tabulador)
    if "\t" in stripped:
        cols = [re.sub(r"[ \t]{2,}", " ", c.strip()) for c in stripped.split("\t")]
        non_empty = [c for c in cols if c]
        if _is_valid_table_cells(non_empty):
            return [(c, idx) for idx, c in enumerate(cols)]
    else:
        spans = [
            (re.sub(r" {2,}", " ", m.group(0).strip()), m.start())
            for m in re.finditer(r"\S+(?: {1,2}\S+)*", stripped)
        ]
        cols = [c for c, _ in spans if c]
        if _is_valid_table_cells(cols):
            word_counts = [len(c.split()) for c in cols]
            has_numeric_or_symbol = any(re.search(r"[\d=<>%$+-]", c) for c in cols)
            if all(w == 1 for w in word_counts) and not has_numeric_or_symbol and len(cols) >= 4:
                cap_ratio = sum(1 for c in cols if c[0].isupper()) / len(cols)
                if cap_ratio >= 0.75:
                    return spans
            else:
                return spans

    # Caso 2: Fallback a separación muy ancha (6+ espacios), ej. bloques de firmas con 3 espacios entre palabras
    if re.search(r" {6,}", stripped):
        wide_spans = [
            (re.sub(r"[ \t]{2,}", " ", m.group(0).strip()), m.start())
            for m in re.finditer(r"\S+(?: {1,5}\S+)*", stripped)
        ]
        wide_cols = [c for c, _ in wide_spans if c]
        if _is_valid_table_cells(wide_cols, max_words_per_cell=6, max_avg_words=4.5):
            return wide_spans

    return None


def _detect_table_lines(raw_lines: list[str]) -> dict[int, list[str]]:
    """Identifica índices de líneas que forman una tabla o bloque de firmas y alinea celdas vacías por columna."""
    candidates: dict[int, list[tuple[str, int]]] = {}
    for i, ln in enumerate(raw_lines):
        spans = _split_table_columns_with_spans(ln)
        if spans is not None:
            candidates[i] = spans
    if not candidates:
        return {}

    confirmed_indices: list[int] = []
    for i in sorted(candidates):
        spans = candidates[i]
        if (i - 1) in candidates or (i + 1) in candidates or len(spans) >= 3 or re.search(r" {6,}|\t+", raw_lines[i].strip()):
            confirmed_indices.append(i)

    if not confirmed_indices:
        return {}

    # Agrupar filas contiguas para alinear celdas vacías respecto al encabezado de la tabla
    blocks: list[list[int]] = []
    for idx in confirmed_indices:
        if not blocks or idx != blocks[-1][-1] + 1:
            blocks.append([idx])
        else:
            blocks[-1].append(idx)

    result: dict[int, list[str]] = {}
    for block in blocks:
        max_cols = max(len(candidates[i]) for i in block)
        ref_idx = next((i for i in block if len(candidates[i]) == max_cols), block[0])
        ref_starts = [pos for _, pos in candidates[ref_idx]]

        for i in block:
            spans = candidates[i]
            if len(block) >= 2 and max_cols >= 3 and len(spans) < max_cols and "\t" not in raw_lines[i]:
                aligned = [""] * max_cols
                min_col = 0
                for cell_idx, (cell_text, pos) in enumerate(spans):
                    remaining_cells = len(spans) - cell_idx - 1
                    max_col = max_cols - remaining_cells - 1
                    if cell_idx == 0 and pos == 0:
                        best_col = 0
                    else:
                        best_col = min(
                            range(min_col, max_col + 1),
                            key=lambda c: abs(pos - ref_starts[c]),
                        )
                    aligned[best_col] = cell_text
                    min_col = best_col + 1
                result[i] = aligned
            else:
                result[i] = [c for c, _ in spans]
    return result


def _collapse_tracking(text: str) -> str:
    """Colapsa secuencias de letras con tracking (ej. '1 .  A N Á L I S I S  D E' -> '1. ANÁLISIS DE')."""
    if not _TRACKING_RE.search(text):
        return text
    segments = re.split(r"[ \t]{2,}", text.strip())
    collapsed = [
        re.sub(r"(?<=\b[A-ZÁÉÍÓÚÜÑ])\s+(?=[A-ZÁÉÍÓÚÜÑ]\b)", "", seg)
        for seg in segments
        if seg
    ]
    joined = " ".join(collapsed)
    return re.sub(r"^(\d+(?:\s*\.\s*\d+)*)\s*\.", lambda m: re.sub(r"\s+", "", m.group(0)), joined)


def _join_mode(prev_line: str, next_line: str) -> str:
    """Retorna el modo de unión entre dos líneas: 'none', 'direct', 'keep_hyphen', 'drop_hyphen' o 'space'."""
    prev = prev_line.rstrip()
    nxt = next_line.lstrip()
    if not prev or not nxt:
        return "none"
    if "\t" in prev or "\t" in nxt:
        return "none"
    # Si prev termina en rango numérico partido (ej. '25-\n52.'), unir antes de evaluar _LIST_ITEM_RE
    if re.search(r"\b\d+-$", prev) and re.match(r"^\d+", nxt):
        return "keep_hyphen"
    if _LIST_ITEM_RE.match(nxt) or _CAPTION_OR_SECTION_RE.match(nxt):
        return "none"

    prev_last_tok = prev.split()[-1]
    nxt_first_tok = nxt.split()[0]

    # 0. URL incompleta cortada justo en un punto o barra (ej. 'https://repositorio-academico-ug.\nedu.mx/...')
    if _INCOMPLETE_URL_TOKEN_RE.match(prev_last_tok) and re.match(r"^[a-zA-Z0-9][\w.-]*(?:/|\.[a-z]{2,})", nxt_first_tok):
        return "direct"

    # 1. Evaluar cortes con guion al final de línea (incluso dentro de títulos en mayúsculas)
    if prev.endswith("-"):
        # Flags de terminal / CLI (ej. '--enable-\nmpfr-strict')
        if _CLI_FLAG_TOKEN_RE.match(prev_last_tok):
            return "keep_hyphen"
        # URLs, dominios, rutas con '/' y correos
        if (
            _URL_OR_EMAIL_TOKEN_RE.search(prev_last_tok)
            or _URL_OR_EMAIL_TOKEN_RE.search(nxt_first_tok)
        ) and "\\" not in prev_last_tok and "\\" not in nxt_first_tok:
            return "keep_hyphen"
        # Códigos alfanuméricos, rangos numéricos, siglas con dígitos o modelos (ej. B-14, 25-52, RTX-9000, A100-Pro, IPC-Core)
        if re.search(r"\b(?:[A-ZÁÉÍÓÚÜÑ]{1,4}|\d+|\w*\d\w*)-$", prev) and (
            re.match(r"^\d+", nxt) or re.match(r"^[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]", nxt)
        ):
            return "keep_hyphen"
        # Compuestos léxicos conocidos (ej. líquido-aire, teórico-práctico)
        if _COMPOUND_PREFIX_RE.search(prev) and re.match(r"^[a-záéíóúüñ]{2,}", nxt):
            return "keep_hyphen"
        # Corte silábico en palabras todo en MAYÚSCULAS (ej. PENALIZA-\nCIONES -> PENALIZACIONES)
        if re.search(r"[A-ZÁÉÍÓÚÜÑ]{2}-$", prev) and re.match(r"^[A-ZÁÉÍÓÚÜÑ]{2,}\b", nxt):
            return "drop_hyphen"
        # Corte silábico estándar en minúsculas o rutas Windows partidas (ej. morato-\nrio, proyec-\nto_caos)
        if re.search(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{2}-$", prev) and re.match(r"^[a-záéíóúüñ]{2,}", nxt):
            return "drop_hyphen"

    # 2. Si prev o nxt es un título/encabezado completo (sin guion pendiente), mantener salto de línea
    if _is_uppercase_heading(prev) or _is_uppercase_heading(nxt):
        return "none"

    # 3. Si prev termina en puntuación de cierre de oración, no unir con la línea siguiente
    if prev[-1] in ".!?:;\"”»)]":
        return "none"

    # 4. Cualquier otro salto de línea dentro del mismo párrafo es un corte forzado de margen PDF
    return "space"


def _is_broken_join(prev_line: str, next_line: str) -> bool:
    """Determina si el salto entre prev_line y next_line es un corte artificial de PDF."""
    return _join_mode(prev_line, next_line) != "none"


def _normalize_pdf_line(line: str, table_cols: list[str] | None = None) -> str:
    """Expande ligaduras, normaliza tabuladores, colapsa tracking y limpia espacios."""
    expanded = line.translate(_LIGATURES_TABLE)
    expanded = re.sub(r"\u00ad\s*$", "-", expanded)
    expanded = expanded.replace("\u00ad", "")
    expanded = re.sub(r"(?<=[A-Za-zÁÉÍÓÚÜÑáéíóúüñ])[\u2010\u2011]\s*$", "-", expanded)
    expanded = expanded.strip()
    if table_cols is not None:
        clean_cols = [re.sub(r"[ \t]{2,}", " ", c.translate(_LIGATURES_TABLE).strip()) for c in table_cols]
        return "\t".join(clean_cols)
    expanded = expanded.replace("\t", " ")
    if _TRACKING_RE.search(expanded):
        expanded = _collapse_tracking(expanded)
    return re.sub(r" {2,}", " ", expanded)


def _apply_join(prev: str, ln: str, mode: str) -> str:
    """Une dos líneas según el modo indicado por _join_mode."""
    if mode in ("keep_hyphen", "direct"):
        return prev + ln
    if mode == "drop_hyphen":
        return prev[:-1] + ln
    return f"{prev} {ln}"


def _apply_nested_list_indentation(paragraphs: list[str]) -> list[str]:
    """Aplica sangría jerárquica (0, 4 y 8 espacios) cuando detecta listas multinivel (1. -> a) -> -)."""
    has_lvl1 = False
    has_lvl2 = False
    out_paragraphs: list[str] = []
    for para in paragraphs:
        lines = para.split("\n")
        if _is_code_block(lines):
            out_paragraphs.append(para)
            continue
        new_lines: list[str] = []
        for ln in lines:
            if "\t" in ln or re.match(r"^(?:\s{4,}|\t)", ln):
                new_lines.append(ln)
                continue
            stripped = ln.strip()
            if _is_uppercase_heading(stripped):
                has_lvl1 = False
                has_lvl2 = False
                new_lines.append(stripped)
            elif _LVL1_LIST_RE.match(stripped):
                has_lvl1 = True
                has_lvl2 = False
                new_lines.append(stripped)
            elif _LVL2_LIST_RE.match(stripped):
                if has_lvl1:
                    has_lvl2 = True
                    new_lines.append("    " + stripped)
                else:
                    new_lines.append(stripped)
            elif _LVL3_LIST_RE.match(stripped):
                if has_lvl1 and has_lvl2:
                    new_lines.append("        " + stripped)
                elif has_lvl1:
                    new_lines.append("    " + stripped)
                else:
                    new_lines.append(stripped)
            else:
                has_lvl1 = False
                has_lvl2 = False
                new_lines.append(stripped)
        out_paragraphs.append("\n".join(new_lines))
    return out_paragraphs


def clean_pdf_text(text: str) -> tuple[str, bool]:
    """Limpia texto copiado de PDFs conservando párrafos reales, listas, tablas y bloques de código.

    Retorna (texto_resultado, fue_modificado).
    """
    if not text or (
        "\n" not in text
        and "\r" not in text
        and "\t" not in text
        and not _LIGATURES_RE.search(text)
        and not _TRACKING_RE.search(text)
        and not _MOJIBAKE_SIGNAL_RE.search(text)
    ):
        return text, False

    raw_normalized = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x0c", "\n")
    normalized = _fix_mojibake(raw_normalized)
    paragraphs = re.split(r"\n[ \t]*\n+", normalized)

    # Verificar si hay al menos una señal clara de texto de PDF antes de modificar nada
    total_broken_signals = 1 if normalized != raw_normalized else 0
    for para in paragraphs:
        lines = [ln for ln in para.split("\n") if ln.strip()]
        if _is_code_block(lines):
            continue
        if _LIGATURES_RE.search(para) or _TRACKING_RE.search(para):
            total_broken_signals += 1
        table_map = _detect_table_lines(lines)
        if table_map:
            total_broken_signals += 1
        filtered_lines: list[str] = []
        for idx, ln in enumerate(lines):
            if _PAGE_HEADER_FOOTER_RE.match(ln) or _DIVIDER_LINE_RE.match(ln):
                total_broken_signals += 1
            elif _is_indented_code_line(ln):
                filtered_lines.append(ln.rstrip())
            else:
                if "\t" in ln or re.search(r" {2,}", ln.strip()):
                    total_broken_signals += 1
                filtered_lines.append(_normalize_pdf_line(ln, table_cols=table_map.get(idx)))
        for i in range(len(filtered_lines) - 1):
            if _is_broken_join(filtered_lines[i], filtered_lines[i + 1]):
                total_broken_signals += 1

    if total_broken_signals == 0:
        return text, False

    cleaned_paragraphs: list[str] = []
    for para in paragraphs:
        raw_lines = [ln for ln in para.split("\n") if ln.strip()]
        if not raw_lines:
            continue
        if _is_code_block(raw_lines):
            cleaned_paragraphs.append(para)
            continue

        # Filtrar primero encabezados/pies y divisores antes de detectar tablas
        kept_lines = [
            ln for ln in raw_lines if not (_PAGE_HEADER_FOOTER_RE.match(ln) or _DIVIDER_LINE_RE.match(ln))
        ]
        if not kept_lines:
            continue

        table_map = _detect_table_lines(kept_lines)
        merged_lines: list[str] = []
        prev_was_code_line = False
        for idx, raw_ln in enumerate(kept_lines):
            is_code_ln = idx not in table_map and (
                _is_indented_code_line(raw_ln)
                or (prev_was_code_line and re.match(r"^(?:\s{4,}|\t)", raw_ln) and not _LIST_ITEM_RE.match(raw_ln))
            )
            if is_code_ln:
                merged_lines.append(raw_ln.rstrip())
                prev_was_code_line = True
                continue
            prev_was_code_line = False

            ln = _normalize_pdf_line(raw_ln, table_cols=table_map.get(idx))
            if not ln:
                continue
            if not merged_lines:
                merged_lines.append(ln)
                continue

            prev = merged_lines[-1]
            if re.match(r"^(?:\s{4,}|\t)", prev) or prev.rstrip().endswith("\\"):
                merged_lines.append(ln)
                continue

            mode = _join_mode(prev, ln)
            if mode != "none":
                merged_lines[-1] = _apply_join(prev, ln, mode)
            else:
                merged_lines.append(ln)

        if merged_lines:
            cleaned_paragraphs.append("\n".join(merged_lines))

    # Reconstruir palabras/oraciones cortadas por un salto de página que dejó párrafos separados
    final_paragraphs: list[str] = []
    for para_text in cleaned_paragraphs:
        if not final_paragraphs:
            final_paragraphs.append(para_text)
            continue
        prev_lines = final_paragraphs[-1].split("\n")
        curr_lines = para_text.split("\n")
        if not _is_code_block(prev_lines) and not _is_code_block(curr_lines):
            cross_mode = _join_mode(prev_lines[-1], curr_lines[0])
            is_broken_sentence_across_gap = (
                cross_mode == "space"
                and "\t" not in prev_lines[-1]
                and "\t" not in curr_lines[0]
                and not _is_uppercase_heading(prev_lines[-1])
                and not _is_uppercase_heading(curr_lines[0])
                and not _LIST_ITEM_RE.match(curr_lines[0])
                and (curr_lines[0][0].islower() or prev_lines[-1].endswith(","))
            )
            if cross_mode in ("drop_hyphen", "keep_hyphen", "direct") or is_broken_sentence_across_gap:
                prev_lines[-1] = _apply_join(prev_lines[-1], curr_lines[0], cross_mode)
                final_paragraphs[-1] = "\n".join(prev_lines + curr_lines[1:])
                continue
        final_paragraphs.append(para_text)

    final_paragraphs = _apply_nested_list_indentation(final_paragraphs)
    result = "\n\n".join(final_paragraphs)
    if result == raw_normalized:
        return text, False
    return result, True


def _create_tray_icon_image(active: bool) -> Image.Image:
    """Genera un icono discreto para la bandeja del sistema (verde/azul activo, gris pausado)."""
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    bg_color = (16, 145, 115, 255) if active else (110, 115, 125, 255)
    draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=bg_color)

    # Hoja/documento estilizada
    draw.rounded_rectangle((17, 14, 47, 50), radius=4, fill=(245, 248, 250, 255))
    line_color = bg_color
    draw.rectangle((22, 22, 42, 25), fill=line_color)
    draw.rectangle((22, 30, 42, 33), fill=line_color)
    draw.rectangle((22, 38, 35, 41), fill=line_color)
    return img


class ClipboardCleanerDaemon:
    """Monitor de portapapeles con icono de bandeja para pausar/reanudar."""

    def __init__(self) -> None:
        self.active = True
        self._stop_event = threading.Event()
        self._last_seen: str | None = None
        self.icon: pystray.Icon | None = None

    def _monitor_loop(self) -> None:
        try:
            self._last_seen = pyperclip.paste()
        except Exception:
            self._last_seen = None

        while not self._stop_event.is_set():
            if self.active:
                try:
                    current = pyperclip.paste()
                    if isinstance(current, str) and current != self._last_seen:
                        cleaned, changed = clean_pdf_text(current)
                        if changed:
                            self._last_seen = cleaned
                            pyperclip.copy(cleaned)
                        else:
                            self._last_seen = current
                except Exception:
                    pass
            self._stop_event.wait(POLL_INTERVAL_SEC)

    def _set_active(self, state: bool) -> None:
        self.active = state
        if self.icon is not None:
            self.icon.icon = _create_tray_icon_image(state)
            self.icon.title = (
                "PDF Clipboard Cleaner (Activo)" if state else "PDF Clipboard Cleaner (Pausado)"
            )
            self.icon.update_menu()

    def _on_activate(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        self._set_active(True)

    def _on_pause(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        self._set_active(False)

    def _on_quit(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        self._stop_event.set()
        icon.stop()

    def run(self) -> None:
        worker = threading.Thread(target=self._monitor_loop, daemon=True)
        worker.start()

        menu = pystray.Menu(
            pystray.MenuItem("Activo", self._on_activate, checked=lambda _: self.active),
            pystray.MenuItem("Pausar", self._on_pause, checked=lambda _: not self.active),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Salir", self._on_quit),
        )
        self.icon = pystray.Icon(
            "pdf_clipboard_cleaner",
            _create_tray_icon_image(True),
            "PDF Clipboard Cleaner (Activo)",
            menu,
        )
        self.icon.run()


if __name__ == "__main__":
    ClipboardCleanerDaemon().run()
