
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db import get_connection

app = FastAPI(title="Real-Time Vehicle Analytics API")

# Allow React frontend to communicate with backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Vehicle Analytics API is running!"
    }


@app.get("/api/vehicles")
def get_vehicles():
    connection = get_connection()

    if connection is None:
        return {"error": "Database connection failed"}

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT id, vehicle_id, color, timestamp, direction
            FROM vehicle_analytics
            ORDER BY timestamp DESC
            LIMIT 50;
        """)

        rows = cursor.fetchall()

        vehicles = [
            {
                "id": row[0],
                "vehicle_id": row[1],
                "color": row[2],
                "timestamp": row[3].isoformat() if row[3] else None,
                "direction": row[4]
            }
            for row in rows
        ]

        cursor.close()
        return {"vehicles": vehicles}

    finally:
        connection.close()


@app.get("/api/total")
def get_total():
    connection = get_connection()

    if connection is None:
        return {"error": "Database connection failed"}

    try:
        cursor = connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM vehicle_analytics")
        total = cursor.fetchone()[0]
        cursor.close()

        return {"total_vehicles": total}

    finally:
        connection.close()


@app.get("/api/colors")
def get_colors():
    connection = get_connection()

    if connection is None:
        return {"error": "Database connection failed"}

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT color, COUNT(*)
            FROM vehicle_analytics
            GROUP BY color;
        """)

        rows = cursor.fetchall()
        cursor.close()

        return {
            "color_breakdown": [
                {"color": row[0], "count": row[1]}
                for row in rows
            ]
        }

    finally:
        connection.close()
