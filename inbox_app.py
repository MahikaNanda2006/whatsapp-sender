import os
import threading
import sqlite3
from flask import Flask, request, jsonify, render_template_string
from werkzeug.utils import secure_filename

# Import your existing modules
from backend import send_bulk_messages
from whatsapp_api import send_message
from templates import TEMPLATES
from config import VERIFY_TOKEN

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)



# --- DATABASE LOGIC ---
def get_db():
    conn = sqlite3.connect('whatsapp_data.db', check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute('''CREATE TABLE IF NOT EXISTS messages 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  sender_phone TEXT, 
                  message_body TEXT, 
                  msg_type TEXT, -- 'received', 'sent', 'log'
                  chat_with TEXT, -- The phone number this message belongs to
                  timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    conn.commit()

init_db()

def save_msg(sender, body, mtype, chat_with):
    conn = get_db()
    conn.execute("INSERT INTO messages (sender_phone, message_body, msg_type, chat_with) VALUES (?, ?, ?, ?)", 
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
    conn = get_db()
    # Get unique phone numbers excluding system logs
    rows = conn.execute("SELECT DISTINCT chat_with FROM messages WHERE chat_with NOT LIKE 'SYSTEM%' ORDER BY timestamp DESC").fetchall()
    return jsonify([row['chat_with'] for row in rows])

@app.route("/api/messages/<phone>")
def get_chat(phone):
    conn = get_db()
    rows = conn.execute("SELECT * FROM messages WHERE chat_with = ? ORDER BY timestamp ASC", (phone,)).fetchall()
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

@app.route("/start-bulk", methods=["POST"])
def start_bulk():
    file = request.files['file']
    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    def run_in_background():
        send_bulk_messages(
            excel_path=filepath,
            phone_column=request.form.get("phone_column"),
            template_name=request.form.get("template_name"),
            param_columns=[c.strip() for c in request.form.get("param_columns", "").split(",") if c.strip()],
            log_callback=lambda m: save_msg("SYSTEM", m, "log", "SYSTEM-BULK")
        )
    threading.Thread(target=run_in_background).start()
    return jsonify({"status": "Bulk started"})

@app.route("/")
def index():
    return render_template_string(HTML_UI, templates=TEMPLATES.keys())

HTML_UI = """
<!DOCTYPE html>
<html>
<head>
    <title>WhatsApp Suite 2026</title>
    <style>
        :root { --wa-dark: #075e54; --wa-light: #25d366; --wa-bg: #e5ddd5; }
        body { font-family: 'Segoe UI', sans-serif; margin: 0; display: flex; height: 100vh; background: #f0f2f5; }
        
        /* Sidebar Styles */
        #sidebar { width: 300px; background: white; border-right: 1px solid #ddd; display: flex; flex-direction: column; }
        #sb-header { background: #f0f2f5; padding: 15px; border-bottom: 1px solid #ddd; }
        #contact-list { flex: 1; overflow-y: auto; }
        .contact-item { padding: 15px; border-bottom: 1px solid #eee; cursor: pointer; transition: 0.2s; }
        .contact-item:hover { background: #f5f5f5; }
        .contact-item.active { background: #ebebeb; border-left: 5px solid var(--wa-dark); }

        /* Main Chat Area */
        #main { flex: 1; display: flex; flex-direction: column; background: var(--wa-bg); }
        #chat-header { background: #ededed; padding: 10px 20px; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid #ddd; }
        #chat-window { flex: 1; overflow-y: auto; padding: 20px; display: flex; flex-direction: column; }
        
        .bubble { margin: 5px 0; padding: 8px 12px; border-radius: 8px; max-width: 70%; font-size: 14px; position: relative; }
        .received { background: white; align-self: flex-start; }
        .sent { background: #dcf8c6; align-self: flex-end; }
        
        #input-bar { background: #f0f2f5; padding: 10px; display: flex; gap: 10px; }
        input[type="text"] { flex: 1; padding: 10px; border: 1px solid #ddd; border-radius: 20px; outline: none; }
        
        /* Modal Styles */
        #bulk-modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 100; justify-content: center; align-items: center; }
        .modal-content { background: white; padding: 25px; border-radius: 10px; width: 400px; display: flex; flex-direction: column; gap: 10px; }
        .btn { padding: 10px 15px; border: none; border-radius: 5px; color: white; cursor: pointer; font-weight: bold; }
    </style>
</head>
<body>

<div id="sidebar">
    <div id="sb-header">
        <button class="btn" style="background: var(--wa-dark); width: 100%;" onclick="toggleModal(true)">🚀 Bulk Send Options</button>
    </div>
    <div id="contact-list"></div>
</div>

<div id="main">
    <div id="chat-header">
        <strong id="active-contact-name">Select a contact</strong>
    </div>
    <div id="chat-window"></div>
    <div id="input-bar">
        <input type="text" id="msg-input" placeholder="Type a message...">
        <button class="btn" style="background: var(--wa-dark);" onclick="send()">Send</button>
    </div>
</div>

<div id="bulk-modal">
    <div class="modal-content">
        <h3>Bulk Sender Setup</h3>
        <input type="file" id="bulk_file">
        <input type="text" id="bulk_phone_col" placeholder="Phone Column Name">
        <select id="bulk_tpl">
            {% for t in templates %}<option value="{{t}}">{{t}}</option>{% endfor %}
        </select>
        <input type="text" id="bulk_params" placeholder="Param Columns (comma separated)">
        <div style="display:flex; gap:10px; margin-top:10px;">
            <button class="btn" style="background: #888; flex:1" onclick="toggleModal(false)">Cancel</button>
            <button class="btn" style="background: var(--wa-light); flex:1" onclick="startBulk()">Launch</button>
        </div>
    </div>
</div>

<script>
    let activeContact = null;

    async function loadContacts() {
        const res = await fetch('/api/contacts');
        const contacts = await res.json();
        const list = document.getElementById('contact-list');
        list.innerHTML = contacts.map(c => `
            <div class="contact-item ${c === activeContact ? 'active' : ''}" onclick="selectContact('${c}')">
                <strong>${c}</strong>
            </div>
        `).join('');
    }

    async function selectContact(phone) {
        activeContact = phone;
        document.getElementById('active-contact-name').innerText = phone;
        loadContacts();
        loadMessages();
    }

    async function loadMessages() {
        if(!activeContact) return;
        const res = await fetch('/api/messages/' + activeContact);
        const msgs = await res.json();
        const win = document.getElementById('chat-window');
        win.innerHTML = msgs.map(m => `
            <div class="bubble ${m.msg_type}">
                ${m.message_body}
                <div style="font-size:10px; color:#999; text-align:right;">${m.timestamp.split(' ')[1]}</div>
            </div>
        `).join('');
        win.scrollTop = win.scrollHeight;
    }

    async function send() {
        const text = document.getElementById('msg-input').value;
        if(!activeContact || !text) return;
        await fetch('/reply', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({phone: activeContact, text: text})
        });
        document.getElementById('msg-input').value = '';
        loadMessages();
    }

    function toggleModal(show) { document.getElementById('bulk-modal').style.display = show ? 'flex' : 'none'; }

    async function startBulk() {
        const formData = new FormData();
        formData.append('file', document.getElementById('bulk_file').files[0]);
        formData.append('phone_column', document.getElementById('bulk_phone_col').value);
        formData.append('template_name', document.getElementById('bulk_tpl').value);
        formData.append('param_columns', document.getElementById('bulk_params').value);
        
        const res = await fetch('/start-bulk', { method: 'POST', body: formData });
        alert((await res.json()).status);
        toggleModal(false);
    }

    setInterval(() => { loadContacts(); loadMessages(); }, 3000);
    loadContacts();
</script>
</body>
</html>

"""

if __name__ == "__main__":
    app.run(port=5000, debug=True)
