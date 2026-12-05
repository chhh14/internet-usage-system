
import os
import psycopg
from dotenv import load_dotenv
from flask import Flask, render_template, jsonify, request

load_dotenv()

app = Flask(__name__)

DATABASE_URL = os.getenv("DATABASE_URL")

def get_db_connection():
    return psycopg.connect(DATABASE_URL)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/data")
def get_data():
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT id, country, year, usage_rate, data_source
                    FROM internet_usage
                    ORDER BY id
                """)
                rows = cursor.fetchall()

        data = [
            {
                "id": row[0],
                "country": row[1],
                "year": row[2],
                "usage_rate": float(row[3]),
                "data_source": row[4]
            }
            for row in rows
        ]

        return jsonify(data)

    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True)
