import os
import threading
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS

from werkzeug.utils import secure_filename

# Import your existing modules
from db import get_db
from backend import send_bulk_messages
from backend import parse_excel_for_preview
from backend import send_bulk_messages_from_rows
from whatsapp_api import send_message
from templates import (
    add_template,
    get_active_templates,
    get_all_templates,
    deactivate_template,
    delete_template,
    replace_template_image
)

from whatsapp_media import upload_image
from config import VERIFY_TOKEN

app = Flask(__name__)
CORS(app)
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)



# --- DATABASE LOGIC ---
def init_bulk_tables():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bulk_runs (
                id SERIAL PRIMARY KEY,
                template_name TEXT,
                filename TEXT,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS bulk_run_recipients (
                id SERIAL PRIMARY KEY,
                bulk_run_id INTEGER,
                row_number INTEGER,
                phone TEXT,
                status TEXT,
                error TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()


def init_db():
    with get_db() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS messages
                     (id SERIAL PRIMARY KEY,
                      sender_phone TEXT,
                      message_body TEXT,
                      msg_type TEXT, -- 'received', 'sent', 'log'
                      chat_with TEXT, -- The phone number this message belongs to
                      timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        conn.commit()

init_db()
init_bulk_tables()

def save_msg(sender, body, mtype, chat_with):
    with get_db() as conn:
        conn.execute("INSERT INTO messages (sender_phone, message_body, msg_type, chat_with) VALUES (%s, %s, %s, %s)",
                     (sender, body, mtype, chat_with))
        conn.commit()

# --- WEBHOOK ---
@app.route("/webhook", methods=["GET", "POST"])
def webhook():
    if request.method == "GET":
        if request.args.get("hub.verify_token") == VERIFY_TOKEN:
            return request.args.get("hub.challenge"), 200
        return "Failed", 403
    
    data = request.get_json()
    try:
        val = data['entry'][0]['changes'][0]['value']
        if "messages" in val:
            msg = val['messages'][0]
            phone = msg['from']
            text = msg.get('text', {}).get('body', '[Media]')
            save_msg(phone, text, "received", phone)
    except: pass
    return jsonify({"status": "ok"}), 200

# --- API ROUTES ---
@app.route("/api/contacts")
def get_contacts():
    # Get unique phone numbers excluding system logs
    with get_db() as conn:
        rows = conn.execute("""
            SELECT chat_with, MAX(timestamp) AS last_ts
            FROM messages
            WHERE chat_with NOT LIKE 'SYSTEM%'
            GROUP BY chat_with
            ORDER BY last_ts DESC
        """).fetchall()
    return jsonify([row['chat_with'] for row in rows])

@app.route("/api/messages/<phone>")
def get_chat(phone):
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM messages WHERE chat_with = %s ORDER BY timestamp ASC", (phone,)).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/reply", methods=["POST"])
def reply():
    data = request.get_json()
    phone = data['phone']
    text = data['text']
    payload = {"messaging_product": "whatsapp", "to": phone, "type": "text", "text": {"body": text}}
    send_message(payload)
    save_msg("ME", text, "sent", phone)
    return jsonify({"status": "sent"})

# --- BULK SENDER ---
'''@app.route("/start-bulk", methods=["POST"])
def start_bulk():
    file = request.files['file']
    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    phone_column = request.form.get("phone_column")
    template_name = request.form.get("template_name")
    

    def run_in_background():
        send_bulk_messages(
            excel_path=filepath,
            phone_column=phone_column,
            template_name=template_name,
            log_callback=lambda m: save_msg("SYSTEM", m, "log", "SYSTEM-BULK")
        )

    threading.Thread(target=run_in_background).start()
    return jsonify({"status": "Bulk started"})
'''
@app.route("/add-template", methods=["POST"])
def add_new_template():
    template_name = request.form.get("template_name")

    if not template_name:
        return jsonify({"error": "Template name required"}), 400

    image_id = None
    image_filename = None

    if "image" in request.files:
        file = request.files["image"]
        if file and file.filename:
            image_filename = secure_filename(file.filename)
            path = os.path.join(app.config['UPLOAD_FOLDER'], image_filename)
            file.save(path)
            image_id = upload_image(path)

    success = add_template(template_name, image_id, image_filename)

    if not success:
        return jsonify({"error": "Template already exists"}), 400

    return jsonify({"status": "ok"})





@app.route("/")
def index():
    templates = [t["template_name"] for t in get_active_templates()]
    return render_template("index.html", templates=templates)
@app.route("/templates")
def list_templates():
    return jsonify(get_all_templates())


@app.route("/templates/deactivate", methods=["POST"])
def deactivate():
    name = request.json.get("template_name")
    deactivate_template(name)
    return jsonify({"status": "deactivated"})


@app.route("/templates/delete", methods=["POST"])
def delete():
    name = request.json.get("template_name")
    delete_template(name)
    return jsonify({"status": "deleted"})


@app.route("/templates/replace-image", methods=["POST"])
def replace_image():
    name = request.form.get("template_name")
    file = request.files.get("image")

    if not file or not name:
        return jsonify({"error": "Invalid request"}), 400

    filename = secure_filename(file.filename)
    path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(path)

    image_id = upload_image(path)
    replace_template_image(name, image_id, filename)

    return jsonify({"status": "replaced"})

@app.route("/preview-bulk", methods=["POST"])
def preview_bulk():
    file = request.files['file']
    phone_column = request.form.get("phone_column")

    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    try:
        rows = parse_excel_for_preview(filepath, phone_column)
    except Exception as e:
        return jsonify({"error": str(e)}), 400

    return jsonify({
        "filename": filename,
        "rows": rows
    })
@app.route("/confirm-bulk", methods=["POST"])
def confirm_bulk():
    data = request.get_json()

    template_name = data["template_name"]
    filename = data["filename"]
    rows = data["rows"]

    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO bulk_runs (template_name, filename) VALUES (%s, %s) RETURNING id",
            (template_name, filename)
        )
        bulk_run_id = cur.fetchone()["id"]
        conn.commit()


    threading.Thread(target=lambda: send_bulk_messages_from_rows(
        rows,
        template_name,
        bulk_run_id=bulk_run_id,
        log_callback=lambda m: save_msg("SYSTEM", m, "log", "SYSTEM-BULK")
    )).start()


    return jsonify({"status": "Bulk sending started"})
@app.route("/api/bulk-runs")
def get_bulk_runs():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM bulk_runs ORDER BY started_at DESC").fetchall()
    return jsonify([dict(r) for r in rows])
@app.route("/api/bulk-runs/<int:run_id>")
def get_bulk_run_details(run_id):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM bulk_run_recipients WHERE bulk_run_id = %s",
            (run_id,)
        ).fetchall()
    return jsonify([dict(r) for r in rows])





if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
