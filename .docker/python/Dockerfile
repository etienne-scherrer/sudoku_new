FROM python:3.12-slim

# A tiny file can decode to gigabytes. This still allows a 48 megapixel phone photo.
ENV OPENCV_IO_MAX_IMAGE_PIXELS=60000000

COPY api/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY api/ /app/api/

WORKDIR /app
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
