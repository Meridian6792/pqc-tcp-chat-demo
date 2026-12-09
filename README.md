# Post-Quantum Cryptography TCP Chat Demo

A small client/server chat demo that performs a post-quantum authenticated key exchange over TCP, then exchanges messages encrypted with AES-256-GCM.

- **KEM:** ML-KEM-768 (formerly Kyber-768)
- **Signatures:** ML-DSA-65 (formerly Dilithium-65)
- **Transport:** Raw TCP with length-prefixed framing
- **Payload encryption:** AES-256-GCM with keys derived via HKDF-SHA256

> Educational demo only. Not audited, not intended for production use.

## How it works

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    Note over S: Generate long-term ML-DSA-65 keypair
    S->>S: Generate ephemeral ML-KEM-768 keypair
    S->>S: Sign KEM public key with ML-DSA-65
    S->>C: ML-DSA public key
    S->>C: ML-KEM public key
    S->>C: ML-DSA signature over KEM public key
    C->>C: Verify signature
    C->>C: Encapsulate shared secret with ML-KEM public key
    C->>S: KEM ciphertext
    S->>S: Decapsulate shared secret
    Note over C,S: Both derive an AES-256 key via HKDF-SHA256
    C->>S: AES-GCM encrypted message
    S->>C: AES-GCM encrypted reply
```

Each frame on the wire is a 4-byte big-endian length prefix followed by the payload. Encrypted packets are `nonce (12 bytes) || ciphertext || GCM tag (16 bytes)`.

## Project structure

| File | Purpose |
| --- | --- |
| `pqc_common.py` | Algorithm constants, framing helpers, HKDF key derivation, AES-GCM encrypt/decrypt |
| `server.py` | TCP server: KEM keypair generation, signing, handshake, encrypted echo loop |
| `client.py` | TCP client: signature verification, KEM encapsulation, sends three test messages |
| `requirements.txt` | Python dependencies |
| `TROUBLESHOOTING.md` | Documented environment issues and fixes |

## Requirements

- Python 3.10+
- A working `liboqs` native library (`oqs.dll` on Windows), which `liboqs-python` loads at import time
- A CMake + C/C++ toolchain only if `liboqs` needs to be built on first run

Install the Python dependencies:

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

On Windows, if `import oqs` fails with `RuntimeError: No oqs shared libraries found`, the package will try to auto-build `liboqs`. That build requires `cmake` on `PATH` and a C++ toolchain. See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for a full walkthrough.

## Usage

Start the server in one terminal:

```bash
python server.py
```

Start the client in another terminal:

```bash
python client.py
```

Expected output includes:

- `[Client] Server ML-DSA-65 signature verified.`
- Matching shared-secret prefixes on client and server
- Three AES-256-GCM encrypted messages and replies, with hex dumps of the nonce, ciphertext, and auth tag

The server binds `127.0.0.1:9000` and handles a single client connection per run. Edit `HOST` / `PORT` in `server.py` and `client.py` to change the endpoint.

## Security notes

- The server's signing keypair and the KEM keypair are generated in memory at startup and are not persisted, so the server identity changes on every run.
- The client has no pre-shared trust anchor; it verifies that the server's KEM key is signed by the server-provided public key, which demonstrates the mechanism but does not authenticate a known server identity.
- Nonces are random and generated per message, as required by AES-GCM.
- This project is a demonstration of post-quantum primitives, not a hardened secure messaging protocol.
