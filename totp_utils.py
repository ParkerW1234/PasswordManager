import pyotp

def current_totp(secret: str) -> dict:

    totp = pyotp.TOTP(secret)
    code = totp.now()
    remaining = totp.interval - (pyotp.utils.time.time() % totp.interval)
    return {"code": code, "remaining": int(remaining)}
    