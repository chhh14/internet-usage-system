
import os
import json
import urllib.request
import urllib.parse

import psycopg
from dotenv import load_dotenv
from flask import Flask, render_template, jsonify, request

load_dotenv()

app = Flask(__name__)

DATABASE_URL = os.getenv("DATABASE_URL")

# World Bank 網路使用率指標
WORLD_BANK_INDICATOR = "IT.NET.USER.ZS"
WORLD_BANK_BASE = "https://api.worldbank.org/v2"


# ==============================
# 資料庫連線
# ==============================

def get_db_connection():
    return psycopg.connect(DATABASE_URL)


# ==============================
# World Bank API 工具
# ==============================

def get_world_bank_data(url):
    """向 World Bank API 取得資料"""

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Internet-Usage-System"}
    )

    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not isinstance(result, list) or len(result) < 2:
        return []

    return result[1] or []


def get_api_url(country="all", year=""):
    """建立 World Bank API 網址"""

    params = {
        "format": "json",
        "per_page": "20000"
    }

    if year:
        params["date"] = year

    query_string = urllib.parse.urlencode(params)

    return (
        f"{WORLD_BANK_BASE}/country/{country}"
        f"/indicator/{WORLD_BANK_INDICATOR}?{query_string}"
    )


def format_world_bank_data(rows):
    """整理 API 回傳資料"""

    result = []

    for row in rows:
        value = row.get("value")
        country = row.get("country", {}).get("value")
        region = row.get("region", {}).get("value")

        # 排除沒有數值及世界銀行的統計集合項目
        if value is None or not country or region == "Aggregates":
            continue

        result.append({
            "country": country,
            "country_code": row.get("countryiso3code"),
            "year": int(row["date"]),
            "usage_rate": round(float(value), 2),
            "data_source": "World Bank（ITU）"
        })

    return result


# ==============================
# 首頁
# ==============================

@app.route("/")
def index():
    return render_template("index.html")


# ==============================
# 原本的資料庫查詢功能
# ==============================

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


# ==============================
# 新增資料
# ==============================

@app.route("/api/data", methods=["POST"])
def add_data():
    try:
        data = request.get_json()

        country = data.get("country")
        year = data.get("year")
        usage_rate = data.get("usage_rate")
        data_source = data.get("data_source")

        if not country or year is None or usage_rate is None:
            return jsonify({"error": "資料不完整"}), 400

        year = int(year)
        usage_rate = float(usage_rate)

        if year < 1900 or year > 2100:
            return jsonify({"error": "年份不正確"}), 400

        if usage_rate < 0 or usage_rate > 100:
            return jsonify({"error": "網路使用率必須介於 0 到 100"}), 400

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


# ==============================
# 修改資料
# ==============================

@app.route("/api/data/<int:data_id>", methods=["PUT"])
def update_data(data_id):
    try:
        data = request.get_json()

        country = data.get("country")
        year = data.get("year")
        usage_rate = data.get("usage_rate")
        data_source = data.get("data_source")

        if not country or not data_source or year is None or usage_rate is None:
            return jsonify({"error": "資料不完整"}), 400

        year = int(year)

        if year < 1900 or year > 2100:
            return jsonify({"error": "年份不正確"}), 400

        usage_rate = float(usage_rate)

        if usage_rate < 0 or usage_rate > 100:
            return jsonify({"error": "網路使用率必須介於 0 到 100"}), 400

        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    UPDATE internet_usage
                    SET country = %s,
                        year = %s,
                        usage_rate = %s,
                        data_source = %s
                    WHERE id = %s
                    RETURNING id
                """, (country, year, usage_rate, data_source, data_id))

                result = cursor.fetchone()

        if result is None:
            return jsonify({"error": "找不到這筆資料"}), 404

        return jsonify({
            "message": "修改成功",
            "id": data_id
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==============================
# 刪除資料
# ==============================

@app.route("/api/data/<int:data_id>", methods=["DELETE"])
def delete_data(data_id):
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    DELETE FROM internet_usage
                    WHERE id = %s
                    RETURNING id
                """, (data_id,))

                result = cursor.fetchone()

        if result is None:
            return jsonify({"error": "找不到這筆資料"}), 404

        return jsonify({
            "message": "刪除成功",
            "id": data_id
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==============================
# 外部 API：取得國家清單
# ==============================

@app.route("/api/worldbank/countries")
def world_bank_countries():
    try:
        url = f"{WORLD_BANK_BASE}/country?format=json&per_page=400"
        rows = get_world_bank_data(url)

        countries = []

        for row in rows:
            region = row.get("region", {}).get("value")

            if region == "Aggregates":
                continue

            country_id = row.get("id")
            country_name = row.get("name")

            if country_id and country_name:
                countries.append({
                    "code": country_id,
                    "name": country_name
                })

        countries.sort(key=lambda x: x["name"])

        return jsonify(countries)

    except Exception as e:
        return jsonify({"error": str(e)}), 502


# ==============================
# 外部 API：查詢單一國家或全球資料
# ==============================

@app.route("/api/worldbank/usage")
def world_bank_usage():
    try:
        year = request.args.get("year", "").strip()
        country = request.args.get("country", "all").strip()

        if not year.isdigit() or len(year) != 4:
            return jsonify({"error": "請輸入正確的四位數年份"}), 400

        if country != "all":
            if not country.isalnum() or len(country) not in (2, 3):
                return jsonify({"error": "國家代碼不正確"}), 400

        url = get_api_url(country, year)
        rows = get_world_bank_data(url)

        data = format_world_bank_data(rows)

        # 依使用率由高到低排序
        data.sort(
            key=lambda x: x["usage_rate"],
            reverse=True
        )

        return jsonify({
            "year": int(year),
            "country": country,
            "total": len(data),
            "data": data,
            "data_source": "World Bank（ITU）",
            "saved_to_database": False
        })

    except Exception as e:
        return jsonify({
            "error": "無法取得 World Bank 資料：" + str(e)
        }), 502


# ==============================
# 啟動 Flask
# ==============================

if __name__ == "__main__":
    app.run(debug=True)
