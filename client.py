import base64
import os
import socket
import sys
import threading

from common.config import load_config, get
from common.protocol import recv_message, send_message, ProtocolError


class Client:
    def __init__(self, config: dict):
        self.host = get(config, "server", "host")
        self.port = get(config, "server", "port")
        self.sock = None
        self.username = None
        self.running = False

    def connect(self) -> bool:
        try:
            self.sock = socket.create_connection((self.host, self.port), timeout=10)
            self.sock.settimeout(None)
            self.running = True
            return True
        except OSError as exc:
            print(f"Cannot connect to {self.host}:{self.port} - {exc}")
            return False

    def start_receiver(self):
        thread = threading.Thread(target=self._receive_loop, daemon=True)
        thread.start()

    def _receive_loop(self):
        while self.running:
            try:
                message = recv_message(self.sock)
            except ConnectionError:
                print("\n[Disconnected from server]")
                self.running = False
                break
            except ProtocolError as exc:
                print(f"\n[Protocol error: {exc}]")
                continue
            except OSError:
                break
            self._display(message)

    def _display(self, message: dict):
        msg_type = message.get("type")
        if msg_type == "text":
            print(f"\n[{message.get('from')}]: {message.get('body')}")
        elif msg_type == "file":
            print(f"\n[{message.get('from')} sent file]: {message.get('filename')} ({message.get('size')} bytes)")
        elif msg_type == "error":
            print(f"\n[Error]: {message.get('message')}")
        elif msg_type == "login_ok":
            print(f"\n[Logged in as {message.get('username')}]")
        elif msg_type == "register_ok":
            print("\n[Registration successful]")
        elif msg_type == "contact_added":
            print(f"\n[Contact added: {message.get('contact')}]")
        elif msg_type == "contact_request":
            print(f"\n[Contact request from {message.get('from')}]")
        elif msg_type == "contact_accepted":
            print(f"\n[Contact accepted: {message.get('contact')}]")
        elif msg_type == "contacts":
            print("\n[Your contacts]")
            contacts = message.get("contacts", [])
            if not contacts:
                print("None")
            for c in contacts:
                print(f"{c.get('contact')} - {c.get('status')}")
        else:
            print(f"\n[Server]: {message}")

    def send(self, message: dict) -> bool:
        try:
            send_message(self.sock, message)
            return True
        except (OSError, ProtocolError) as exc:
            print(f"[Send failed: {exc}]")
            self.running = False
            return False

    def register(self, username: str, password: str):
        self.send({"type": "register", "username": username, "password": password})

    def login(self, username: str, password: str):
        if self.send({"type": "login", "username": username, "password": password}):
            self.username = username

    def send_text(self, recipient: str, body: str):
        self.send({"type": "text", "to": recipient, "body": body})

    def send_file(self, recipient: str, path: str):
        if not os.path.isfile(path):
            print(f"[File not found: {path}]")
            return
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except OSError as exc:
            print(f"[Cannot read file: {exc}]")
            return
        data_b64 = base64.b64encode(raw).decode("ascii")
        self.send({
            "type": "file",
            "to": recipient,
            "filename": os.path.basename(path),
            "data": data_b64,
        })

    def add_contact(self, contact: str):
        self.send({"type": "add_contact", "contact": contact})

    def accept_contact(self, contact: str):
        self.send({"type": "accept_contact", "contact": contact})

    def list_contacts(self):
        self.send({"type": "list_contacts"})

    def close(self):
        self.running = False
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass


def print_help():
    print("""
Commands:
  /register <username> <password>   create an account
  /login <username> <password>      log in
  /msg <username> <text>            send a text message
  /file <username> <path>           send a file or photo
  /add <username>                   add a contact
  /accept <username>                accept a contact request
  /contacts                         list your contacts
  /help                             show this help
  /quit                             exit
""")


def main():
    config = load_config("config.json")
    client = Client(config)

    if not client.connect():
        sys.exit(1)

    client.start_receiver()
    print(f"Connected to {client.host}:{client.port}")
    print_help()

    try:
        while client.running:
            try:
                line = input("> ").strip()
            except EOFError:
                break

            if not line:
                continue

            parts = line.split(" ", 2)
            command = parts[0].lower()

            if command == "/quit":
                break
            elif command == "/help":
                print_help()
            elif command == "/register":
                if len(parts) < 3:
                    print("Usage: /register <username> <password>")
                    continue
                client.register(parts[1], parts[2])
            elif command == "/login":
                if len(parts) < 3:
                    print("Usage: /login <username> <password>")
                    continue
                client.login(parts[1], parts[2])
            elif command == "/msg":
                if len(parts) < 3:
                    print("Usage: /msg <username> <text>")
                    continue
                client.send_text(parts[1], parts[2])
            elif command == "/file":
                if len(parts) < 3:
                    print("Usage: /file <username> <path>")
                    continue
                client.send_file(parts[1], parts[2])
            elif command == "/add":
                if len(parts) < 2:
                    print("Usage: /add <username>")
                    continue
                client.add_contact(parts[1])
            elif command == "/accept":
                if len(parts) < 2:
                    print("Usage: /accept <username>")
                    continue
                client.accept_contact(parts[1])
            elif command == "/contacts":
                client.list_contacts()
            else:
                print("Unknown command. Type /help")
    except KeyboardInterrupt:
        pass
    finally:
        client.close()
        print("Disconnected.")


if __name__ == "__main__":
    main()




# what ?
#   I implemented the command-line client that connects to the server, sends
#   login, text, file and contact commands, and prints incoming
#   messages from a background thread so they appear without pressing
#   Enter.

# Why ?
#   I used a separate receive thread so that I can type anything anytime while
#   messages keep arriving. I start commands with / to make sure
#   that they do not ever mixed up the message text.To send a file
#   I read the file, Base64 encode it and send it as one JSON message, which
#   matches my server file handler.

# Methods ?
#   connect   - opens the socket and starts the receive thread
#   send_text - sends a text message
#   send_file - reads a file, encodes it and sends it
#   _display  - prints one incoming message by type
#   main      - parses commands and drives the client
