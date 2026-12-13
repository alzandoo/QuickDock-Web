"""Small self-contained authentication helpers (PBKDF2 + HS256 tokens)."""
import base64, hashlib, hmac, json, os, secrets, time
from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as m

APP_ENV = os.getenv("APP_ENV", "development").lower()
TOKEN_SECRET = os.getenv("QUICKDOCK_SECRET_KEY")

if not TOKEN_SECRET:
    if APP_ENV == "production":
        raise RuntimeError(
            "QUICKDOCK_SECRET_KEY must be set when APP_ENV=production"
        )
    TOKEN_SECRET = "CHANGE-ME-quickdock-development-secret-before-deployment"

TOKEN_TTL_SECONDS = 60 * 60 * 24 * 7

def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 310_000)
    return f"pbkdf2_sha256$310000${_b64(salt)}${_b64(digest)}"

def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds, salt, expected = encoded.split('$')
        if algorithm != 'pbkdf2_sha256': return False
        actual = hashlib.pbkdf2_hmac('sha256', password.encode(), base64.urlsafe_b64decode(salt+'=='), int(rounds))
        return hmac.compare_digest(_b64(actual), expected)
    except Exception:
        return False

def create_token(user_id: int, username: str) -> str:
    header = _b64(json.dumps({'alg':'HS256','typ':'JWT'}, separators=(',',':')).encode())
    payload = _b64(json.dumps({'sub':str(user_id),'username':username,'exp':int(time.time())+TOKEN_TTL_SECONDS}, separators=(',',':')).encode())
    body = f'{header}.{payload}'
    signature = _b64(hmac.new(TOKEN_SECRET.encode(), body.encode(), hashlib.sha256).digest())
    return f'{body}.{signature}'

def decode_token(token: str) -> dict:
    try:
        header, payload, signature = token.split('.')
        body = f'{header}.{payload}'
        expected = _b64(hmac.new(TOKEN_SECRET.encode(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected): raise ValueError('signature')
        data = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        if int(data['exp']) < int(time.time()): raise ValueError('expired')
        return data
    except Exception:
        raise HTTPException(status_code=401, detail='Session expired. Please log in again.')

def get_user_id(request: Request) -> int:
    auth = request.headers.get('Authorization', '')
    if not auth.startswith('Bearer '):
        raise HTTPException(status_code=401, detail='Please log in to continue.')
    return int(decode_token(auth[7:])['sub'])
