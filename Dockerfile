FROM python:3.13-slim
WORKDIR /app
# gpg: chave do pedido de credencial do gov.br.
RUN apt-get update && apt-get install -y --no-install-recommends gpg gpg-agent gpgconf && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN INOVASUS_SEGREDO=x INOVASUS_CHAVES_CAMPO=1:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA= \
    INOVASUS_CHAVE_INDICE=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA= python manage.py collectstatic --noinput
RUN useradd --system app
USER app
EXPOSE 8000
CMD ["gunicorn", "-b", "0.0.0.0:8000", "--workers", "3", "--timeout", "90", "--no-control-socket", "inovasus.wsgi"]
