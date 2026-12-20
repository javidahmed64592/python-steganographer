"""Unit tests for the python_steganographer.encryption module."""

import pytest

from python_steganographer import encryption
from python_steganographer.errors import SteganographyError

MOCK_MSG = "Test message for encryption"
MOCK_PIN = "1234"


class TestEncryption:
    """Unit tests for encrypting and decrypting with a PIN."""

    @pytest.mark.parametrize("msg", ["A", MOCK_MSG, "Ünïcödé and emoji 🙂", "x" * 1000])
    def test_encrypt_and_decrypt(self, msg: str) -> None:
        """Test that a message decrypts with the PIN it was encrypted with.

        :param str msg: The message to encrypt
        """
        assert encryption.decrypt(encryption.encrypt(msg, MOCK_PIN), MOCK_PIN) == msg

    def test_payload_size(self) -> None:
        """Test that the payload is the message plus a fixed overhead, with no key in it."""
        payload = encryption.encrypt(MOCK_MSG, MOCK_PIN)
        assert len(payload) == len(MOCK_MSG.encode("utf-8")) + encryption.PAYLOAD_OVERHEAD

    def test_encrypt_uses_new_salt_and_nonce(self) -> None:
        """Test that encrypting the same message twice gives different payloads."""
        first = encryption.encrypt(MOCK_MSG, MOCK_PIN)
        second = encryption.encrypt(MOCK_MSG, MOCK_PIN)
        assert first[: encryption.SALT_SIZE] != second[: encryption.SALT_SIZE]
        assert first != second

    def test_decrypt_wrong_pin(self) -> None:
        """Test that a wrong PIN is refused instead of giving a garbled message."""
        payload = encryption.encrypt(MOCK_MSG, MOCK_PIN)
        with pytest.raises(SteganographyError, match="No message found with this PIN"):
            encryption.decrypt(payload, "4321")

    def test_decrypt_damaged_payload(self) -> None:
        """Test that a payload with a changed byte is refused."""
        payload = bytearray(encryption.encrypt(MOCK_MSG, MOCK_PIN))
        payload[-1] ^= 1
        with pytest.raises(SteganographyError, match="No message found with this PIN"):
            encryption.decrypt(bytes(payload), MOCK_PIN)

    def test_decrypt_payload_too_short(self) -> None:
        """Test that a payload too short to hold a message is refused."""
        with pytest.raises(SteganographyError, match="No message found with this PIN"):
            encryption.decrypt(b"short", MOCK_PIN)

    def test_derive_key(self) -> None:
        """Test that the key depends on both the PIN and the salt."""
        salt = b"s" * encryption.SALT_SIZE
        key = encryption.derive_key(MOCK_PIN, salt)
        assert len(key) == encryption.KEY_SIZE
        assert key == encryption.derive_key(MOCK_PIN, salt)
        assert key != encryption.derive_key("4321", salt)
        assert key != encryption.derive_key(MOCK_PIN, b"t" * encryption.SALT_SIZE)
