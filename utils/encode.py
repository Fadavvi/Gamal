"""Encoding utilities - chunking, encoding (base64/hex/custom)."""

import base64


def chunk_data(data, size):
    """Split data into chunks of given size.

    Args:
        data: bytes or str to chunk
        size: chunk size in bytes

    Returns:
        list of byte chunks
    """
    if isinstance(data, str):
        data = data.encode()
    return [data[i:i + size] for i in range(0, len(data), size)]


def encode_hex(data):
    """Encode bytes to hex string."""
    if isinstance(data, str):
        data = data.encode()
    return data.hex()


def decode_hex(hex_string):
    """Decode hex string to bytes."""
    return bytes.fromhex(hex_string)


def encode_base64(data):
    """Encode bytes to base64 string."""
    if isinstance(data, str):
        data = data.encode()
    return base64.b64encode(data).decode()


def decode_base64(b64_string):
    """Decode base64 string to bytes."""
    return base64.b64decode(b64_string)


def encode_custom(data, alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+/"):
    """Encode data using a custom alphabet (base64 variant).

    Args:
        data: bytes to encode
        alphabet: 64-character custom alphabet

    Returns:
        encoded string
    """
    if isinstance(data, str):
        data = data.encode()

    num_alphabet = len(alphabet)
    chunks = chunk_data(data, 3)  # base64 works on 3-byte blocks
    result = []

    for chunk in chunks:
        val = int.from_bytes(chunk, 'big')
        encoded_chunk = ''
        while val > 0:
            encoded_chunk = alphabet[val % num_alphabet] + encoded_chunk
            val //= num_alphabet
        # Pad to multiple of 4 (base64 standard)
        pad_len = (4 - len(encoded_chunk) % 4) % 4
        result.append(encoded_chunk + '=' * pad_len)

    return ''.join(result)


def dns_label_encode(data, max_label=63):
    """Encode data for DNS subdomain labels.

    Splits data into chunks that fit within a single DNS label (63 chars).

    Args:
        data: bytes to encode
        max_label: maximum label length (default 63)

    Returns:
        list of hex-encoded label strings
    """
    if isinstance(data, str):
        data = data.encode()
    return chunk_data(data.hex(), max_label // 2)  # hex doubles size


def dns_labels_decode(labels):
    """Decode DNS subdomain labels back to original bytes.

    Args:
        labels: list of hex-encoded label strings

    Returns:
        decoded bytes
    """
    hex_string = ''.join(labels)
    return decode_hex(hex_string)
