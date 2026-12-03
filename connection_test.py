from sqlalchemy import text
from Database import engine

try:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))

        print("Database connected successfully!")
        print(result.scalar())

except Exception as e:
    print("Connection failed:")
    print(e)