import os
import struct
import socket
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEM_ALG = "ML-KEM-768"
SIG_ALG = "ML-DSA-65"


def send_frame(sock: socket.socket, data: bytes) -> None:
    """Send a 4-byte length prefix followed by the payload."""
    sock.sendall(struct.pack("!I", len(data)) + data)


def recv_frame(sock: socket.socket) -> bytes:
    """Receive a 4-byte length prefix and the exact payload."""
    raw_len = _recv_exact(sock, 4)
    if not raw_len:
        raise ConnectionError("Socket closed while reading frame length")
    msg_len = struct.unpack("!I", raw_len)[0]
    return _recv_exact(sock, msg_len)


def _recv_exact(sock: socket.socket, num_bytes: int) -> bytes:
    buf = bytearray()
    while len(buf) < num_bytes:
        chunk = sock.recv(num_bytes - len(buf))
        if not chunk:
            raise ConnectionError("Socket closed prematurely")
        buf.extend(chunk)
    return bytes(buf)


def derive_aes_key(shared_secret: bytes) -> bytes:
    """Derive a 256-bit AES key from the ML-KEM shared secret."""
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"pqc-tcp-chat-v1",
    ).derive(shared_secret)


def encrypt_message(aes_key: bytes, plaintext: str) -> bytes:
    """Encrypt text using AES-256-GCM (returns 12-byte nonce + ciphertext)."""
    nonce = os.urandom(12)
    ciphertext = AESGCM(aes_key).encrypt(nonce, plaintext.encode("utf-8"), None)
    return nonce + ciphertext


def decrypt_message(aes_key: bytes, packet: bytes) -> str:
    """Decrypt a packet produced by encrypt_message."""
    nonce, ciphertext = packet[:12], packet[12:]
    plaintext = AESGCM(aes_key).decrypt(nonce, ciphertext, None)
    return plaintext.decode("utf-8")
