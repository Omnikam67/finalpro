from flask import Flask, render_template, jsonify, request, redirect, url_for, session, flash
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash
import random
from datetime import datetime
import MySQLdb.cursors

app = Flask(__name__)

# --- CONFIGURATION ---
app.secret_key = "secret123"

# MySQL Config
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'      # Default XAMPP user
app.config['MYSQL_PASSWORD'] = 'Avinash@2006'      # Default XAMPP password (blank)
app.config['MYSQL_DB'] = 'amc_db'      # The database we created
app.config['MYSQL_CURSORCLASS'] = 'DictCursor' # Allows accessing cols by name

mysql = MySQL(app)

# ---------------- NAVIGATION ROUTES ----------------
@app.route("/")
def home():
    return render_template("main_home.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/services")
def services():
    return render_template("services.html")

@app.route("/contact")
def contact():
    return render_template("contact.html")

# ---------------- DASHBOARDS ----------------
@app.route("/commissioner-dashboard")
def commissioner_dashboard():
    if 'role' in session and session['role'] == 'commissioner':
        return render_template("commissioner_dashboard.html")
    return redirect(url_for('home'))

# UPDATE THE URL STRING HERE 👇
@app.route("/assistant-commissioner-dashboard")
def assistant_dashboard():
    return render_template("assistant_commissioner_dashboard.html")

@app.route("/deputy-commissioner-dashboard")
def deputy_commissioner_dashboard():
    return render_template("deputy_commissioner_dashboard.html", hod={"name": session.get('name')})

@app.route("/hod-dashboard")
def hod_dashboard():
    return render_template("hod_dashboard.html")

@app.route("/pa-dashboard")
def pa_dashboard():
    return render_template("pa_dashboard.html")

@app.route("/system-manager-dashboard")
def system_manager():
    return render_template("system_manager.html")

@app.route("/people-dashboard")
def people_dashboard():
    if 'citizen_id' not in session:
        return redirect(url_for("home"))
    return render_template("people_dashboard.html")


# ---------------- OFFICIAL LOGIN (Main Page) ----------------
@app.route('/api/login', methods=['POST']) # This endpoint needs to be called by JS in main_home.html
def official_login_api():
    # Note: You need to update main_home.html JS to fetch this endpoint, 
    # OR use a standard form submit. Assuming standard form submit logic here for simplicity:
    pass 

# Since main_home.html uses specific JS fetch, let's handle the specific Official Login Route here:
@app.route('/official-login', methods=['POST']) 
def official_login():
    # You might need to adjust main_home.html form action to point here or use JS
    # For now, let's assume the JS sends JSON
    data = request.get_json()
    role = data.get('role')
    emp_id = data.get('emp_id') # or username
    password = data.get('password')

    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM officials WHERE emp_id = %s AND role = %s", (emp_id, role))
    user = cursor.fetchone()
    cursor.close()

    if user and check_password_hash(user['password'], password):
        session['user_id'] = user['id']
        session['role'] = user['role']
        session['name'] = user['full_name']
        return jsonify({"success": True, "redirect": f"/{role.replace('_', '-')}-dashboard"})
    else:
        return jsonify({"success": False, "message": "Invalid Credentials"}), 401

# ---------------- CITIZEN REGISTRATION ----------------
@app.route("/citizen-register", methods=["GET", "POST"])
def citizen_register():
    if request.method == "POST":
        name = request.form.get("name")
        mobile = request.form.get("mobile")
        password = request.form.get("password")
        
        # Check if mobile exists
        cursor = mysql.connection.cursor()
        cursor.execute("SELECT * FROM citizens WHERE mobile = %s", (mobile,))
        existing = cursor.fetchone()
        
        if existing:
            return "Mobile number already registered!", 400

        hashed_pw = generate_password_hash(password)
        
        cursor.execute("INSERT INTO citizens (full_name, mobile, password) VALUES (%s, %s, %s)", 
                       (name, mobile, hashed_pw))
        mysql.connection.commit()
        cursor.close()

        return redirect(url_for("home"))

    return render_template("citizen_register.html")

# ---------------- CITIZEN LOGIN ----------------
@app.route("/citizen-login", methods=["POST"])
def citizen_login():
    data = request.get_json()
    mobile = data.get("mobile")
    password = data.get("password")
    
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM citizens WHERE mobile = %s", (mobile,))
    user = cursor.fetchone()
    cursor.close()
    
    if user and check_password_hash(user['password'], password):
        session['citizen_id'] = user['id']
        session['citizen_name'] = user['full_name']
        return jsonify({"success": True, "message": "Login successful"})
    else:
        return jsonify({"success": False, "message": "Invalid Mobile or Password"}), 401

# ---------------- CITIZEN: BOOK APPOINTMENT ----------------
# ---------------- FORGOT PASSWORD ----------------
@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    # Logic to handle password reset can go here later
    # For now, just show the page so the error goes away
    if request.method == 'POST':
        # You can add logic here to check email in DB
        return "Password reset link sent (Simulation)"
    return render_template('forgot_password.html')

# ---------------- RESET PASSWORD ----------------
@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    return render_template('reset_password.html')
@app.route('/api/citizen/book', methods=['POST'])
def book_appointment():
    if 'citizen_id' not in session:
        return jsonify({"success": False, "message": "Unauthorized"}), 401
        
    data = request.json
    token = "AMC-" + str(random.randint(10000, 99999))
    
    cursor = mysql.connection.cursor()
    cursor.execute("""
        INSERT INTO appointments 
        (citizen_id, token, visitor_name, mobile, department, appt_date, appt_time, 
         reason, people_count, other_visitors, photo_data, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Pending PA Review')
    """, (
        session['citizen_id'], token, data['name'], data['mobile'], data['department'],
        data['date'], data['time'], data['reason'], data['people'], 
        data.get('otherVisitors', ''), data['photo']
    ))
    mysql.connection.commit()
    cursor.close()

    return jsonify({"success": True, "token": token})

# ---------------- CITIZEN: GET MY APPOINTMENTS ----------------
@app.route('/api/citizen/appointments')
def my_appointments():
    if 'citizen_id' not in session:
        return jsonify([])
        
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM appointments WHERE citizen_id = %s ORDER BY created_at DESC", (session['citizen_id'],))
    appointments = cursor.fetchall()
    cursor.close()
    
    # Format data for frontend
    data = []
    for appt in appointments:
        data.append({
            "id": appt['id'],
            "token": appt['token'],
            "department": appt['department'],
            "date": str(appt['appt_date']),
            "time": appt['appt_time'],
            "status": appt['status'],
            "photo": appt['photo_data'],
            "reason": appt['reason'],
            "peopleCount": appt['people_count'],
            "otherVisitors": appt['other_visitors']
        })
    return jsonify(data)

# ---------------- CITIZEN: GET PROFILE ----------------
@app.route('/api/citizen/profile')
def get_citizen_profile():
    if 'citizen_id' not in session: return jsonify({})
    
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT full_name, mobile, address, profile_pic FROM citizens WHERE id=%s", (session['citizen_id'],))
    user = cursor.fetchone()
    cursor.close()
    
    return jsonify({
        "name": user['full_name'],
        "mobile": user['mobile'],
        "address": user['address'],
        "photo": user['profile_pic']
    })

# ---------------- OFFICIAL REGISTER (Admin/System Manager) ----------------
# ---------------- OFFICIAL REGISTER ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name")
        emp_id = request.form.get("emp_id")
        role = request.form.get("role")
        email = request.form.get("email")
        password = request.form.get("password")
        
        # Validation
        if not all([full_name, emp_id, role, email, password]):
            return render_template("create_account_all.html", error="All fields are required")

        cursor = mysql.connection.cursor()

        # 1. Manual Check: Does ID exist?
        cursor.execute("SELECT id FROM officials WHERE emp_id = %s", (emp_id,))
        if cursor.fetchone():
            cursor.close()
            # RENDER THE SAME PAGE WITH ERROR
            return render_template("create_account_all.html", error=f"Employee ID '{emp_id}' is already registered!")

        hashed_pw = generate_password_hash(password)
        
        try:
            cursor.execute("""
                INSERT INTO officials (full_name, emp_id, role, email, password) 
                VALUES (%s, %s, %s, %s, %s)
            """, (full_name, emp_id, role, email, hashed_pw))
            mysql.connection.commit()
            return redirect(url_for("home"))
            
        except Exception as e:
            # IF DB ERROR (like duplicate entry), SHOW ON SAME PAGE
            err_msg = str(e)
            if "Duplicate entry" in err_msg:
                err_msg = f"Employee ID '{emp_id}' or Email is already taken."
            return render_template("create_account_all.html", error=err_msg)
            
        finally:
            cursor.close()

    return render_template("create_account_all.html")
# ---------------- SUCCESS PAGE ----------------


# ---------------- PA: GET APPOINTMENTS ----------------
# ---------------- COMMISSIONER: GET REAL STATS ----------------
@app.route('/api/commissioner/stats')
def get_commissioner_stats():
    cursor = mysql.connection.cursor()
    
    # 1. Count Total
    cursor.execute("SELECT COUNT(*) as count FROM appointments")
    total = cursor.fetchone()['count']
    
    # 2. Count Pending (Anything with 'Pending' in status)
    cursor.execute("SELECT COUNT(*) as count FROM appointments WHERE status LIKE '%Pending%'")
    pending = cursor.fetchone()['count']
    
    # 3. Count Completed
    cursor.execute("SELECT COUNT(*) as count FROM appointments WHERE status = 'Completed'")
    completed = cursor.fetchone()['count']
    
    # 4. Get Recent Appointments List (Limit 10)
    cursor.execute("SELECT * FROM appointments ORDER BY created_at DESC LIMIT 10")
    rows = cursor.fetchall()
    
    cursor.close()

    # Format list for JavaScript
    appt_list = []
    for r in rows:
        appt_list.append({
            "id": r['id'],
            "name": r['visitor_name'],
            "dept": r['department'],
            "detail": r['reason'],
            "time": r['appt_time'],
            "token": r['token']
        })

    return jsonify({
        "total": total,
        "pending": pending,
        "completed": completed,
        "complaints": 0, # You can add a complaints table later
        "appointments": appt_list
    })
@app.route('/api/pa/appointments')
def get_all_appointments():
    # Only allow PA or similar roles
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM appointments ORDER BY created_at DESC")
    rows = cursor.fetchall()
    cursor.close()
    
    data = []
    for r in rows:
        data.append({
            "id": r['id'],
            "token": r['token'],
            "name": r['visitor_name'],
            "department": r['department'],
            "reason": r['reason'],
            "date": str(r['appt_date']),
            "time": r['appt_time'],
            "status": r['status'],
            "rescheduleReason": r['reschedule_reason'],
            "photo": r['photo_data']
        })
    return jsonify(data)

# ---------------- PA: UPDATE STATUS ----------------
@app.route('/api/pa/update', methods=['POST'])
def update_appt_status():
    data = request.json
    appt_id = data.get('id')
    status = data.get('status')
    
    cursor = mysql.connection.cursor()
    
    if status == 'Rescheduled':
        new_date = data.get('date')
        new_time = data.get('time')
        reason = data.get('rescheduleReason')
        cursor.execute("""
            UPDATE appointments SET status=%s, appt_date=%s, appt_time=%s, reschedule_reason=%s 
            WHERE id=%s
        """, (status, new_date, new_time, reason, appt_id))
    else:
        cursor.execute("UPDATE appointments SET status=%s WHERE id=%s", (status, appt_id))
        
    mysql.connection.commit()
    cursor.close()
    return jsonify({"success": True})

# ---------------- COMMISSIONER/HOD: GET TASKS ----------------
@app.route("/api/tasks")
def get_tasks():
    # Logic: Get appointments that are 'Confirmed' (Considered as tasks for officials)
    cursor = mysql.connection.cursor()
    cursor.execute("""
        SELECT * FROM appointments 
        WHERE status IN ('Confirmed', 'Completed') 
        ORDER BY appt_date DESC
    """)
    rows = cursor.fetchall()
    cursor.close()
    
    tasks = []
    for r in rows:
        tasks.append({
            "id": r['id'],
            "token": r['token'],
            "name": r['visitor_name'],
            "department": r['department'],
            "reason": r['reason'],
            "status": r['status'],
            "date": str(r['appt_date'])
        })
    return jsonify(tasks)

# ---------------- MARK TASK COMPLETE ----------------
@app.route("/api/task/complete", methods=["POST"])
def complete_task():
    task_id = request.json.get("id")
    cursor = mysql.connection.cursor()
    cursor.execute("UPDATE appointments SET status='Completed' WHERE id=%s", (task_id,))
    mysql.connection.commit()
    cursor.close()
    return jsonify({"success": True})

# ---------------- FORWARD API ----------------
# ---------------- FORWARD API ----------------
@app.route("/api/forward", methods=["POST"])
def forward_item():
    data = request.get_json()
    item_id = data.get("id")
    dept = data.get("dept")
    
    if not item_id or not dept:
        return jsonify({"success": False, "error": "Missing data"}), 400

    cursor = mysql.connection.cursor()
    
    # UPDATE: Set status to 'Completed' AND change the Department
    cursor.execute("""
        UPDATE appointments 
        SET department=%s, status='Completed' 
        WHERE id=%s
    """, (dept, item_id))
    
    mysql.connection.commit()
    cursor.close()
    
    return jsonify({"success": True, "message": "Item forwarded and marked as Completed"})

# ---------------- FEEDBACK ----------------
@app.route("/feedback", methods=["GET", "POST"])
def feedback():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        category = request.form.get("category")
        message = request.form.get("message")
        
        cursor = mysql.connection.cursor()
        cursor.execute("INSERT INTO feedback (name, email, category, message) VALUES (%s,%s,%s,%s)", 
                       (name, email, category, message))
        mysql.connection.commit()
        cursor.close()
        
        return "<h3>Thank you! Feedback submitted. <a href='/'>Go Home</a></h3>"

    return render_template("feedback.html")

# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

if __name__ == "__main__":
    app.run(debug=True)