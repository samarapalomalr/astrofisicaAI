FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY frontend/ frontend/
WORKDIR /app/backend
# baixa os artigos do arXiv e monta o índice durante o build (o texto não vai para o git)
RUN python -m astrofisica_ai.build_index
ENV PORT=8000
CMD uvicorn astrofisica_ai.api:app --host 0.0.0.0 --port ${PORT}
