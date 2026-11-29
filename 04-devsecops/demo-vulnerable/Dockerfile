# INTENTIONALLY INSECURE Dockerfile - for the trivy config demo only
FROM python:latest
ADD . /app
RUN pip install -r /app/requirements.txt
EXPOSE 22
CMD python /app/insecure_app.py
