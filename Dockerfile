FROM python:3.13-alpine
WORKDIR /app
# Tylko moduł reguł i jego interfejs HTTP; kod związany z AWS nie jest potrzebny
COPY zlecenia/__init__.py zlecenia/kontrakt.py zlecenia/reguly.py zlecenia/serwer.py zlecenia/wersja.py zlecenia/
ARG COMMIT=lokalny
ENV COMMIT=$COMMIT PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER 10001
EXPOSE 8080
CMD ["python", "-m", "zlecenia.serwer"]
