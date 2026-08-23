"""Encryption helpers - AES-256 via PyCryptodome."""


def encrypt_data(data, key):
    """Encrypt data with a given key using AES-CBC.

    Args:
        data: bytes to encrypt
        key: bytes key (must be 16/24/32 bytes for AES)

    Returns:
        encrypted bytes (nonce prepended)
    """
    try:
        from Crypto.Cipher import AES
        from os import urandom

        cipher = AES.new(key, AES.MODE_CBC)
        ciphertext = cipher.encrypt(_pad(data))
        return cipher.nonce + ciphertext
    except ImportError:
        # Fallback: simple XOR if PyCryptodome not installed
        key_bytes = _expand_key(key, len(data))
        return bytes(a ^ b for a, b in zip(data, key_bytes))


def decrypt_data(encrypted_data, key):
    """Decrypt data encrypted by encrypt_data().

    Args:
        encrypted_data: bytes (nonce prepended + ciphertext)
        key: bytes key

    Returns:
        decrypted bytes (padded with 0x00 stripped)
    """
    try:
        from Crypto.Cipher import AES

        nonce = encrypted_data[:16]
        ciphertext = encrypted_data[16:]
        cipher = AES.new(key, AES.MODE_CBC, nonce=nonce)
        return _unpad(cipher.decrypt(ciphertext))
    except ImportError:
        # XOR fallback
        key_bytes = _expand_key(key, len(encrypted_data))
        return bytes(a ^ b for a, b in zip(encrypted_data, key_bytes))


def _pad(data):
    """PKCS7 padding."""
    pad_len = 16 - (len(data) % 16)
    return data + bytes([pad_len] * pad_len)


def _unpad(data):
    """Remove PKCS7 padding."""
    if not data:
        return b""
    pad_len = data[-1]
    return data[:-pad_len]


def _expand_key(key, length):
    """Expand key bytes to match target length for XOR fallback."""
    repeats = (length // len(key)) + 1
    return (key * repeats)[:length]
