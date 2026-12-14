import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify

app = Flask(__name__)
app.secret_key = "pg_booking_secret_key"
DB_NAME = "pg_booking.db"


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_type TEXT NOT NULL,
            ac_type TEXT NOT NULL,
            rent INTEGER NOT NULL,
            available_beds INTEGER NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            move_in_date TEXT NOT NULL,
            room_id INTEGER NOT NULL,
            FOREIGN KEY (room_id) REFERENCES rooms (id)
        )
    """)

    # Seed initial PG rooms if table is empty
    cursor.execute("SELECT COUNT(*) FROM rooms")
    if cursor.fetchone()[0] == 0:
        sample_rooms = [
            ("Single Sharing", "AC", 12000, 3),
            ("2 Sharing", "AC", 8500, 6),
            ("2 Sharing", "Non-AC", 6500, 4),
            ("3 Sharing", "Non-AC", 5000, 9),
        ]
        cursor.executemany(
            "INSERT INTO rooms (room_type, ac_type, rent, available_beds) VALUES (?, ?, ?, ?)",
            sample_rooms,
        )

    conn.commit()
    conn.close()


@app.route("/")
def index():
    conn = get_db()
    rooms = conn.execute("SELECT * FROM rooms").fetchall()
    conn.close()
    return render_template("index.html", rooms=rooms)


@app.route("/book", methods=["POST"])
def book_room():
    tenant_name = request.form.get("tenant_name", "").strip()
    phone = request.form.get("phone", "").strip()
    move_in_date = request.form.get("move_in_date", "").strip()
    room_id = request.form.get("room_id")

    if not all([tenant_name, phone, move_in_date, room_id]):
        flash("Please fill in all fields.", "error")
        return redirect(url_for("index"))

    conn = get_db()
    room = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()

    if room and room["available_beds"] > 0:
        conn.execute(
            "INSERT INTO bookings (tenant_name, phone, move_in_date, room_id) VALUES (?, ?, ?, ?)",
            (tenant_name, phone, move_in_date, room_id),
        )
        conn.execute(
            "UPDATE rooms SET available_beds = available_beds - 1 WHERE id = ?",
            (room_id,),
        )
        conn.commit()
        flash(f"Bed booked successfully for {tenant_name}!", "success")
    else:
        flash("Selected room has no available beds.", "error")

    conn.close()
    return redirect(url_for("index"))


@app.route("/bookings")
def view_bookings():
    conn = get_db()
    bookings = conn.execute("""
        SELECT b.id, b.tenant_name, b.phone, b.move_in_date,
               r.room_type, r.ac_type, r.rent
        FROM bookings b
        JOIN rooms r ON b.room_id = r.id
        ORDER BY b.id DESC
    """).fetchall()
    conn.close()
    return render_template("bookings.html", bookings=bookings)


@app.route("/cancel/<int:booking_id>", methods=["POST"])
def cancel_booking(booking_id):
    conn = get_db()
    booking = conn.execute("SELECT room_id FROM bookings WHERE id = ?", (booking_id,)).fetchone()

    if booking:
        conn.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
        conn.execute(
            "UPDATE rooms SET available_beds = available_beds + 1 WHERE id = ?",
            (booking["room_id"],),
        )
        conn.commit()
        flash("Booking cancelled and bed restored.", "success")

    conn.close()
    return redirect(url_for("view_bookings"))


@app.route("/health")
def health():
    return jsonify({"status": "healthy"}), 200


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
