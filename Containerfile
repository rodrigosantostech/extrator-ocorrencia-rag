FROM python:3.12-slim

LABEL maintainer="Extrator Ocorrências — MBA IA"
LABEL description="Protótipo acadêmico: extrator de ocorrências com RAG"

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml .
COPY src/ src/
COPY data/ data/
COPY tests/ tests/

RUN pip install --no-cache-dir -e ".[test]"

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

EXPOSE 5000

CMD ["python", "-m", "extrator_ocorrencia", "servidor"]
