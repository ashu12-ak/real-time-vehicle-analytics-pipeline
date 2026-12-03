
import os
import psycopg2
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

def get_connection():
    try:
        conn = psycopg2.connect(
            dbname=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            host=os.getenv("DB_HOST"),
            port=os.getenv("DB_PORT")
        )

        print("PostgreSQL Connected Successfully!")
        return conn

    except Exception as e:
        print("Database Connection Failed:", e)
        return None


def check_database():
    connection = get_connection()

    if connection:
        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public';
            """)

            tables = cursor.fetchall()

            print("\nAvailable Tables:")

            for table in tables:
                print("-", table[0])

            cursor.close()

        except Exception as e:
            print("Database Check Failed:", e)

        finally:
            connection.close()
            print("\nDatabase Connection Closed!")


if __name__ == "__main__":
    check_database()
