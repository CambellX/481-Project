FROM python:3.14

WORKDIR /src

COPY src/ .

RUN pip install -r requirements.txt

CMD ["python3", "app.py"]