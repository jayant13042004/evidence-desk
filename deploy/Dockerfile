FROM python:3.12-slim
RUN useradd -m -u 1000 demo
WORKDIR /home/demo/app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=demo:demo . .
RUN chown demo:demo /home/demo/app
USER demo
ENV HOME=/home/demo FASTEMBED_CACHE_PATH=/home/demo/models
EXPOSE 7860
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "7860"]
