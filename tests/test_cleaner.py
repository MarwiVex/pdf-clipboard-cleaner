"""Unit tests for pdf_clipboard_cleaner."""

from __future__ import annotations

import importlib.machinery
import importlib.util
from pathlib import Path
import unittest

_MODULE_PATH = Path(__file__).resolve().parent.parent / "pdf_clipboard_cleaner.pyw"
_LOADER = importlib.machinery.SourceFileLoader("pdf_clipboard_cleaner", str(_MODULE_PATH))
_SPEC = importlib.util.spec_from_loader("pdf_clipboard_cleaner", _LOADER)
assert _SPEC is not None
_MOD = importlib.util.module_from_spec(_SPEC)
_LOADER.exec_module(_MOD)

clean_pdf_text = _MOD.clean_pdf_text


class TestPdfClipboardCleaner(unittest.TestCase):
    def test_dehyphenation_lowercase_and_uppercase(self) -> None:
        raw = "4. CLÁUSULA DE PENALIZA-\n\tCIONES\n\ta)\tInterés morato-\n\t\trio mensual."
        cleaned, changed = clean_pdf_text(raw)
        self.assertTrue(changed)
        self.assertEqual(
            cleaned,
            "4. CLÁUSULA DE PENALIZACIONES\na) Interés moratorio mensual.",
        )

    def test_alphanumeric_codes_and_compounds(self) -> None:
        raw = "Ver Apéndice B-\n14, índice IPC-\nCore y sistema líquido-\naire a -15 °C."
        cleaned, changed = clean_pdf_text(raw)
        self.assertTrue(changed)
        self.assertEqual(
            cleaned,
            "Ver Apéndice B-14, índice IPC-Core y sistema líquido-aire a -15 °C.",
        )

    def test_urls_emails_and_cli_flags(self) -> None:
        raw = (
            "Flag --enable-\nmpfr-strict y guía https://repositorio-academico-ug.\n"
            "edu.mx/publicaciones/2026/manual-de-\nsimulacion-numerica.pdf o "
            "info@empresa-\ntecnologica.mx."
        )
        cleaned, changed = clean_pdf_text(raw)
        self.assertTrue(changed)
        self.assertEqual(
            cleaned,
            "Flag --enable-mpfr-strict y guía "
            "https://repositorio-academico-ug.edu.mx/publicaciones/2026/manual-de-simulacion-numerica.pdf "
            "o info@empresa-tecnologica.mx.",
        )

    def test_ligatures_and_tracking(self) -> None:
        raw = "1 .   A N Á L I S I S   D E   R I E S G O S\nLas \ufb01guras y el \ufb02ujo."
        cleaned, changed = clean_pdf_text(raw)
        self.assertTrue(changed)
        self.assertEqual(cleaned, "1. ANÁLISIS DE RIESGOS\nLas figuras y el flujo.")

    def test_headers_footers_and_dividers_removed(self) -> None:
        raw = (
            "CONGRESO INTERNACIONAL | ISSN 2994-8810\n"
            "Documento Técnico | Pág. 1 de 3\n"
            "DOI: 10.1109/ISCI.2026.94821\n"
            "— — —\n"
            "Sin embargo, el texto interrum-\n"
            "Documento Técnico | Pág. 2 de 3\n"
            "pe el flujo normal."
        )
        cleaned, changed = clean_pdf_text(raw)
        self.assertTrue(changed)
        self.assertEqual(cleaned, "Sin embargo, el texto interrumpe el flujo normal.")

    def test_table_rows_preserved(self) -> None:
        raw = (
            "Tabla 1: Comparativa\n"
            "Arquitectura       Precisión      Consumo\n"
            "IEEE-754 Single    32-bit         120 W\n"
            "GNU MPFR           256-bit        210 W"
        )
        cleaned, changed = clean_pdf_text(raw)
        self.assertTrue(changed)
        self.assertEqual(
            cleaned,
            "Tabla 1: Comparativa\n"
            "Arquitectura\tPrecisión\tConsumo\n"
            "IEEE-754 Single\t32-bit\t120 W\n"
            "GNU MPFR\t256-bit\t210 W",
        )

    def test_code_block_untouched(self) -> None:
        raw = "def calcular(x):\n    y = x * 2\n    return y"
        cleaned, changed = clean_pdf_text(raw)
        self.assertFalse(changed)
        self.assertEqual(cleaned, raw)

    def test_mojibake_repair_and_corrupted_header_removal(self) -> None:
        raw = (
            "BoletÃn TÃ©cnico de IngenierÃa | PÃ¡g. 12 de 45\n"
            "CAPÃ TULO 4 â€” SISTEMAS\n"
            "Los modelos â€œhÃbridosâ€ operan con alta e\ufb01ciencia."
        )
        cleaned, changed = clean_pdf_text(raw)
        self.assertTrue(changed)
        self.assertEqual(
            cleaned,
            "CAPÍTULO 4 — SISTEMAS\nLos modelos “híbridos” operan con alta eficiencia.",
        )

    def test_multiline_shell_commands_with_backslash(self) -> None:
        raw = (
            "Para ajustar el kernel ejecute:\n\n"
            "    sudo sysctl -w vm.max_map_count=262144 && \\\n"
            "        journalctl -u docker.service --no-pager"
        )
        cleaned, changed = clean_pdf_text(raw)
        # El bloque de comando debe conservar sus 4 y 8 espacios y su salto de línea tras '\'
        self.assertIn(
            "    sudo sysctl -w vm.max_map_count=262144 && \\\n"
            "        journalctl -u docker.service --no-pager",
            cleaned,
        )

    def test_table_empty_middle_cell_alignment(self) -> None:
        raw = (
            "Concepto                  2024        2025        2026 (Est.)\n"
            "Ingresos Operativos       $45,000     $52,000     $61,000\n"
            "Gastos Extraordinarios    $8,500                  $12,000"
        )
        cleaned, changed = clean_pdf_text(raw)
        self.assertTrue(changed)
        self.assertEqual(
            cleaned,
            "Concepto\t2024\t2025\t2026 (Est.)\n"
            "Ingresos Operativos\t$45,000\t$52,000\t$61,000\n"
            "Gastos Extraordinarios\t$8,500\t\t$12,000",
        )

    def test_nested_list_three_levels_indentation(self) -> None:
        raw = (
            "1. Arquitectura multi-\nthreaded de alto rendimiento:\n"
            "a) Procesamiento par-\nticionado por nodos:\n"
            "- Mecanismo de health-\ncheck activo.\n"
            "- Entrega con garantía exactly-\nonce."
        )
        cleaned, changed = clean_pdf_text(raw)
        self.assertTrue(changed)
        self.assertEqual(
            cleaned,
            "1. Arquitectura multi-threaded de alto rendimiento:\n"
            "    a) Procesamiento particionado por nodos:\n"
            "        - Mecanismo de health-check activo.\n"
            "        - Entrega con garantía exactly-once.",
        )


if __name__ == "__main__":
    unittest.main()
