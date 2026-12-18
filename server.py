import logging
import socket
import threading

from common.config import load_config, get
from common.protocol import recv_message, send_message, ProtocolError
from server.database import Database
from server.auth import AuthService, AuthError
from server.handlers import FileHandler


class ClientConnection:
    def __init__(self, conn: socket.socket, addr, server):
        self.conn = conn
        self.addr = addr
        self.server = server
        self.username = None
        self.alive = True

    def run(self):
        logging.info("Client connected: %s", self.addr)
        try:
            while self.alive:
                try:
                    message = recv_message(self.conn)
                except ConnectionError:
                    break
                except ProtocolError as exc:
                    logging.warning("Protocol error from %s: %s", self.addr, exc)
                    self.send({"type": "error", "message": str(exc)})
                    break

                self.server.handle_message(self, message)
        except Exception as exc:
            logging.exception("Unhandled error for %s: %s", self.addr, exc)
        finally:
            self.close()

    def send(self, message: dict) -> bool:
        try:
            send_message(self.conn, message)
            return True
        except (OSError, ProtocolError) as exc:
            logging.warning("Send failed to %s: %s", self.addr, exc)
            self.alive = False
            return False

    def close(self):
        self.alive = False
        try:
            self.conn.close()
        except OSError:
            pass
        self.server.unregister(self)
        logging.info("Client disconnected: %s (%s)", self.addr, self.username)


class Server:
    def __init__(self, config: dict):
        self.config = config
        self.host = get(config, "server", "host")
        self.port = get(config, "server", "port")
        self.max_clients = get(config, "server", "max_clients")

        self.db = Database(get(config, "database", "path"))
        self.auth = AuthService(self.db)
        self.file_handler = FileHandler(config, self.db)

        self.clients = {}
        self.clients_lock = threading.Lock()

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    def start(self):
        self.sock.bind((self.host, self.port))
        self.sock.listen(self.max_clients)
        logging.info("Server listening on %s:%s", self.host, self.port)
        try:
            while True:
                conn, addr = self.sock.accept()
                client = ClientConnection(conn, addr, self)
                thread = threading.Thread(target=client.run, daemon=True)
                thread.start()
        except KeyboardInterrupt:
            logging.info("Server shutting down")
        finally:
            self.sock.close()

    def register(self, client: ClientConnection, username: str):
        with self.clients_lock:
            self.clients[username] = client

    def unregister(self, client: ClientConnection):
        with self.clients_lock:
            if client.username and self.clients.get(client.username) is client:
                del self.clients[client.username]

    def find_client(self, username: str):
        with self.clients_lock:
            return self.clients.get(username)

    def handle_message(self, client: ClientConnection, message: dict):
        msg_type = message.get("type")

        if msg_type == "register":
            self._handle_register(client, message)
        elif msg_type == "login":
            self._handle_login(client, message)
        elif msg_type == "text":
            self._handle_text(client, message)
        elif msg_type == "file":
            self.file_handler.handle_file(client, message, self.find_client)
        elif msg_type == "add_contact":
            self._handle_add_contact(client, message)
        elif msg_type == "accept_contact":
            self._handle_accept_contact(client, message)
        elif msg_type == "list_contacts":
            self._handle_list_contacts(client)
        else:
            client.send({"type": "error", "message": f"Unknown type: {msg_type}"})

    def _handle_register(self, client, message):
        try:
            self.auth.register(message.get("username", ""), message.get("password", ""))
            client.send({"type": "register_ok"})
        except AuthError as exc:
            client.send({"type": "error", "message": str(exc)})

    def _handle_login(self, client, message):
        username = message.get("username", "")
        try:
            self.auth.login(username, message.get("password", ""))
        except AuthError as exc:
            client.send({"type": "error", "message": str(exc)})
            return

        client.username = username
        self.register(client, username)
        client.send({"type": "login_ok", "username": username})
        logging.info("User logged in: %s", username)

    def _handle_text(self, client, message):
        if client.username is None:
            client.send({"type": "error", "message": "Not logged in"})
            return

        recipient = message.get("to", "")
        body = message.get("body", "")
        if not recipient or not body:
            client.send({"type": "error", "message": "Missing recipient or body"})
            return

        self.db.save_message(client.username, recipient, body, "text")

        target = self.find_client(recipient)
        if target is not None:
            target.send({"type": "text", "from": client.username, "body": body})
        else:
            client.send({"type": "error", "message": f"{recipient} is not online (message saved)"})

    def _handle_add_contact(self, client, message):
        if client.username is None:
            client.send({"type": "error", "message": "Not logged in"})
            return

        contact = message.get("contact", "")
        if not contact or contact == client.username:
            client.send({"type": "error", "message": "Invalid contact name"})
            return

        if self.db.get_user(contact) is None:
            client.send({"type": "error", "message": f"User {contact} does not exist"})
            return

        self.db.add_contact(client.username, contact)
        client.send({"type": "contact_added", "contact": contact})

        target = self.find_client(contact)
        if target is not None:
            target.send({"type": "contact_request", "from": client.username})

    def _handle_accept_contact(self, client, message):
        if client.username is None:
            client.send({"type": "error", "message": "Not logged in"})
            return

        contact = message.get("contact", "")
        if not contact:
            client.send({"type": "error", "message": "Invalid contact name"})
            return

        self.db.accept_contact(client.username, contact)
        client.send({"type": "contact_accepted", "contact": contact})

        target = self.find_client(contact)
        if target is not None:
            target.send({"type": "contact_accepted", "contact": client.username})

    def _handle_list_contacts(self, client):
        if client.username is None:
            client.send({"type": "error", "message": "Not logged in"})
            return

        contacts = self.db.list_contacts(client.username)
        client.send({"type": "contacts", "contacts": contacts})


def setup_logging(config: dict):
    level = getattr(logging, get(config, "logging", "level").upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(get(config, "logging", "file"), encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def main():
    config = load_config("config.json")
    setup_logging(config)
    server = Server(config)
    server.start()


if __name__ == "__main__":
    main()




# What ?
#   I wrote the TCP server. It accepts connections, starts one thread
#   per client and sends each message to the right handler.

# Why ?
#   I used one thread per client because it makes the code easy to
#   understand and allows multiple clients to send simultaneously. I have a
#   dictionary where I store the connection for each username that is
#   logged in. It is with this dictionary that a message is delivered to
#   the right recipient, and I make sure it is protected by a lock because
#   several threads will be adding and removing items from it.

# Classes and methods ?
#   ClientConnection       - a socket, its username and its send method
#   Server.start           - bind, listen and accept in a loop
#   Server.handle_message  - routes messages based on their type
#   _handle_register       - create an account
#   _handle_login          - validate and register the client
#   _handle_text           - save and deliver a text message
#   _handle_add_contact    - add a contact and notify the other user
#   _handle_accept_contact - mark the contact as accepted
#   _handle_list_contacts  - return the caller's contact list

