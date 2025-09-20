import cv2
import os
import sqlite3
from flask import Flask, render_template, request, redirect, session, url_for, flash
from datetime import datetime

def init_db():
    with sqlite3.connect('database.db') as conn:
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY, username TEXT, password TEXT
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY, username TEXT, date TEXT, time TEXT
        )''')
app = Flask(__name__)
app.secret_key = 'secret123'

# Call this to create tables if not exist
init_db()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        uname = request.form['username']
        pwd = request.form['password']

        with sqlite3.connect('database.db') as conn:
            c = conn.cursor()
            c.execute('INSERT INTO users (username, password) VALUES (?, ?)', (uname, pwd))
            conn.commit()

        cap = cv2.VideoCapture(0)
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        count = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.3, 5)

            for (x, y, w, h) in faces:
                count += 1
                face = frame[y:y+h, x:x+w]
                face = cv2.resize(face, (200, 200))
                cv2.imwrite(f"faces/{uname}.jpg", face)
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                cv2.imshow("Register Face", frame)

            if cv2.waitKey(1) == 13 or count >= 1:
                break

        cap.release()
        cv2.destroyAllWindows()

        flash("Registered successfully. Please login.", "success")
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        uname = request.form['username']
        pwd = request.form['password']

        with sqlite3.connect('database.db') as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM users WHERE username=? AND password=?", (uname, pwd))
            user = c.fetchone()

        if user:
            session['username'] = uname
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid login!", "danger")

    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))

    uname = session['username']

    # Face matching using OpenCV
    cap = cv2.VideoCapture(0)
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    registered_img = cv2.imread(f"faces/{uname}.jpg", 0)
    matched = False

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)

        for (x, y, w, h) in faces:
            detected_face = gray[y:y+h, x:x+w]
            detected_face = cv2.resize(detected_face, (200, 200))
            diff = cv2.absdiff(registered_img, detected_face)
            score = diff.mean()

            if score < 50:
                matched = True
                break

        if matched or cv2.waitKey(1) == 13:
            break

    cap.release()
    cv2.destroyAllWindows()

    # ✅ ✅ THIS IS WHERE YOU ADD ATTENDANCE TO DB IF MATCHED
    if matched:
        now = datetime.now()
        with sqlite3.connect('database.db') as conn:
            c = conn.cursor()
            c.execute("INSERT INTO attendance (username, date, time) VALUES (?, ?, ?)", (
                uname, now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S")))
            conn.commit()
        flash("Attendance marked!", "success")
        session['show_confetti'] = True
    else:
        flash("Face not recognized!", "danger")

    # Show user’s attendance
    with sqlite3.connect('database.db') as conn:
        c = conn.cursor()
        c.execute("SELECT date, time FROM attendance WHERE username=?", (uname,))
        records = c.fetchall()

    return render_template('dashboard.html', username=uname, records=records)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))
@app.route('/admin')
def admin():
    with sqlite3.connect('database.db') as conn:
        c = conn.cursor()
        c.execute("SELECT username, date, time FROM attendance ORDER BY date DESC, time DESC")
        records = c.fetchall()

    return render_template('admin.html', records=records)
import csv
from flask import make_response

@app.route('/export')
def export():
    with sqlite3.connect('database.db') as conn:
        c = conn.cursor()
        c.execute("SELECT username, date, time FROM attendance ORDER BY date, time")
        data = c.fetchall()

    # Create CSV response
    output = "Username,Date,Time\n"
    for row in data:
        output += ",".join(row) + "\n"

    response = make_response(output)
    response.headers["Content-Disposition"] = "attachment; filename=attendance.csv"
    response.headers["Content-type"] = "text/csv"
    return response

if __name__ == '__main__':
    app.run(debug=True)
