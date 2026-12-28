FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir numpy Pillow
COPY oral_screen.py .
COPY demo_app ./demo_app
COPY study_v7/development.zip study_v7/holdout.zip ./study_v7/
RUN useradd --system --no-create-home demo
USER demo
CMD ["python", "demo_app/serve.py", "--host", "0.0.0.0", "--port", "8765"]
