import os

DEFAULTS = {
    "SECRET_KEY": "test-secret-key-with-at-least-16-chars",
    "DB_USER": "test",
    "DB_PASS": "test",
    "POSTGRES_DATABASE": "test",
    "DB_HOST": "localhost",
    "DB_PORT": "5432",
    "DB_SSL_MODE": "disable",
    "OPENAI_API_KEY": "sk-test-placeholder",
    "PINECONE_API_KEY": "pc-test-placeholder",
    "PINECONE_INDEX_HOST": "https://test.svc.pinecone.io",
    "AWS_ACCESS_KEY_ID": "test",
    "AWS_SECRET_ACCESS_KEY": "test",
    "AWS_REGION": "us-east-1",
    "S3_BUCKET_NAME": "test-bucket",
}

for key, value in DEFAULTS.items():
    os.environ.setdefault(key, value)
