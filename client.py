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


def run_client():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.connect((HOST, PORT))
        print(f"[Client] Connected to {HOST}:{PORT}")

        # 1. Receive Server Hello
        server_sig_pub = recv_frame(sock)
        server_kem_pub = recv_frame(sock)
        signature = recv_frame(sock)

        # 2. Verify ML-DSA-65 signature
        with oqs.Signature(SIG_ALG) as verifier:
            is_valid = verifier.verify(server_kem_pub, signature, server_sig_pub)
            if not is_valid:
                raise ValueError("Server ML-DSA signature verification failed!")
            print("[Client] Server ML-DSA-65 signature verified.")

        # 3. Encapsulate a fresh shared secret using server's ML-KEM-768 public key
        with oqs.KeyEncapsulation(KEM_ALG) as kem:
            ciphertext, shared_secret = kem.encap_secret(server_kem_pub)
            send_frame(sock, ciphertext)
            print(f"[Client] Sent KEM ciphertext ({len(ciphertext)} bytes)")

        aes_key = derive_aes_key(shared_secret)
        print(f"[Client] Shared secret established: {shared_secret[:8].hex()}...")

        # 4. Send encrypted messages
        for text in ["Hello from PQC client!", "Testing ML-KEM-768 + AES-256-GCM", "Goodbye"]:
            encrypted_msg = encrypt_message(aes_key, text)
            print(f"\n[Client -> Server (Plaintext)]: {text}")
            print(f"[Client -> Server (Encrypted Hex)]: {encrypted_msg.hex()}")
            send_frame(sock, encrypted_msg)

            encrypted_reply = recv_frame(sock)
            print(f"[Server -> Client (Encrypted Hex)]: {encrypted_reply.hex()}")
            print(f"[Server -> Client (Decrypted)]: {decrypt_message(aes_key, encrypted_reply)}")


if __name__ == "__main__":
    run_client()
