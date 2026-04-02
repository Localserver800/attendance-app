from flask import Flask, render_template, request, redirect, url_for, send_file
import sqlite3
import pandas as pd
import uuid
import math

app = Flask(__name__)

def calculate_distance(lat1, lon1, lat2, lon2):
    if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
        return 0
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    return R * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))

def init_db():
    conn = sqlite3.connect('attendance_v3.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS sessions (session_id TEXT PRIMARY KEY, lat REAL, lng REAL, location_enabled INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS attendance (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, student_name TEXT, student_id TEXT, distance_meters REAL, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    conn.commit()
    conn.close()

init_db()

@app.route('/')
def dashboard():
    return render_template('dashboard.html')

@app.route('/generate_link', methods=['POST'])
def generate_link():
    session_id = str(uuid.uuid4())[:8]
    location_enabled = 1 if request.form.get('location_enabled') == 'true' else 0
    lat = request.form.get('lat', type=float) if location_enabled else None
    lng = request.form.get('lng', type=float) if location_enabled else None
    
    conn = sqlite3.connect('attendance_v3.db')
    c = conn.cursor()
    c.execute("INSERT INTO sessions (session_id, lat, lng, location_enabled) VALUES (?, ?, ?, ?)", (session_id, lat, lng, location_enabled))
    conn.commit()
    conn.close()
    
    return redirect(url_for('manage_session', session_id=session_id))

@app.route('/manage/<session_id>')
def manage_session(session_id):
    link = request.host_url + f'attend/{session_id}'
    conn = sqlite3.connect('attendance_v3.db')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT student_name, student_id, distance_meters, timestamp FROM attendance WHERE session_id=? ORDER BY timestamp DESC", (session_id,))
    students = c.fetchall()
    conn.close()
    return render_template('manage.html', session_id=session_id, link=link, students=students, count=len(students))

@app.route('/attend/<session_id>', methods=['GET', 'POST'])
def attend(session_id):
    conn = sqlite3.connect('attendance_v3.db')
    c = conn.cursor()
    c.execute("SELECT lat, lng, location_enabled FROM sessions WHERE session_id=?", (session_id,))
    session_data = c.fetchone()
    
    if not session_data:
        return "<h3>Invalid Session!</h3>"
        
    lecturer_lat, lecturer_lng, location_enabled = session_data
    is_location_required = bool(location_enabled)

    if request.method == 'POST':
        student_name = request.form['student_name']
        student_id = request.form['student_id']
        
        # --- NEW: Check for Duplicate ID ---
        c.execute("SELECT id FROM attendance WHERE session_id=? AND student_id=?", (session_id, student_id))
        if c.fetchone():
            conn.close()
            return redirect(url_for('attend', session_id=session_id, error='duplicate'))

        distance = 0
        if is_location_required:
            student_lat = request.form.get('lat', type=float)
            student_lng = request.form.get('lng', type=float)
            if not student_lat or not student_lng:
                return "<h3>❌ Error: GPS Location missing.</h3>"
                
            distance = calculate_distance(lecturer_lat, lecturer_lng, student_lat, student_lng)
            if distance > 100:
                 return f"<div style='text-align:center; margin-top:50px; font-family:sans-serif;'><h3>❌ Attendance Denied</h3><p>You are {int(distance)} meters away from the classroom.</p></div>"

        # Save attendance
        c.execute("INSERT INTO attendance (session_id, student_name, student_id, distance_meters) VALUES (?, ?, ?, ?)", 
                  (session_id, student_name, student_id, round(distance, 1) if is_location_required else None))
        conn.commit()
        conn.close()
        
        # --- NEW: Redirect to clear the form and prevent double submission ---
        dist_str = str(int(distance)) if is_location_required else 'off'
        return redirect(url_for('attend', session_id=session_id, success='yes', dist=dist_str))
    
    conn.close()
    
    # Grab any success or error messages from the URL
    success = request.args.get('success')
    dist = request.args.get('dist')
    error = request.args.get('error')
    
    return render_template('attend.html', session_id=session_id, is_location_required=is_location_required, success=success, dist=dist, error=error)

@app.route('/export/<session_id>')
def export(session_id):
    conn = sqlite3.connect('attendance_v3.db')
    df = pd.read_sql_query(f"SELECT student_name, student_id, distance_meters, timestamp FROM attendance WHERE session_id='{session_id}'", conn)
    conn.close()
    file_path = f"attendance_{session_id}.csv"
    df.to_csv(file_path, index=False)
    return send_file(file_path, as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True)