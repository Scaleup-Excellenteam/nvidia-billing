# Billing/Dockerfile

FROM python:3.11-slim

WORKDIR /app

# Install dependencies (use project-root context paths explicitly)
COPY Billing/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Copy only the Billing package into the image at /app/Billing
COPY Billing /app/Billing

EXPOSE 8000

# Launch the FastAPI app
CMD ["uvicorn", "Billing.controller:app", "--host", "0.0.0.0", "--port", "8000"]