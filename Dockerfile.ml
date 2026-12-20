FROM python:3.12-slim
WORKDIR /app
COPY ml/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check && useradd --create-home radar
COPY ml ml
RUN chmod 644 ml/*.py
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
USER radar
CMD ["python","-m","ml.features"]
