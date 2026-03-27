"""Monthly Email Sender - Cross-platform GUI application."""

import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

from config import DEFAULT_CONFIG, load_config, save_config
from sender import scan_clients, send_all, send_client_email, test_smtp_connection

# Gmail and Outlook presets
PRESETS = {
    "Gmail": {
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "use_tls": True,
    },
    "Outlook / Hotmail": {
        "smtp_host": "smtp.office365.com",
        "smtp_port": 587,
        "use_tls": True,
    },
}

HELP_TEXT = """
=== SETUP INSTRUCTIONS ===

--- GMAIL ---
1. Go to myaccount.google.com
2. Search for "App passwords" (you need 2FA enabled first)
3. Create a new app password for "Mail"
4. Use your Gmail address as username
5. Use the generated 16-character password (not your regular password)
6. SMTP Host: smtp.gmail.com, Port: 587

--- OUTLOOK / HOTMAIL ---
1. Go to account.microsoft.com → Security
2. Enable Two-step verification if not already on
3. Go to "App passwords" and create one
4. Use your Outlook/Hotmail address as username
5. Use the generated app password
6. SMTP Host: smtp.office365.com, Port: 587

--- FOLDER STRUCTURE ---
Pick a root folder. Inside it, create one folder per client:

  MyClients/
  ├── Acme Corp/
  │   ├── email.txt        ← first line must be the email address
  │   ├── invoice.pdf      ← files to send
  │   └── report.xlsx
  └── Bob's Shop/
      ├── email.txt
      └── receipt.pdf

After sending, files are moved to a "sent/YYYY-MM/" subfolder
inside each client's folder.

--- SCHEDULING ---
Set the "Send day" to the day of the month you want emails sent.
Add this app to your startup programs, and it will check on
launch if today is the send day and offer to send.
You can also always click "Send All Now" manually.
"""


class App(tk.Tk):
    def __init__(self, auto_send=False):
        super().__init__()
        self.title("Monthly Email Sender")
        self.geometry("700x580")
        self.minsize(600, 500)

        self.config_data = load_config()

        # Create notebook (tabs)
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self._build_settings_tab()
        self._build_clients_tab()
        self._build_log_tab()

        if auto_send:
            self.after(500, self._auto_send)

    # ── Settings Tab ──────────────────────────────────────────

    def _build_settings_tab(self):
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="  Settings  ")

        # Directory picker
        row = 0
        ttk.Label(tab, text="Client Folder:").grid(row=row, column=0, sticky="w", pady=3)
        dir_frame = ttk.Frame(tab)
        dir_frame.grid(row=row, column=1, sticky="ew", pady=3)
        self.dir_var = tk.StringVar(value=self.config_data.get("root_directory", ""))
        ttk.Entry(dir_frame, textvariable=self.dir_var, width=45).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(dir_frame, text="Browse", command=self._browse_dir).pack(side=tk.LEFT, padx=(5, 0))

        # Presets
        row += 1
        ttk.Label(tab, text="Quick Setup:").grid(row=row, column=0, sticky="w", pady=3)
        preset_frame = ttk.Frame(tab)
        preset_frame.grid(row=row, column=1, sticky="w", pady=3)
        for name in PRESETS:
            ttk.Button(preset_frame, text=name, command=lambda n=name: self._apply_preset(n)).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(preset_frame, text="Help / Instructions", command=self._show_help).pack(side=tk.LEFT, padx=(15, 0))

        # SMTP fields
        self.smtp_vars = {}
        fields = [
            ("smtp_host", "SMTP Host:"),
            ("smtp_port", "SMTP Port:"),
            ("smtp_username", "Username (email):"),
            ("smtp_password", "Password / App Password:"),
            ("sender_email", "Send From (email):"),
        ]
        for key, label in fields:
            row += 1
            ttk.Label(tab, text=label).grid(row=row, column=0, sticky="w", pady=3)
            var = tk.StringVar(value=str(self.config_data.get(key, "")))
            self.smtp_vars[key] = var
            show = "*" if "password" in key.lower() else None
            ttk.Entry(tab, textvariable=var, width=50, show=show).grid(row=row, column=1, sticky="ew", pady=3)

        # TLS checkbox
        row += 1
        self.tls_var = tk.BooleanVar(value=self.config_data.get("use_tls", True))
        ttk.Checkbutton(tab, text="Use TLS (recommended)", variable=self.tls_var).grid(row=row, column=1, sticky="w", pady=3)

        # Send day
        row += 1
        ttk.Label(tab, text="Send Day (1-28):").grid(row=row, column=0, sticky="w", pady=3)
        self.day_var = tk.StringVar(value=str(self.config_data.get("send_day", 1)))
        ttk.Spinbox(tab, from_=1, to=28, textvariable=self.day_var, width=5).grid(row=row, column=1, sticky="w", pady=3)

        # Email subject
        row += 1
        ttk.Label(tab, text="Email Subject:").grid(row=row, column=0, sticky="w", pady=3)
        self.subject_var = tk.StringVar(value=self.config_data.get("email_subject", DEFAULT_CONFIG["email_subject"]))
        ttk.Entry(tab, textvariable=self.subject_var, width=50).grid(row=row, column=1, sticky="ew", pady=3)

        # Email body
        row += 1
        ttk.Label(tab, text="Email Body:").grid(row=row, column=0, sticky="nw", pady=3)
        self.body_text = tk.Text(tab, height=4, width=50, wrap=tk.WORD)
        self.body_text.grid(row=row, column=1, sticky="ew", pady=3)
        self.body_text.insert("1.0", self.config_data.get("email_body", DEFAULT_CONFIG["email_body"]))

        row += 1
        ttk.Label(tab, text="Use {client_name} in subject/body to insert the folder name.", font=("TkDefaultFont", 9, "italic")).grid(row=row, column=1, sticky="w")

        # Buttons
        row += 1
        btn_frame = ttk.Frame(tab)
        btn_frame.grid(row=row, column=0, columnspan=2, pady=15)
        ttk.Button(btn_frame, text="Test Connection", command=self._test_connection).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Save Settings", command=self._save_settings).pack(side=tk.LEFT, padx=5)

        tab.columnconfigure(1, weight=1)

    def _browse_dir(self):
        path = filedialog.askdirectory(title="Select Client Root Folder")
        if path:
            self.dir_var.set(path)

    def _apply_preset(self, name):
        preset = PRESETS[name]
        self.smtp_vars["smtp_host"].set(preset["smtp_host"])
        self.smtp_vars["smtp_port"].set(str(preset["smtp_port"]))
        self.tls_var.set(preset["use_tls"])

    def _show_help(self):
        win = tk.Toplevel(self)
        win.title("Setup Instructions")
        win.geometry("550x500")
        text = scrolledtext.ScrolledText(win, wrap=tk.WORD, font=("Courier", 11))
        text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        text.insert("1.0", HELP_TEXT)
        text.config(state=tk.DISABLED)

    def _gather_config(self):
        """Read all GUI fields into a config dict."""
        config = {
            "root_directory": self.dir_var.get().strip(),
            "smtp_host": self.smtp_vars["smtp_host"].get().strip(),
            "smtp_port": int(self.smtp_vars["smtp_port"].get().strip() or 587),
            "smtp_username": self.smtp_vars["smtp_username"].get().strip(),
            "smtp_password": self.smtp_vars["smtp_password"].get().strip(),
            "sender_email": self.smtp_vars["sender_email"].get().strip(),
            "use_tls": self.tls_var.get(),
            "send_day": int(self.day_var.get().strip() or 1),
            "email_subject": self.subject_var.get().strip(),
            "email_body": self.body_text.get("1.0", tk.END).strip(),
        }
        return config

    def _save_settings(self):
        try:
            config = self._gather_config()
            save_config(config)
            self.config_data = config
            messagebox.showinfo("Saved", "Settings saved successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Could not save: {e}")

    def _test_connection(self):
        config = self._gather_config()
        self._log("Testing SMTP connection...")

        def run():
            success, msg = test_smtp_connection(config)
            self.after(0, lambda: self._log(f"  → {msg}"))
            if success:
                self.after(0, lambda: messagebox.showinfo("Success", msg))
            else:
                self.after(0, lambda: messagebox.showerror("Failed", msg))

        threading.Thread(target=run, daemon=True).start()

    # ── Clients Tab ───────────────────────────────────────────

    def _build_clients_tab(self):
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="  Clients  ")

        # Toolbar
        toolbar = ttk.Frame(tab)
        toolbar.pack(fill=tk.X, pady=(0, 10))
        ttk.Button(toolbar, text="Refresh", command=self._refresh_clients).pack(side=tk.LEFT)
        ttk.Button(toolbar, text="Send All Now", command=self._send_all).pack(side=tk.RIGHT)

        # Client list
        columns = ("name", "email", "files", "status")
        self.client_tree = ttk.Treeview(tab, columns=columns, show="headings", height=15)
        self.client_tree.heading("name", text="Client Folder")
        self.client_tree.heading("email", text="Email")
        self.client_tree.heading("files", text="Files")
        self.client_tree.heading("status", text="Status")
        self.client_tree.column("name", width=180)
        self.client_tree.column("email", width=200)
        self.client_tree.column("files", width=50, anchor="center")
        self.client_tree.column("status", width=150)

        scrollbar = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=self.client_tree.yview)
        self.client_tree.configure(yscrollcommand=scrollbar.set)

        self.client_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def _refresh_clients(self):
        config = self._gather_config()
        self.client_tree.delete(*self.client_tree.get_children())

        clients = scan_clients(config.get("root_directory", ""))
        for c in clients:
            status = c["error"] if c["error"] else "Ready"
            self.client_tree.insert("", tk.END, values=(
                c["name"],
                c["email"] or "-",
                len(c["files"]),
                status,
            ))

    def _send_all(self):
        config = self._gather_config()
        if not config["root_directory"]:
            messagebox.showwarning("Warning", "Please set a client folder first.")
            return
        if not config["smtp_host"]:
            messagebox.showwarning("Warning", "Please configure SMTP settings first.")
            return

        if not messagebox.askyesno("Confirm", "Send emails to all clients now?"):
            return

        self.notebook.select(2)  # Switch to log tab
        self._log("\n" + "=" * 50)
        self._log("Starting send to all clients...")

        def run():
            results = send_all(config, progress_callback=lambda msg: self.after(0, lambda m=msg: self._log(m)))
            self.after(0, lambda: self._send_complete(results))

        threading.Thread(target=run, daemon=True).start()

    def _send_complete(self, results):
        success_count = sum(1 for _, s, _ in results if s)
        fail_count = sum(1 for _, s, _ in results if not s)
        self._log(f"\nDone! Sent: {success_count}, Failed/Skipped: {fail_count}")
        self._log("=" * 50)
        self._refresh_clients()
        messagebox.showinfo("Complete", f"Sent: {success_count}\nFailed/Skipped: {fail_count}")

    # ── Log Tab ───────────────────────────────────────────────

    def _build_log_tab(self):
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="  Log  ")

        self.log_text = scrolledtext.ScrolledText(tab, wrap=tk.WORD, height=20, state=tk.DISABLED)
        self.log_text.pack(fill=tk.BOTH, expand=True)

        ttk.Button(tab, text="Clear Log", command=self._clear_log).pack(pady=(5, 0))

    def _log(self, message):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _clear_log(self):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.config(state=tk.DISABLED)

    # ── Auto Send ─────────────────────────────────────────────

    def _auto_send(self):
        """Called on startup with --send flag."""
        from datetime import datetime

        config = self._gather_config()
        today = datetime.now().day

        if today == config.get("send_day", 1):
            self._log("Auto-send triggered (today is the send day)")
            self.notebook.select(2)

            def run():
                results = send_all(config, progress_callback=lambda msg: self.after(0, lambda m=msg: self._log(m)))
                self.after(0, lambda: self._send_complete(results))

            threading.Thread(target=run, daemon=True).start()
        else:
            self._log(f"Auto-send check: today is day {today}, send day is {config.get('send_day', 1)}. Not sending.")


def main():
    auto_send = "--send" in sys.argv
    app = App(auto_send=auto_send)
    app.mainloop()


if __name__ == "__main__":
    main()
