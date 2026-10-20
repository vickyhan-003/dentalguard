import hashlib, hmac, secrets

def hash_password(password: str) -> str:
    salt=secrets.token_hex(16);digest=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),210_000)
    return f"pbkdf2_sha256${salt}${digest.hex()}"

def verify_password(password: str, encoded: str) -> bool:
    try:
        _,salt,digest=encoded.split('$');candidate=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),210_000).hex()
        return hmac.compare_digest(candidate,digest)
    except ValueError:return False

def new_token() -> str:return secrets.token_urlsafe(48)

