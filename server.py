import socket
import oqs
from pqc_common import (
    KEM_ALG,
    SIG_ALG,
    send_frame,
    recv_frame,
    derive_aes_key,
    encrypt_message,
    decrypt_message,
)

HOST = "127.0.0.1"
PORT = 9000


def run_server():
    # Generate long-term server signing keypair (ML-DSA-65)
    with oqs.Signature(SIG_ALG) as signer:
        sig_public_key = signer.generate_keypair()

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind((HOST, PORT))
            srv.listen(1)
            print(f"[Server] Listening on {HOST}:{PORT} ({KEM_ALG} + {SIG_ALG})...")

            conn, addr = srv.accept()
            with conn:
                print(f"[Server] Connected by {addr}")

                # 1. Generate ephemeral KEM keypair (ML-KEM-768)
                with oqs.KeyEncapsulation(KEM_ALG) as kem:
                    kem_public_key = kem.generate_keypair()

                    # 2. Sign the KEM public key to authenticate the server
                    signature = signer.sign(kem_public_key)

                    # 3. Send Server Hello (Identity Key, KEM Key, Signature)
                    send_frame(conn, sig_public_key)
                    send_frame(conn, kem_public_key)
                    send_frame(conn, signature)
                    print(f"[Server] Sent signed {KEM_ALG} public key ({len(kem_public_key)} bytes)")

                    # 4. Receive encapsulated ciphertext from client & decapsulate
                    ciphertext = recv_frame(conn)
                    shared_secret = kem.decap_secret(ciphertext)
                    aes_key = derive_aes_key(shared_secret)
                    print(f"[Server] Shared secret established: {shared_secret[:8].hex()}...")

                # 5. Encrypted application loop
                while True:
                    try:
                        encrypted_req = recv_frame(conn)
                    except ConnectionError:
                        print("[Server] Client disconnected.")
                        break

                    # Breakdown of the AES-256-GCM packet
                    nonce = encrypted_req[:12].hex()
                    ciphertext = encrypted_req[12:-16].hex()
                    auth_tag = encrypted_req[-16:].hex()

                    print(f"\n[Encrypted Packet Received ({len(encrypted_req)} bytes)]:")
                    print(f"  Nonce (12B)      : {nonce}")
                    print(f"  Ciphertext       : {ciphertext}")
                    print(f"  GCM Auth Tag (16B): {auth_tag}")

                    msg = decrypt_message(aes_key, encrypted_req)
                    print(f"[Client -> Server (Decrypted)]: {msg}")

                    reply = f"Server received '{msg}'"
                    encrypted_reply = encrypt_message(aes_key, reply)
                    print(f"[Server -> Client (Encrypted Hex)]: {encrypted_reply.hex()}")
                    send_frame(conn, encrypted_reply)


if __name__ == "__main__":
    run_server()
