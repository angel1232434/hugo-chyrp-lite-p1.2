#!/usr/bin/env python3
"""Pruebas unitarias para las funciones puras de tools/migrar.py."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from migrar import etiquetas_json, fecha_chyrp, transformar, transformar_pagina


class TestMigrar(unittest.TestCase):
    def test_etiquetas_vacias(self):
        self.assertEqual(etiquetas_json([]), "a:0:{}")

    def test_etiquetas_varias(self):
        self.assertEqual(
            etiquetas_json(["hugo", "sql"]),
            'a:2:{s:4:"hugo";s:4:"hugo";s:3:"sql";s:3:"sql";}',
        )

    def test_fecha_chyrp(self):
        self.assertEqual(fecha_chyrp("2026-10-27"), "2026-10-27 00:00:00")

    def test_transformar_publica(self):
        entrada = {
            "slug": "hola-hugo",
            "title": "Hola, Hugo",
            "date": "2026-10-27",
            "tags": ["hugo", "static"],
            "draft": False,
            "body": "Contenido **Markdown**",
        }
        post, attrs = transformar(entrada, user_id=1)
        self.assertEqual(post[0], "text")
        self.assertEqual(post[1], "hola-hugo")
        self.assertEqual(post[4], "public")
        self.assertEqual(post[6], "2026-10-27 00:00:00")
        self.assertEqual(post[7], "1000-01-01 00:00:00")
        self.assertEqual(attrs["title"], "Hola, Hugo")
        self.assertEqual(attrs["body"], "Contenido **Markdown**")
        self.assertIn('"static"', attrs["tags"])

    def test_transformar_borrador(self):
        entrada = {
            "slug": "borrador",
            "title": "Borrador",
            "date": "2026-10-28",
            "tags": [],
            "draft": True,
            "body": "Texto",
        }
        post, attrs = transformar(entrada)
        self.assertEqual(post[4], "draft")
        self.assertEqual(attrs["tags"], "a:0:{}")



    def test_etiqueta_numerica(self):
        self.assertEqual(
            etiquetas_json([2026]),
            'a:1:{s:4:"2026";s:4:"2026";}',
        )

    def test_transformar_pagina(self):
        fila = transformar_pagina({"slug": "about", "title": "Acerca de", "date": "2026-10-27", "body": "Bio"})
        self.assertEqual(fila[0], "Acerca de")
        self.assertEqual(fila[5], "about")
        self.assertEqual(fila[2], 1)

if __name__ == "__main__":
    unittest.main(verbosity=2)
