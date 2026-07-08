FROM python:3.11-slim

# openssh-client: ansible-runner shells out to `ssh` to reach the fleet.
# git: some ansible-galaxy roles/collections resolve dependencies via git.
RUN apt-get update && apt-get install -y --no-install-recommends \
        openssh-client \
        git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

RUN mkdir -p /runner

ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
