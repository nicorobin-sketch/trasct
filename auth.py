import os
import bcrypt
from itsdangerous import URLSafeTimedSerializer, BadSignature
from fastapi import Request, HTTPException, status

SECRET_KEY = os.environ.get("SECRET_KEY", "troque-esta-chave-em-producao-taniellen-sena")
serializer = URLSafeTimedSerializer(SECRET_KEY)
COOKIE_NAME = "sessao_taniellen"
MAX_AGE = 60 * 60 * 24 * 14  # 14 dias


def hash_password(password: str) -> str:
    # bcrypt tem limite de 72 bytes; truncamos com segurança para evitar erro em senhas longas.
    pw_bytes = password.encode("utf-8")[:72]
    return bcrypt.hashpw(pw_bytes, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    pw_bytes = password.encode("utf-8")[:72]
    try:
        return bcrypt.checkpw(pw_bytes, password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_session_token(user_id: int) -> str:
    return serializer.dumps({"user_id": user_id})


def read_session_token(token: str):
    try:
        data = serializer.loads(token, max_age=MAX_AGE)
        return data.get("user_id")
    except BadSignature:
        return None


def get_current_user_id(request: Request):
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    return read_session_token(token)


def require_login(request: Request):
    user_id = get_current_user_id(request)
    if not user_id:
        raise HTTPException(status_code=status.HTTP_303_SEE_OTHER, headers={"Location": "/login"})
    return user_id
