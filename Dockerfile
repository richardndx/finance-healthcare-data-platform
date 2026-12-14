FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 DBT_SEND_ANONYMOUS_USAGE_STATS=false
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN cp dbt/profiles.yml.example dbt/profiles.yml
CMD ["python","src/pipeline.py","demo"]
