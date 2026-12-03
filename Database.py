from sqlalchemy import create_engine
from sqlalchemy.engine import URL

connection_url = URL.create(
    "postgresql+psycopg",
    username="postgres",
    password="UFEMi11@",
    host="localhost",
    port=5432,
    database="financial_rating_ai"
)

engine = create_engine(connection_url)