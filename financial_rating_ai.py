import psycopg

def connect_db():
    connection = psycopg.connect(
        dbname="financial_ai",
        user="postgres",
        password="UFEMi11@",
        host="localhost",
        port="5432"
    )

    return connection