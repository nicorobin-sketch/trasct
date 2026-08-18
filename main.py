import os
import shutil
import uuid
import datetime

from fastapi import FastAPI, Request, Depends, UploadFile, File, Form, BackgroundTasks, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import or_

from . import models
from .database import engine, SessionLocal, get_db
from .auth import (
    hash_password, verify_password, create_session_token, get_current_user_id,
    COOKIE_NAME,
)
from .transcription import transcribe_video

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(BASE_DIR, "app", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "data"), exist_ok=True)

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Taniéllen Sena Advogada - Sistema Interno")
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))

ESCRITORIO_NOME = os.environ.get("ESCRITORIO_NOME", "Taniéllen Sena Advogada")


def seed_admin():
    db = SessionLocal()
    try:
        if db.query(models.User).count() == 0:
            admin_email = os.environ.get("ADMIN_EMAIL", "admin@escritorio.com")
            admin_password = os.environ.get("ADMIN_PASSWORD", "mudar123")
            admin_name = os.environ.get("ADMIN_NAME", "Administrador(a)")
            user = models.User(
                name=admin_name,
                email=admin_email,
                password_hash=hash_password(admin_password),
                is_admin=1,
            )
            db.add(user)
            db.commit()
            print(f"[INFO] Usuario administrador criado: {admin_email} / senha inicial: {admin_password}")
    finally:
        db.close()


seed_admin()


def current_user(request: Request, db: Session = Depends(get_db)):
    user_id = get_current_user_id(request)
    if not user_id:
        return None
    return db.query(models.User).filter(models.User.id == user_id).first()


def login_required(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)
    return user


@app.exception_handler(401)
async def unauthorized_handler(request: Request, exc):
    return RedirectResponse(url="/login", status_code=303)


# ---------------- LOGIN ----------------

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, erro: str = None):
    return templates.TemplateResponse(request, "login.html", {"erro": erro, "escritorio": ESCRITORIO_NOME})


@app.post("/login")
def login_submit(request: Request, email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == email.strip().lower()).first()
    if not user or not verify_password(password, user.password_hash):
        return RedirectResponse(url="/login?erro=Email+ou+senha+invalidos", status_code=303)
    token = create_session_token(user.id)
    resp = RedirectResponse(url="/", status_code=303)
    resp.set_cookie(COOKIE_NAME, token, httponly=True, max_age=60 * 60 * 24 * 14)
    return resp


@app.get("/logout")
def logout():
    resp = RedirectResponse(url="/login", status_code=303)
    resp.delete_cookie(COOKIE_NAME)
    return resp


# ---------------- DASHBOARD / LISTA ----------------

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, q: str = "", db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    query = db.query(models.Hearing)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(models.Hearing.title.ilike(like), models.Hearing.reference.ilike(like)))
    hearings = query.order_by(models.Hearing.created_at.desc()).all()
    return templates.TemplateResponse(request, "dashboard.html", {
        "user": user, "hearings": hearings, "q": q, "escritorio": ESCRITORIO_NOME,
    })


def process_hearing(hearing_id: int, video_path: str):
    db = SessionLocal()
    try:
        hearing = db.query(models.Hearing).filter(models.Hearing.id == hearing_id).first()
        if not hearing:
            return
        try:
            text, duration = transcribe_video(video_path)
            hearing.transcript = text
            hearing.duration_seconds = duration
            hearing.status = "concluida"
        except Exception as e:
            hearing.status = "erro"
            hearing.error_message = str(e)[:2000]
        hearing.updated_at = datetime.datetime.utcnow()
        db.commit()
    finally:
        db.close()
        if os.path.exists(video_path):
            try:
                os.remove(video_path)
            except OSError:
                pass


@app.post("/upload")
def upload_hearing(
    request: Request,
    background_tasks: BackgroundTasks,
    title: str = Form(...),
    reference: str = Form(""),
    hearing_date: str = Form(""),
    video: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    ext = os.path.splitext(video.filename or "")[1] or ".mp4"
    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest_path = os.path.join(UPLOAD_DIR, safe_name)
    with open(dest_path, "wb") as f:
        shutil.copyfileobj(video.file, f)

    hearing = models.Hearing(
        title=title.strip(),
        reference=reference.strip() or None,
        hearing_date=hearing_date.strip() or None,
        original_filename=video.filename,
        status="processando",
        created_by=user.id,
    )
    db.add(hearing)
    db.commit()
    db.refresh(hearing)

    background_tasks.add_task(process_hearing, hearing.id, dest_path)

    return RedirectResponse(url=f"/audiencias/{hearing.id}", status_code=303)


# ---------------- DETALHE / EDICAO ----------------

@app.get("/audiencias/{hearing_id}", response_class=HTMLResponse)
def hearing_detail(request: Request, hearing_id: int, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    hearing = db.query(models.Hearing).filter(models.Hearing.id == hearing_id).first()
    if not hearing:
        raise HTTPException(status_code=404)
    return templates.TemplateResponse(request, "audiencia_detail.html", {
        "user": user, "h": hearing, "escritorio": ESCRITORIO_NOME,
    })


@app.get("/audiencias/{hearing_id}/status")
def hearing_status(hearing_id: int, db: Session = Depends(get_db)):
    hearing = db.query(models.Hearing).filter(models.Hearing.id == hearing_id).first()
    if not hearing:
        raise HTTPException(status_code=404)
    return JSONResponse({"status": hearing.status, "error": hearing.error_message})


@app.post("/audiencias/{hearing_id}/salvar")
def hearing_save(
    request: Request,
    hearing_id: int,
    title: str = Form(...),
    reference: str = Form(""),
    hearing_date: str = Form(""),
    transcript: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    hearing = db.query(models.Hearing).filter(models.Hearing.id == hearing_id).first()
    if not hearing:
        raise HTTPException(status_code=404)
    hearing.title = title.strip()
    hearing.reference = reference.strip() or None
    hearing.hearing_date = hearing_date.strip() or None
    hearing.transcript = transcript
    hearing.updated_at = datetime.datetime.utcnow()
    db.commit()
    return RedirectResponse(url=f"/audiencias/{hearing_id}?salvo=1", status_code=303)


@app.post("/audiencias/{hearing_id}/excluir")
def hearing_delete(request: Request, hearing_id: int, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    hearing = db.query(models.Hearing).filter(models.Hearing.id == hearing_id).first()
    if hearing:
        db.delete(hearing)
        db.commit()
    return RedirectResponse(url="/", status_code=303)


@app.get("/audiencias/{hearing_id}/download")
def hearing_download(hearing_id: int, db: Session = Depends(get_db)):
    from docx import Document
    hearing = db.query(models.Hearing).filter(models.Hearing.id == hearing_id).first()
    if not hearing:
        raise HTTPException(status_code=404)
    doc = Document()
    doc.add_heading(hearing.title, level=1)
    meta = []
    if hearing.reference:
        meta.append(f"Processo/Cliente: {hearing.reference}")
    if hearing.hearing_date:
        meta.append(f"Data: {hearing.hearing_date}")
    if meta:
        doc.add_paragraph(" | ".join(meta))
    doc.add_paragraph("")
    for line in (hearing.transcript or "").split("\n"):
        doc.add_paragraph(line)
    out_path = os.path.join(UPLOAD_DIR, f"transcricao_{hearing.id}.docx")
    doc.save(out_path)
    return FileResponse(out_path, filename=f"{hearing.title}.docx")


# ---------------- USUARIOS (somente admin) ----------------

@app.get("/usuarios", response_class=HTMLResponse)
def usuarios_page(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    if not user.is_admin:
        raise HTTPException(status_code=403)
    users = db.query(models.User).order_by(models.User.created_at).all()
    return templates.TemplateResponse(request, "usuarios.html", {
        "user": user, "users": users, "escritorio": ESCRITORIO_NOME,
    })


@app.post("/usuarios")
def usuarios_create(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    is_admin: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    if not user.is_admin:
        raise HTTPException(status_code=403)
    email_norm = email.strip().lower()
    if db.query(models.User).filter(models.User.email == email_norm).first():
        return RedirectResponse(url="/usuarios?erro=Email+ja+cadastrado", status_code=303)
    new_user = models.User(
        name=name.strip(),
        email=email_norm,
        password_hash=hash_password(password),
        is_admin=1 if is_admin == "on" else 0,
    )
    db.add(new_user)
    db.commit()
    return RedirectResponse(url="/usuarios", status_code=303)


@app.post("/usuarios/{user_id}/excluir")
def usuarios_delete(request: Request, user_id: int, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    if not user.is_admin:
        raise HTTPException(status_code=403)
    if user_id == user.id:
        return RedirectResponse(url="/usuarios?erro=Voce+nao+pode+excluir+seu+proprio+usuario", status_code=303)
    target = db.query(models.User).filter(models.User.id == user_id).first()
    if target:
        db.delete(target)
        db.commit()
    return RedirectResponse(url="/usuarios", status_code=303)
