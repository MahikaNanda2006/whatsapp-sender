let activeContact = null;

    async function loadContacts() {
        try {
            const res = await fetch('/api/contacts');
            if (!res.ok) throw new Error(`Server error: ${res.status}`);
            const contacts = await res.json();
            console.log('contacts response:', contacts);
            const list = document.getElementById('contact-list');
            if (contacts.length === 0) {
                list.innerHTML = '<div style="padding:15px; color:#999; font-size:13px;">No contacts yet</div>';
            } else {
                list.innerHTML = contacts.map(c => `
                    <div class="contact-item ${c === activeContact ? 'active' : ''}" onclick="selectContact('${c}')">
                        <strong>${c}</strong>
                    </div>
                `).join('');
            }
        } catch (e) {
            console.error('loadContacts failed:', e);
            document.getElementById('contact-list').innerHTML =
                `<div style="padding:15px; color:red; font-size:13px;">Error: ${e.message}</div>`;
        }
    }

    async function selectContact(phone) {
        activeContact = phone;
        document.getElementById('active-contact-name').innerText = phone;
        loadContacts();
        loadMessages();
    }

    async function loadMessages() {
        if(!activeContact) return;
        try {
            const res = await fetch('/api/messages/' + activeContact);
            if (!res.ok) throw new Error(`Server error: ${res.status}`);
            const msgs = await res.json();
            console.log('messages response:', msgs);
            const win = document.getElementById('chat-window');
            win.innerHTML = msgs.map(m => `
                <div class="bubble ${m.msg_type}">
                    ${m.message_body}
                    <div style="font-size:10px; color:#999; text-align:right;">${m.timestamp.split(' ')[1]}</div>
                </div>
            `).join('');
            win.scrollTop = win.scrollHeight;
        } catch (e) {
            console.error('loadMessages failed:', e);
        }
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

    
    setInterval(() => { loadContacts(); loadMessages(); }, 3000);
    loadContacts();

    function toggleTemplateModal(show) {
    document.getElementById('template-modal').style.display = show ? 'flex' : 'none';
    }

    
    



async function addTemplate() {
    const name = document.getElementById('new_template_name').value;
    const imageFile = document.getElementById('new_template_image').files[0];

    if (!name) {
        alert("Template name required");
        return;
    }

    const formData = new FormData();
    formData.append("template_name", name);

    if (imageFile) {
        formData.append("image", imageFile);
    }

    const res = await fetch("/add-template", {
        method: "POST",
        body: formData
    });

    const data = await res.json();

    if (!res.ok) {
        alert(data.error || "Failed");
        return;
    }

    alert("Template added successfully");
    toggleTemplateModal(false);
    location.reload();
}

let previewRows = [];
let previewTemplate = null;
let previewFilename = null;



async function startBulk() {
    const formData = new FormData();

    const tpl = document.getElementById('bulk_tpl').value;
    previewTemplate = tpl;  // 🔒 lock template for this preview

    formData.append('file', document.getElementById('bulk_file').files[0]);
    formData.append('phone_column', document.getElementById('bulk_phone_col').value);
    formData.append('template_name', tpl); // ✅ ADD THIS

    const res = await fetch('/preview-bulk', {
        method: 'POST',
        body: formData
    });

    const data = await res.json();
    if (!res.ok) {
        alert(data.error);
        return;
    }

    previewRows = data.rows;
previewFilename = data.filename; // 🔒 lock filename
toggleModal(false);
renderPreviewTable();

}

function renderPreviewTable() {
    const table = document.getElementById("preview-table");

    table.innerHTML = `
      <tr>
        <th>Select</th>
        <th>Row</th>
        <th>Phone</th>
        <th>Status</th>
      </tr>
    `;

    previewRows.forEach((r, i) => {
        table.innerHTML += `
          <tr>
            <td>
              <input type="checkbox" ${r.is_valid ? "checked" : "disabled"} data-i="${i}">
            </td>
            <td>${r.row_number}</td>
            <td>${r.phone || "—"}</td>
            <td>${r.is_valid ? "Valid" : "Invalid"}</td>
          </tr>
        `;
    });

    document.getElementById("preview-modal").style.display = "flex";
}

async function confirmBulk() {
    const selected = [];

    document.querySelectorAll("#preview-table input[type=checkbox]")
        .forEach(cb => {
            if (cb.checked) {
                selected.push(previewRows[cb.dataset.i]);
            }
        });

    await fetch("/confirm-bulk", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({
    template_name: previewTemplate,
    filename: previewFilename,
    rows: selected
})

});


    alert("Bulk sending started");
    closePreview();
}

function closePreview() {
    document.getElementById("preview-modal").style.display = "none";
}


async function openManager() {
    const res = await fetch("/templates");
    const templates = await res.json();

    const table = document.getElementById("tpl-table");
    table.innerHTML = `
        <tr>
            <th>Name</th>
            <th>Image</th>
            <th>Expires</th>
            <th>Status</th>
            <th>Actions</th>
        </tr>
    `;

    templates.forEach(t => {
        table.innerHTML += `
            <tr>
                <td>${t.template_name}</td>
                <td>${t.image_filename || "—"}</td>
                <td>${t.image_expires_at || "—"}</td>
                <td>${t.is_active ? "Active" : "Inactive"}</td>
                <td>
    <button onclick="showReplace('${t.template_name}')">Replace image</button>
    ${t.is_active
        ? `<button onclick="deactivateTpl('${t.template_name}')">Deactivate</button>`
        : ""}
    <button onclick="deleteTpl('${t.template_name}')" style="color:red;">Delete</button>
</td>

            </tr>
        `;
    });

    document.getElementById("manage-modal").style.display = "flex";
}

function closeManager() {
    document.getElementById("manage-modal").style.display = "none";
}

async function deactivateTpl(name) {
    await fetch("/templates/deactivate", {
        method: "POST",
        headers: {"Content-Type":"application/json"},
        body: JSON.stringify({template_name: name})
    });
    openManager();
}

async function deleteTpl(name) {
    if (!confirm(`Delete "${name}" permanently?`)) return;
    await fetch("/templates/delete", {
        method: "POST",
        headers: {"Content-Type":"application/json"},
        body: JSON.stringify({template_name: name})
    });
    openManager();
}

let replaceTarget = null;

function showReplace(templateName) {
    replaceTarget = templateName;
    document.getElementById("replace-image-file").value = "";
    document.getElementById("replace-modal").style.display = "flex";
}

function closeReplace() {
    document.getElementById("replace-modal").style.display = "none";
    replaceTarget = null;
}

async function submitReplace() {
    const file = document.getElementById("replace-image-file").files[0];

    if (!file || !replaceTarget) {
        alert("Image required");
        return;
    }

    const formData = new FormData();
    formData.append("template_name", replaceTarget);
    formData.append("image", file);

    const res = await fetch("/templates/replace-image", {
        method: "POST",
        body: formData
    });

    if (!res.ok) {
        alert("Replace failed");
        return;
    }

    closeReplace();
    openManager(); // refresh table
}
async function openBulkHistory() {
    const res = await fetch("/api/bulk-runs");
    const runs = await res.json();

    const table = document.getElementById("bulk-runs-table");
    table.innerHTML = `
      <tr>
        <th>ID</th>
        <th>Template</th>
        <th>File</th>
        <th>Started At</th>
      </tr>
    `;

    runs.forEach(r => {
        table.innerHTML += `
          <tr style="cursor:pointer"
              onclick="loadBulkRunDetails(${r.id})">
            <td>${r.id}</td>
            <td>${r.template_name}</td>
            <td>${r.filename}</td>
            <td>${r.started_at}</td>
          </tr>
        `;
    });

    document.getElementById("bulk-history-modal").style.display = "flex";
}

function closeBulkHistory() {
    document.getElementById("bulk-history-modal").style.display = "none";
}
    
async function loadBulkRunDetails(runId) {
    const res = await fetch(`/api/bulk-runs/${runId}`);
    const rows = await res.json();

    const table = document.getElementById("bulk-run-details");
    table.innerHTML = `
      <tr>
        <th>Row</th>
        <th>Phone</th>
        <th>Status</th>
        <th>Error</th>
      </tr>
    `;

    rows.forEach(r => {
        table.innerHTML += `
          <tr>
            <td>${r.row_number}</td>
            <td>${r.phone}</td>
            <td>${r.status}</td>
            <td>${r.error || "—"}</td>
          </tr>
        `;
    });
}
function refreshChat() {
    loadContacts();
    if (activeContact) {
        loadMessages();
    }
}