"""Email sending logic."""

import os
import shutil
import smtplib
import ssl
from datetime import datetime
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


def scan_clients(root_directory):
    """Scan root directory for client subdirectories.

    Returns list of dicts: {name, email, files, path, error}
    """
    clients = []
    if not root_directory or not os.path.isdir(root_directory):
        return clients

    for entry in sorted(os.listdir(root_directory)):
        full_path = os.path.join(root_directory, entry)
        if not os.path.isdir(full_path):
            continue
        # Skip config.json, sent folders, hidden dirs
        if entry.startswith(".") or entry == "sent":
            continue

        client = {
            "name": entry,
            "path": full_path,
            "email": None,
            "files": [],
            "error": None,
        }

        email_file = os.path.join(full_path, "email.txt")
        if not os.path.exists(email_file):
            client["error"] = "Missing email.txt"
            clients.append(client)
            continue

        try:
            with open(email_file, "r", encoding="utf-8") as f:
                email_line = f.readline().strip()
            if not email_line or "@" not in email_line:
                client["error"] = f"Invalid email: '{email_line}'"
                clients.append(client)
                continue
            client["email"] = email_line
        except IOError:
            client["error"] = "Cannot read email.txt"
            clients.append(client)
            continue

        # Collect attachable files (not email.txt, not hidden)
        for fname in sorted(os.listdir(full_path)):
            fpath = os.path.join(full_path, fname)
            if os.path.isfile(fpath) and fname != "email.txt" and not fname.startswith("."):
                client["files"].append(fpath)

        if not client["files"]:
            client["error"] = "No files to send"

        clients.append(client)

    return clients


def test_smtp_connection(config):
    """Test SMTP connection. Returns (success, message)."""
    try:
        server = _connect_smtp(config)
        server.quit()
        return True, "Connection successful!"
    except Exception as e:
        return False, f"Connection failed: {e}"


def _connect_smtp(config):
    """Create and return an authenticated SMTP connection."""
    host = config["smtp_host"]
    port = int(config["smtp_port"])
    use_tls = config.get("use_tls", True)

    if port == 465:
        # SSL from the start
        context = ssl.create_default_context()
        server = smtplib.SMTP_SSL(host, port, context=context, timeout=30)
    else:
        server = smtplib.SMTP(host, port, timeout=30)
        if use_tls:
            context = ssl.create_default_context()
            server.starttls(context=context)

    server.login(config["smtp_username"], config["smtp_password"])
    return server


def send_client_email(config, client, progress_callback=None):
    """Send email for a single client. Returns (success, message)."""
    if client.get("error"):
        return False, f"Skipped: {client['error']}"

    if not client["files"]:
        return False, "No files to send"

    try:
        subject = config["email_subject"].replace("{client_name}", client["name"])
        body = config["email_body"].replace("{client_name}", client["name"])

        msg = MIMEMultipart()
        msg["From"] = config["sender_email"]
        msg["To"] = client["email"]
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        for filepath in client["files"]:
            filename = os.path.basename(filepath)
            if progress_callback:
                progress_callback(f"  Attaching: {filename}")

            with open(filepath, "rb") as f:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(f.read())
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition", f"attachment; filename={filename}"
            )
            msg.attach(part)

        server = _connect_smtp(config)
        server.sendmail(config["sender_email"], client["email"], msg.as_string())
        server.quit()

        # Move files to sent folder
        _move_to_sent(client)

        return True, f"Sent {len(client['files'])} file(s) to {client['email']}"

    except Exception as e:
        return False, f"Failed: {e}"


def _move_to_sent(client):
    """Move sent files to a sent/YYYY-MM/ subfolder."""
    date_folder = datetime.now().strftime("%Y-%m")
    sent_dir = os.path.join(client["path"], "sent", date_folder)
    os.makedirs(sent_dir, exist_ok=True)

    for filepath in client["files"]:
        filename = os.path.basename(filepath)
        dest = os.path.join(sent_dir, filename)
        # If file already exists in sent, add a number
        if os.path.exists(dest):
            base, ext = os.path.splitext(filename)
            counter = 1
            while os.path.exists(dest):
                dest = os.path.join(sent_dir, f"{base}_{counter}{ext}")
                counter += 1
        shutil.move(filepath, dest)


def send_all(config, progress_callback=None):
    """Send emails to all clients. Returns list of (client_name, success, message)."""
    clients = scan_clients(config["root_directory"])
    results = []

    for client in clients:
        if progress_callback:
            progress_callback(f"Processing: {client['name']}")

        success, message = send_client_email(config, client, progress_callback)
        results.append((client["name"], success, message))

        if progress_callback:
            status = "OK" if success else "FAIL"
            progress_callback(f"  [{status}] {message}")

    return results
