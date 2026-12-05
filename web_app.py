
from flask import Flask, render_template, jsonify
import sqlite3
from pathlib import Path

app = Flask(__name__)

# 指定原本的 SQLite 資料庫位置
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "internet_usage.db"


# 連接資料庫
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# 網站首頁
@app.route("/")
def index():
    return render_template("index.html")


# 取得資料庫資料
@app.route("/api/data")
def get_data():
    conn = get_db_connection()

    cursor = conn.cursor()
    cursor.execute("SELECT * FROM internet_usage")
    rows = cursor.fetchall()

    data = [dict(row) for row in rows]

    conn.close()

    return jsonify(data)


if __name__ == "__main__":
    app.run(debug=True)
