# templates.py
import psycopg2
from datetime import datetime, timedelta

from db import get_db

IMAGE_EXPIRY_DAYS = 30  # centralised policy


def init_templates_table():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS templates (
            template_name TEXT PRIMARY KEY,
            image_id TEXT,
            image_filename TEXT,
            image_uploaded_at TEXT,
            image_expires_at TEXT,
            is_active INTEGER DEFAULT 1
        )
    """)
    conn.commit()
    conn.close()


init_templates_table()


# --------------------
# CREATE / UPDATE
# --------------------

def add_template(template_name: str, image_id: str | None, image_filename: str | None):
    now = datetime.utcnow()
    expires = now + timedelta(days=IMAGE_EXPIRY_DAYS) if image_id else None

    conn = get_db()
    try:
        conn.execute("""
            INSERT INTO templates (
                template_name,
                image_id,
                image_filename,
                image_uploaded_at,
                image_expires_at,
                is_active
            )
            VALUES (%s, %s, %s, %s, %s, 1)
        """, (
            template_name,
            image_id,
            image_filename,
            now.isoformat() if image_id else None,
            expires.isoformat() if expires else None
        ))
        conn.commit()
        return True
    except psycopg2.IntegrityError:
        return False
    finally:
        conn.close()


def replace_template_image(template_name, image_id, image_filename):
    now = datetime.utcnow()
    expires = now + timedelta(days=IMAGE_EXPIRY_DAYS)

    conn = get_db()
    conn.execute("""
        UPDATE templates
        SET image_id = %s,
            image_filename = %s,
            image_uploaded_at = %s,
            image_expires_at = %s
        WHERE template_name = %s
    """, (
        image_id,
        image_filename,
        now.isoformat(),
        expires.isoformat(),
        template_name
    ))
    conn.commit()
    conn.close()


def deactivate_template(template_name):
    conn = get_db()
    conn.execute("""
        UPDATE templates
        SET is_active = 0
        WHERE template_name = %s
    """, (template_name,))
    conn.commit()
    conn.close()


def delete_template(template_name):
    conn = get_db()
    conn.execute("DELETE FROM templates WHERE template_name = %s", (template_name,))
    conn.commit()
    conn.close()


# --------------------
# READ / QUERIES
# --------------------

def get_active_templates():
    conn = get_db()
    rows = conn.execute("""
        SELECT * FROM templates
        WHERE is_active = 1
        ORDER BY template_name
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_templates():
    conn = get_db()
    rows = conn.execute("""
        SELECT * FROM templates
        ORDER BY template_name
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_template_for_sending(template_name):
    conn = get_db()
    row = conn.execute("""
        SELECT * FROM templates
        WHERE template_name = %s AND is_active = 1
    """, (template_name,)).fetchone()
    conn.close()

    if not row:
        return None

    # Expiry guard
    if row["image_expires_at"]:
        if datetime.fromisoformat(row["image_expires_at"]) < datetime.utcnow():
            raise RuntimeError("Template image has expired")

    return dict(row)
