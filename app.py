from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import jwt
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
from db import init_db, get_db
import sqlite3

load_dotenv()

app = Flask(__name__)
CORS(app)

# Configuration
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "your-secret-key-change-this")
app.config["DATABASE"] = os.getenv("DATABASE", "the-barber-cut.db")

# Initialize database
with app.app_context():
    init_db()

print("Banco usado:", app.config["DATABASE"])


# JWT Token generation
def generate_token(user_id):
    payload = {"user_id": user_id, "exp": datetime.utcnow() + timedelta(days=30)}
    return jwt.encode(payload, app.config["SECRET_KEY"], algorithm="HS256")


def verify_token(token):
    try:
        payload = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
        return payload["user_id"]
    except:
        return None


def get_auth_user():
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        return None
    try:
        token = auth_header.split(" ")[1]
        return verify_token(token)
    except:
        return None


# Authentication Routes
@app.route("/api/auth/signup", methods=["POST"])
def signup():
    try:
        data = request.get_json()

        if not data:
            return jsonify({"error": "Invalid request body"}), 400

        required_fields = ["name", "email", "password", "phone"]
        missing_fields = [k for k in required_fields if k not in data]

        if missing_fields:
            return (
                jsonify(
                    {"error": f'Missing required fields: {", ".join(missing_fields)}'}
                ),
                400,
            )

        # Validate email format
        if "@" not in data["email"]:
            return jsonify({"error": "Invalid email format"}), 400

        # Validate password length
        if len(data["password"]) < 6:
            return jsonify({"error": "Password must be at least 6 characters"}), 400

        db = get_db()

        # Check if user exists
        existing = db.execute(
            "SELECT id FROM users WHERE email = ?", (data["email"],)
        ).fetchone()
        if existing:
            return jsonify({"error": "User already exists"}), 409

        # Create new user
        hashed_password = generate_password_hash(data["password"])
        db.execute(
            "INSERT INTO users (name, email, phone, password) VALUES (?, ?, ?, ?)",
            (data["name"], data["email"], data["phone"], hashed_password),
        )
        db.commit()

        user_id = db.execute(
            "SELECT id FROM users WHERE email = ?", (data["email"],)
        ).fetchone()[0]
        token = generate_token(user_id)

        return (
            jsonify(
                {
                    "message": "User created successfully",
                    "token": token,
                    "user_id": user_id,
                }
            ),
            201,
        )

    except Exception as e:
        print(f"[v0] Signup error: {str(e)}")
        return jsonify({"error": f"Server error: {str(e)}"}), 500


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json()

    if not all(k in data for k in ("email", "password")):
        return jsonify({"error": "Missing required fields"}), 400

    db = get_db()
    user = db.execute(
        "SELECT id, password FROM users WHERE email = ?", (data["email"],)
    ).fetchone()

    if not user or not check_password_hash(user[1], data["password"]):
        return jsonify({"error": "Invalid credentials"}), 401

    token = generate_token(user[0])

    return (
        jsonify({"message": "Login successful", "token": token, "user_id": user[0]}),
        200,
    )


# Services Routes
@app.route("/api/services", methods=["GET"])
def get_services():
    db = get_db()
    services = db.execute("SELECT * FROM services").fetchall()

    return jsonify([{"id": s[0], "name": s[1], "price": s[2]} for s in services]), 200


# Professionals Routes
@app.route("/api/professionals", methods=["GET"])
def get_professionals():
    db = get_db()
    professionals = db.execute(
        "SELECT id, name, specialty FROM professionals"
    ).fetchall()

    return (
        jsonify([{"id": p[0], "name": p[1], "specialty": p[2]} for p in professionals]),
        200,
    )


# Scheduling Routes
@app.route("/api/appointments", methods=["POST"])
def create_appointment():
    user_id = get_auth_user()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()

    if not all(
        k in data
        for k in (
            "service_id",
            "professional_id",
            "appointment_date",
            "appointment_time",
        )
    ):
        return jsonify({"error": "Missing required fields"}), 400

    db = get_db()

    db.execute(
        """INSERT INTO appointments 
           (user_id, service_id, professional_id, appointment_date, appointment_time, status)
           VALUES (?, ?, ?, ?, ?, 'scheduled')""",
        (
            user_id,
            data["service_id"],
            data["professional_id"],
            data["appointment_date"],
            data["appointment_time"],
        ),
    )
    db.commit()

    appointment_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

    return (
        jsonify(
            {
                "message": "Appointment created successfully",
                "appointment_id": appointment_id,
            }
        ),
        201,
    )


@app.route("/api/appointments", methods=["GET"])
def get_appointments():
    user_id = get_auth_user()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    db = get_db()
    appointments = db.execute(
        """SELECT a.id, a.appointment_date, a.appointment_time, s.name as service, 
                  p.name as professional, a.status
           FROM appointments a
           JOIN services s ON a.service_id = s.id
           JOIN professionals p ON a.professional_id = p.id
           WHERE a.user_id = ?
           ORDER BY a.appointment_date DESC""",
        (user_id,),
    ).fetchall()

    return (
        jsonify(
            [
                {
                    "id": a[0],
                    "date": a[1],
                    "time": a[2],
                    "service": a[3],
                    "professional": a[4],
                    "status": a[5],
                }
                for a in appointments
            ]
        ),
        200,
    )


# Payment Routes
@app.route("/api/payments", methods=["POST"])
def create_payment():
    user_id = get_auth_user()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()

    if not all(k in data for k in ("appointment_id", "method", "amount")):
        return jsonify({"error": "Missing required fields"}), 400

    db = get_db()

    db.execute(
        """INSERT INTO payments 
           (appointment_id, user_id, method, amount, status)
           VALUES (?, ?, ?, ?, 'completed')""",
        (data["appointment_id"], user_id, data["method"], data["amount"]),
    )
    db.commit()

    # Update appointment status
    db.execute(
        "UPDATE appointments SET status = ? WHERE id = ?",
        ("confirmed", data["appointment_id"]),
    )
    db.commit()

    return jsonify({"message": "Payment processed successfully"}), 201


# Reviews Routes
@app.route("/api/reviews", methods=["POST"])
def create_review():
    user_id = get_auth_user()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()

    if not all(k in data for k in ("appointment_id", "rating")):
        return jsonify({"error": "Missing required fields"}), 400

    db = get_db()

    db.execute(
        """INSERT INTO reviews 
           (appointment_id, user_id, rating, comment)
           VALUES (?, ?, ?, ?)""",
        (data["appointment_id"], user_id, data["rating"], data.get("comment", "")),
    )
    db.commit()

    # Update appointment status
    db.execute(
        "UPDATE appointments SET status = ? WHERE id = ?",
        ("completed", data["appointment_id"]),
    )
    db.commit()

    return jsonify({"message": "Review created successfully"}), 201


@app.route("/api/reviews/<int:professional_id>", methods=["GET"])
def get_professional_reviews(professional_id):
    db = get_db()
    reviews = db.execute(
        """SELECT r.rating, r.comment, u.name, r.created_at
           FROM reviews r
           JOIN appointments a ON r.appointment_id = a.id
           JOIN users u ON r.user_id = u.id
           WHERE a.professional_id = ?
           ORDER BY r.created_at DESC""",
        (professional_id,),
    ).fetchall()

    return (
        jsonify(
            [
                {"rating": r[0], "comment": r[1], "user": r[2], "created_at": r[3]}
                for r in reviews
            ]
        ),
        200,
    )


# User Profile Route
@app.route("/api/user", methods=["GET"])
def get_user():
    user_id = get_auth_user()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    db = get_db()
    user = db.execute(
        "SELECT id, name, email, phone FROM users WHERE id = ?", (user_id,)
    ).fetchone()

    if not user:
        return jsonify({"error": "User not found"}), 404

    return (
        jsonify({"id": user[0], "name": user[1], "email": user[2], "phone": user[3]}),
        200,
    )


# Health Check
@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy"}), 200


if __name__ == "__main__":
    app.run(debug=True, port=5000)
