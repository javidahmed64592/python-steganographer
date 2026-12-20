"""Encrypt a message with a PIN, and decrypt it again.

The key is derived from the PIN with scrypt and a random salt, and the message is encrypted with AES-GCM.
GCM is authenticated, so a wrong PIN or a damaged payload is detected instead of giving a garbled message.

The payload is the salt, then the nonce, then the ciphertext with its tag. Changing any of the constants here
makes existing images unreadable.
"""

import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from python_steganographer.errors import SteganographyError

SALT_SIZE = 16
NONCE_SIZE = 12
TAG_SIZE = 16
KEY_SIZE = 32
SCRYPT_N = 2**15
SCRYPT_R = 8
SCRYPT_P = 1

PAYLOAD_OVERHEAD = SALT_SIZE + NONCE_SIZE + TAG_SIZE


def derive_key(pin: str, salt: bytes) -> bytes:
    """Derive an AES key from a PIN.

    :param str pin: The PIN that the message is encrypted with
    :param bytes salt: Random salt, stored with the message
    :return bytes: AES key of KEY_SIZE bytes
    """
    kdf = Scrypt(salt=salt, length=KEY_SIZE, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
    return kdf.derive(pin.encode("utf-8"))


def encrypt(msg: str, pin: str) -> bytes:
    """Encrypt a message with a PIN.

    :param str msg: The message to encrypt
    :param str pin: The PIN to encrypt it with
    :return bytes: The salt, nonce and ciphertext with its tag
    """
    salt = os.urandom(SALT_SIZE)
    nonce = os.urandom(NONCE_SIZE)
    ciphertext = AESGCM(derive_key(pin, salt)).encrypt(nonce, msg.encode("utf-8"), None)
    return salt + nonce + ciphertext


def decrypt(payload: bytes, pin: str) -> str:
    """Decrypt a payload made by `encrypt`.

    :param bytes payload: The salt, nonce and ciphertext with its tag
    :param str pin: The PIN that the message was encrypted with
    :return str: The message
    :raises SteganographyError: If the PIN is wrong, or the payload is damaged or isn't a message
    """
    if len(payload) < PAYLOAD_OVERHEAD:
        msg = "No message found with this PIN and algorithm"
        raise SteganographyError(msg)

    salt = payload[:SALT_SIZE]
    nonce = payload[SALT_SIZE : SALT_SIZE + NONCE_SIZE]
    ciphertext = payload[SALT_SIZE + NONCE_SIZE :]
    try:
        plaintext = AESGCM(derive_key(pin, salt)).decrypt(nonce, ciphertext, None)
    except InvalidTag as e:
        msg = "No message found with this PIN and algorithm"
        raise SteganographyError(msg) from e
    return plaintext.decode("utf-8")
