FROM python:3.11-slim

# ffmpeg é necessário para extrair o áudio dos vídeos antes da transcrição
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /code

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Pastas de dados e uploads (graváveis mesmo se o container rodar com usuário sem privilégios)
RUN mkdir -p /code/data /code/app/uploads && chmod -R 777 /code/data /code/app/uploads

# O Hugging Face Spaces expõe a porta 7860 por padrão; outros hosts (Render, Railway, etc.)
# injetam a variável PORT automaticamente.
ENV PORT=7860
EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
