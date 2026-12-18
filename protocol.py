import json
import struct

HEADER_FORMAT = "!I"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)

MAX_PAYLOAD_SIZE = 10 * 1024 * 1024


class ProtocolError(Exception):
    pass


def encode_message(message: dict) -> bytes:
    try:
        payload = json.dumps(message, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProtocolError(f"Message is not JSON-serialisable: {exc}") from exc

    if len(payload) > MAX_PAYLOAD_SIZE:
        raise ProtocolError(
            f"Payload too large: {len(payload)} bytes (max {MAX_PAYLOAD_SIZE})"
        )

    header = struct.pack(HEADER_FORMAT, len(payload))
    return header + payload


def decode_payload(payload: bytes) -> dict:
    try:
        text = payload.decode("utf-8")
        message = json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError(f"Invalid payload: {exc}") from exc

    if not isinstance(message, dict):
        raise ProtocolError("Payload must be a JSON object, not a list or value")

    return message


def recv_exact(sock, num_bytes: int) -> bytes:
    chunks = []
    remaining = num_bytes

    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            raise ConnectionError("Connection closed by peer")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)


def recv_message(sock) -> dict:
    header = recv_exact(sock, HEADER_SIZE)
    (length,) = struct.unpack(HEADER_FORMAT, header)

    if length > MAX_PAYLOAD_SIZE:
        raise ProtocolError(
            f"Declared payload too large: {length} bytes (max {MAX_PAYLOAD_SIZE})"
        )

    payload = recv_exact(sock, length)
    return decode_payload(payload)


def send_message(sock, message: dict) -> None:
    sock.sendall(encode_message(message))

    


# What ?
# I established th ewire protocol that will be used by both the client and the server
#newline-delimited JSON overfTCP.

# Why ?
# I used TCP since it is a byte stream without any message boundaries,
# thus I needed some sort of a delimiter. A newline was the simplest
# choice and at the same time it ensures that traffic remains readable
# in Wireshark, which makes protocol analysis for the report easier.
# I included the maximum size restriction to prevent any malicious
# peer from exhausting server memory.

# methods ?
# send_message - encodes the provided dict into JSON + newline and sends it all
# recv_message - reads one line and  returns the decoded dict