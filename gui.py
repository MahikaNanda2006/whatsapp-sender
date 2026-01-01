import tkinter as tk
from tkinter import filedialog, ttk
from backend import send_bulk_messages
from templates import TEMPLATES

def browse_file():
    path = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx")])
    excel_entry.delete(0, tk.END)
    excel_entry.insert(0, path)

def log(msg):
    log_box.insert(tk.END, msg + "\n")
    log_box.see(tk.END)

def run_sender():
    log_box.delete("1.0", tk.END)

    excel_path = excel_entry.get()
    phone_col = phone_entry.get()
    template = template_var.get()
    params = [p.strip() for p in params_entry.get().split(",") if p.strip()]

    send_bulk_messages(
        excel_path=excel_path,
        phone_column=phone_col,
        template_name=template,
        param_columns=params,
        log_callback=log
    )

root = tk.Tk()
root.title("WhatsApp Bulk Sender")

tk.Label(root, text="Excel File").grid(row=0, column=0, sticky="w")
excel_entry = tk.Entry(root, width=50)
excel_entry.grid(row=0, column=1)
tk.Button(root, text="Browse", command=browse_file).grid(row=0, column=2)

tk.Label(root, text="Phone Column").grid(row=1, column=0, sticky="w")
phone_entry = tk.Entry(root)
phone_entry.grid(row=1, column=1)

tk.Label(root, text="Template").grid(row=2, column=0, sticky="w")
template_var = tk.StringVar()
template_menu = ttk.Combobox(
    root, textvariable=template_var,
    values=list(TEMPLATES.keys()),
    state="readonly"
)
template_menu.grid(row=2, column=1)

tk.Label(root, text="Parameter Columns (comma-separated)").grid(row=3, column=0, sticky="w")
params_entry = tk.Entry(root, width=50)
params_entry.grid(row=3, column=1)

tk.Button(root, text="Send Messages", command=run_sender).grid(row=4, column=1, pady=10)

log_box = tk.Text(root, height=15, width=80)
log_box.grid(row=5, column=0, columnspan=3)

root.mainloop()
