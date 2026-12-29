import os
import base64
import hashlib

def generate_random_token(length: int = 16) -> str:
    result: str = ""
    pool: list[int] = [(i & 63) for i in os.urandom(length + (length >> 1))]
    while len(result) < length:
        if len(pool) <= 0:
            pool.extend((i & 63) for i in os.urandom(length))
        r = pool.pop(0)
        if r >= 62: continue
        result += "abcdefghijklnmopqrstuvwxyzABCDEFGHIJKLNMOPQRSTUVWXYZ1234567890"[r]
    return result

def generate_random_lower(length: int = 16) -> str:
    result: str = ""
    pool: list[int] = [(i & 63) for i in os.urandom(length * 2)]
    while len(result) < length:
        if len(pool) <= 0:
            pool.extend((i & 63) for i in os.urandom(length * 2))
        r = pool.pop(0)
        if r >= 36: continue
        result += "abcdefghijklnmopqrstuvwxyz1234567890"[r]
    return result

def generate_random_base64(length: int = 43) -> str:
    partie = (length * 3 + 3) // 4
    return base64.urlsafe_b64encode(os.urandom(partie)).decode('ascii')[:length]

def sha256_base64(data):
    if isinstance(data, str):
        data = data.encode('utf-8')
    return base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode('ascii')[:43]

def base64url_decode(data):
    if isinstance(data, str):
        data = data.encode('ascii')
    if len(data) & 3 != 0:
        data += b'=' * (4 - (len(data) & 3))
    return base64.urlsafe_b64decode(data)
