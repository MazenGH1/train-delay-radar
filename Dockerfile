FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home radar
COPY radar radar
COPY tests tests
RUN chmod 644 radar/*.py tests/*.py
USER radar
CMD ["python", "-m", "radar", "run"]
