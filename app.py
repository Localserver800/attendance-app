from flask import Flask, render_template, request, redirect, url_for, send_file
import sqlite3
import pandas as pd
import uuid
import os

app = Flask(__name__)

# Initialize the SQLite Database
def init_db():
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            student_name TEXT,
            student_id TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# Lecturer Dashboard: Start a session
@app.route('/')
def dashboard():
    return render_template('dashboard.html')

# Generate a link and redirect to the live management page
@app.route('/generate_link')
def generate_link():
    session_id = str(uuid.uuid4())[:8] 
    return redirect(url_for('manage_session', session_id=session_id))

# NEW: Live Session Management Page
@app.route('/manage/<session_id>')
def manage_session(session_id):
    link = request.host_url + f'attend/{session_id}'
    
    # Connect to DB and fetch all students for this session
    conn = sqlite3.connect('attendance.db')
    conn.row_factory = sqlite3.Row # This lets us access columns by name
    c = conn.cursor()
    c.execute("SELECT student_name, student_id, timestamp FROM attendance WHERE session_id=? ORDER BY timestamp DESC", (session_id,))
    students = c.fetchall()
    conn.close()
    
    student_count = len(students)
    
    # Render the new management template
    return render_template('manage.html', session_id=session_id, link=link, students=students, count=student_count)

# Student Attendance Page (Remains exactly the same)
@app.route('/attend/<session_id>', methods=['GET', 'POST'])
def attend(session_id):
    if request.method == 'POST':
        student_name = request.form['student_name']
        student_id = request.form['student_id']
        
        conn = sqlite3.connect('attendance.db')
        c = conn.cursor()
        c.execute("INSERT INTO attendance (session_id, student_name, student_id) VALUES (?, ?, ?)", 
                  (session_id, student_name, student_id))
        conn.commit()
        conn.close()
        
        return "<h3>Attendance Marked Successfully! You can close this page.</h3>"
    
    return render_template('attend.html', session_id=session_id)

# Export Attendance to CSV
@app.route('/export/<session_id>')
def export(session_id):
    conn = sqlite3.connect('attendance.db')
    df = pd.read_sql_query(f"SELECT student_name, student_id, timestamp FROM attendance WHERE session_id='{session_id}'", conn)
    conn.close()
    
    file_path = f"attendance_{session_id}.csv"
    df.to_csv(file_path, index=False)
    
    return send_file(file_path, as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True)