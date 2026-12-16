FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY scripts/generate_data.py scripts/retrain.py ./
COPY deployment/docker/serve.py ./
RUN pip install --no-cache-dir 'numpy==1.26.4' 'pandas==2.2.3' 'scikit-learn==1.6.1' 'joblib==1.4.2' 'prometheus-client==0.21.1' . \
    && python generate_data.py && python retrain.py
USER 10001
EXPOSE 8000
CMD ["python", "serve.py"]
