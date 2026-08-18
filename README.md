# Sistema Interno — Taniéllen Sena Advogada

Sistema para anexar vídeos de audiências e gerar a transcrição automaticamente
(gratuito, usando o modelo open-source Whisper rodando no próprio servidor —
sem depender de nenhuma API paga).

## Funcionalidades

- Login para múltiplos usuários (equipe do escritório)
- Upload de vídeo de audiência
- Transcrição automática do áudio (em português)
- Histórico de audiências com busca por título/processo
- Edição do texto transcrito
- Download da transcrição em Word (.docx)
- Cadastro/gerenciamento de usuários (admin)

## Rodando localmente (para testar)

```bash
pip install -r requirements.txt
ADMIN_EMAIL=voce@escritorio.com ADMIN_PASSWORD=escolha-uma-senha uvicorn app.main:app --reload
```

Acesse http://localhost:8000 e entre com o e-mail/senha definidos acima.

## Rodando com Docker

```bash
docker build -t sistema-taniellen .
docker run -p 8000:7860 --env-file .env sistema-taniellen
```

## Publicando online gratuitamente

Veja o arquivo **Guia de Publicação.docx** incluído — é um passo a passo
completo e não-técnico para publicar este sistema gratuitamente no
Hugging Face Spaces.

## Variáveis de ambiente

Veja `.env.example` para a lista completa. As principais:

- `ADMIN_EMAIL` / `ADMIN_PASSWORD` / `ADMIN_NAME` — conta criada automaticamente no primeiro uso
- `ESCRITORIO_NOME` — nome exibido no topo do sistema
- `SECRET_KEY` — chave de segurança do login (troque por algo aleatório)
- `WHISPER_MODEL_SIZE` — tamanho do modelo de transcrição (tiny/base/small/medium/large-v3)
- `DATABASE_URL` — opcional; se não for definida, usa um arquivo SQLite local

## Observações importantes

- **Transcrição é feita localmente pelo servidor**, sem custo por uso e sem
  enviar os vídeos para nenhum serviço externo pago. Isso significa que o
  tempo de processamento depende do hardware do servidor: em um plano
  gratuito (CPU, sem placa de vídeo), transcrever 1 hora de audiência pode
  levar entre 15 e 40 minutos, dependendo do tamanho do modelo escolhido.
- **Os vídeos enviados são apagados automaticamente** após a transcrição
  (só o texto é mantido), para economizar espaço em disco.
- Em hospedagens gratuitas, o armazenamento normalmente **não é permanente**
  por padrão — por isso o guia de publicação recomenda conectar um banco de
  dados gratuito (Supabase) para garantir que o histórico de audiências
  nunca seja perdido.
