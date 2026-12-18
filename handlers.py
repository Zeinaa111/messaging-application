import base64
import os
import time

from common.config import get


class FileHandler:
    def __init__(self, config: dict, db):
        self.config = config
        self.db = db
        self.upload_dir = get(config, "files", "upload_dir")
        self.max_bytes = get(config, "files", "max_file_size_mb") * 1024 * 1024
        os.makedirs(self.upload_dir, exist_ok=True)

    def handle_file(self, client, message: dict, find_client) -> None:
        if client.username is None:
            client.send({"type": "error", "message": "Not logged in"})
            return

        recipient = message.get("to", "")
        filename = message.get("filename", "")
        data_b64 = message.get("data", "")

        if not recipient or not filename or not data_b64:
            client.send({"type": "error", "message": "Missing file fields"})
            return

        try:
            raw = base64.b64decode(data_b64)
        except Exception:
            client.send({"type": "error", "message": "Invalid file data"})
            return

        if len(raw) > self.max_bytes:
            client.send({"type": "error", "message": "File too large"})
            return

        safe_name = os.path.basename(filename)
        stored_name = f"{client.username}_{int(time.time())}_{safe_name}"
        stored_path = os.path.join(self.upload_dir, stored_name)

        try:
            with open(stored_path, "wb") as f:
                f.write(raw)
        except OSError as exc:
            client.send({"type": "error", "message": f"Save failed: {exc}"})
            return

        self.db.save_message(client.username, recipient, stored_name, "file")

        target = find_client(recipient)
        if target is not None:
            target.send({
                "type": "file",
                "from": client.username,
                "filename": safe_name,
                "stored": stored_name,
                "size": len(raw),
            })
        else:
            client.send({
                "type": "error",
                "message": f"{recipient} is not online (file saved)",
            })






# What?
#    I managed the file transfer. The handler decodes the base64 encoded
#    payload, verifies size constraints, saves the file into the upload
#    directory and sends the notification with original file name and size.

# Why?
#    I was encoding files in base64 format within JSON structure in order
#    to have only one protocol to work with text messages and files.
#    In order to avoid the path traversal attack I stripped any directory
#    name from the file name using os.path.basename. I added sender name
#    and time stamp into the saved file name in order not to allow two
#    users to override each other's file with the same name.

# Methods?
#   handle_file - validates, decodes, saves and forwards one file
