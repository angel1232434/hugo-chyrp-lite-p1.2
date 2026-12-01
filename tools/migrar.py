#!/usr/bin/env python3
"""Migra entradas Markdown de Hugo (P1.1) a SQLite de Chyrp Lite (P1.2)."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from index import parse_meta, split_front_matter


def etiquetas_json(tags):
    """Serializa una lista de etiquetas al formato PHP serialize() que usa Chyrp Lite."""
    if not tags:
        return "a:0:{}"
    partes = []
    for t in tags:
        s = str(t)
        b = len(s.encode("utf-8"))
        partes.append(f's:{b}:"{s}";s:{b}:"{s}";')
    return f"a:{len(tags)}:{{{''.join(partes)}}}"


def fecha_chyrp(fecha_str):
    """Convierte YYYY-MM-DD a YYYY-MM-DD HH:MM:SS."""
    s = str(fecha_str or "").strip()
    if len(s) == 10:
        return f"{s} 00:00:00"
    return s or "1970-01-01 00:00:00"


def transformar(entrada, user_id=1):
    """Función pura: convierte un diccionario de entrada Hugo en filas para Chyrp Lite."""
    slug = entrada["slug"]
    draft = bool(entrada.get("draft", False))
    status = "draft" if draft else "public"
    created_at = fecha_chyrp(entrada.get("date", ""))
    updated_at = "1000-01-01 00:00:00"

    post = (
        "text",
        slug,
        slug,
        0,
        status,
        user_id,
        created_at,
        updated_at,
    )
    attrs = {
        "title": entrada.get("title", slug),
        "body": entrada.get("body", ""),
        "tags": etiquetas_json(entrada.get("tags", [])),
    }
    return post, attrs


def extraer(posts_dir):
    """Lee los ficheros .md de posts_dir y devuelve una lista de diccionarios."""
    entradas = []
    for path in sorted(Path(posts_dir).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        raw_meta, body = split_front_matter(text)
        meta = parse_meta(raw_meta)
        entradas.append({
            "slug": path.stem,
            "title": meta.get("title", path.stem),
            "date": meta.get("date", ""),
            "tags": meta.get("tags", []),
            "draft": meta.get("draft", False),
            "body": body.strip(),
        })
    return entradas


def cargar(db_path, entradas, simulacro=False, user_id=1):
    """Inserta las entradas que falten en Chyrp Lite de forma transaccional e idempotente."""
    db = Path(db_path)
    if not db.exists():
        raise FileNotFoundError(f"migrar.py: no existe {db_path}")

    con = sqlite3.connect(db_path)
    try:
        tablas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "posts" not in tablas or "post_attributes" not in tablas:
            raise ValueError(f"migrar.py: {db_path} no parece una base de datos de Chyrp Lite")

        existentes = {r[0] for r in con.execute("SELECT clean FROM posts")}
        nuevas = 0
        omitidas = 0

        with con:
            cur = con.cursor()
            for entrada in entradas:
                post, attrs = transformar(entrada, user_id=user_id)
                slug = post[1]
                if slug in existentes:
                    print(f"omitida {slug}")
                    omitidas += 1
                    continue
                if simulacro:
                    print(f"simulada {slug}")
                    nuevas += 1
                    continue
                cur.execute(
                    "INSERT INTO posts (feather, clean, url, pinned, status, user_id, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    post,
                )
                post_id = cur.lastrowid
                for k, v in attrs.items():
                    cur.execute(
                        "INSERT INTO post_attributes (post_id, name, value) VALUES (?, ?, ?)",
                        (post_id, k, v),
                    )
                print(f"creada {slug}")
                nuevas += 1
                existentes.add(slug)

        print(f"migrar: {len(entradas)} entradas leídas, {nuevas} nuevas, {omitidas} ya estaban")
    finally:
        con.close()


def main():
    parser = argparse.ArgumentParser(description="Migra entradas Hugo a Chyrp Lite SQLite")
    parser.add_argument("--origen", default="content/posts", help="Carpeta de entradas Markdown")
    parser.add_argument("--destino", required=True, help="Ruta al fichero .sqlite de Chyrp Lite")
    parser.add_argument("--simulacro", action="store_true", help="No escribe en la BD")
    parser.add_argument("--autor", type=int, default=1, help="user_id de Chyrp Lite")
    args = parser.parse_args()

    entradas = extraer(args.origen)
    cargar(args.destino, entradas, simulacro=args.simulacro, user_id=args.autor)


if __name__ == "__main__":
    main()


def transformar_pagina(pagina, user_id=1):
    """Función pura (Ejercicio 2): convierte una página Markdown en fila para la tabla pages."""
    slug = pagina["slug"]
    public = 0 if pagina.get("draft", False) else 1
    return (
        pagina.get("title", slug),
        pagina.get("body", ""),
        public,
        1,
        0,
        slug,
        slug,
        user_id,
        0,
        fecha_chyrp(pagina.get("date", "")),
        "1000-01-01 00:00:00",
    )


def cargar_paginas(db_path, paginas_dir, simulacro=False, user_id=1):
    """Migra páginas sueltas (como content/about.md) a la tabla pages."""
    paginas = [
        {
            "slug": p.stem,
            "title": parse_meta(split_front_matter(p.read_text(encoding="utf-8"))[0]).get("title", p.stem),
            "date": parse_meta(split_front_matter(p.read_text(encoding="utf-8"))[0]).get("date", ""),
            "draft": parse_meta(split_front_matter(p.read_text(encoding="utf-8"))[0]).get("draft", False),
            "body": split_front_matter(p.read_text(encoding="utf-8"))[1].strip(),
        }
        for p in sorted(Path(paginas_dir).glob("*.md"))
    ]
    con = sqlite3.connect(db_path)
    try:
        existentes = {r[0] for r in con.execute("SELECT clean FROM pages")}
        with con:
            for pag in paginas:
                fila = transformar_pagina(pag, user_id=user_id)
                if fila[5] in existentes:
                    print(f"omitida pagina {fila[5]}")
                    continue
                if simulacro:
                    print(f"simulada pagina {fila[5]}")
                    continue
                con.execute(
                    "INSERT INTO pages (title, body, public, show_in_list, list_order, clean, url, user_id, parent_id, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    fila,
                )
                print(f"creada pagina {fila[5]}")
    finally:
        con.close()
