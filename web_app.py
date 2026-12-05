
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
        country = request.args.get("country", "").strip()
        year = request.args.get("year", "").strip()

        query = """
            SELECT id, country, year, usage_rate, data_source
            FROM internet_usage
            WHERE 1=1
        """

        params = []

        if country:
            query += " AND country ILIKE %s"
            params.append(f"%{country}%")

        if year:
            query += " AND year = %s"
            params.append(year)

        query += " ORDER BY id"

        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, params)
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

@app.route("/api/data", methods=["POST"])
def add_data():
    try:
        data = request.get_json()

        country = data.get("country")
        year = data.get("year")
        usage_rate = data.get("usage_rate")
        data_source = data.get("data_source")

        if not country or not year or usage_rate is None:
            return jsonify({"error": "資料不完整"}), 400

        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO internet_usage
                    (country, year, usage_rate, data_source)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id
                """, (country, year, usage_rate, data_source))

                new_id = cursor.fetchone()[0]

        return jsonify({
            "message": "新增成功",
            "id": new_id
        }), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500
