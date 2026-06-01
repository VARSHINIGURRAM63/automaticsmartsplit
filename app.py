from flask import Flask, render_template, request, redirect, send_file
import sqlite3, io, statistics
import pandas as pd
from flask import Response

import ai_engine
from datetime import datetime

from flask_login import (
    LoginManager, UserMixin,
    login_user, login_required, logout_user,
    current_user
)

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "secret123"

@app.template_filter('currency')
def currency_filter(value):
    try:
        return "{:,.2f}".format(float(value))
    except (ValueError, TypeError):
        return value

# ---------------- LOGIN ----------------
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

# ---------------- DATABASE ----------------
def init_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS employees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT,
        salary REAL
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        password TEXT,
        role TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        emp_id INTEGER,
        reason TEXT,
        amount REAL,
        is_emi BOOLEAN DEFAULT 1
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS profiles (
        emp_id INTEGER PRIMARY KEY,
        age INTEGER DEFAULT 25,
        risk_level TEXT DEFAULT 'Medium',
        savings_balance REAL DEFAULT 0.0,
        emergency_fund REAL DEFAULT 0.0
    )
    """)
    
    c.execute("""
    CREATE TABLE IF NOT EXISTS goals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        emp_id INTEGER,
        title TEXT,
        target_amount REAL,
        saved_amount REAL DEFAULT 0.0
    )
    """)

    c.execute("SELECT * FROM users WHERE id=1")
    if not c.fetchone():
        hashed = generate_password_hash("admin123")
        c.execute("INSERT INTO users VALUES (1,'admin', ?, 'admin')",(hashed,))

    conn.commit()
    conn.close()

def migrate_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    try:
        c.execute("ALTER TABLE employees ADD COLUMN department TEXT DEFAULT 'Engineering'")
        c.execute("ALTER TABLE employees ADD COLUMN designation TEXT DEFAULT 'Employee'")
        c.execute("ALTER TABLE employees ADD COLUMN joining_date TEXT DEFAULT '2025-01-01'")
        c.execute("ALTER TABLE employees ADD COLUMN performance_score INTEGER DEFAULT 80")
    except sqlite3.OperationalError:
        pass
        
    c.execute("""
    CREATE TABLE IF NOT EXISTS company_settings (
        id INTEGER PRIMARY KEY,
        monthly_budget REAL DEFAULT 2000000.0,
        last_month_payroll REAL DEFAULT 1500000.0
    )
    """)
    c.execute("INSERT OR IGNORE INTO company_settings (id) VALUES (1)")
    
    conn.commit()
    conn.close()

init_db()
migrate_db()

# ---------------- USER ----------------
class User(UserMixin):
    def __init__(self,id,username,role):
        self.id=id
        self.username=username
        self.role=role

@login_manager.user_loader
def load_user(user_id):
    conn=sqlite3.connect('database.db')
    c=conn.cursor()
    user=c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    conn.close()
    return User(user[0],user[1],user[3]) if user else None

# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method=='POST':
        u=request.form['username']
        p=request.form['password']

        conn=sqlite3.connect('database.db')
        c=conn.cursor()
        user=c.execute("SELECT * FROM users WHERE username=?", (u,)).fetchone()
        conn.close()

        if user and check_password_hash(user[2],p):
            login_user(User(user[0],user[1],user[3]))
            return redirect('/dashboard')

    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect('/login')

# ---------------- HOME FIX ----------------
@app.route('/')
def home():
    return redirect('/login')

# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
@login_required
def dashboard():

    conn=sqlite3.connect('database.db')
    c=conn.cursor()
    employees=c.execute("SELECT * FROM employees").fetchall()
    settings=c.execute("SELECT * FROM company_settings WHERE id=1").fetchone()
    conn.close()

    salaries=[emp[3] for emp in employees] if employees else [0]
    total_payroll = sum(salaries)
    
    median_sal = statistics.median(salaries) if employees else 0
    
    budget = settings[1] if settings else 2000000.0
    last_month = settings[2] if settings else 1500000.0
    
    utilization_pct = round((total_payroll / budget) * 100, 1) if budget > 0 else 0
    growth_pct = round(((total_payroll - last_month) / last_month) * 100, 1) if last_month > 0 else 0

    return render_template(
        "dashboard.html",
        employees=employees,
        total=total_payroll,
        avg=round(statistics.mean(salaries),2) if employees else 0,
        max_sal=max(salaries) if employees else 0,
        min_sal=min(salaries) if employees else 0,
        median_sal=median_sal,
        budget=budget,
        utilization_pct=utilization_pct,
        growth_pct=growth_pct
    )

# ---------------- ADD ----------------
@app.route('/add_employee', methods=['POST'])
@login_required
def add_employee():
    name=request.form['name']
    email=request.form.get('email')
    salary=float(request.form['salary'])
    dept=request.form.get('department', 'Engineering')
    desig=request.form.get('designation', 'Employee')

    conn=sqlite3.connect('database.db')
    c=conn.cursor()

    c.execute("INSERT INTO employees (name, email, salary, department, designation) VALUES(?,?,?,?,?)",
              (name,email,salary,dept,desig))
    emp_id = c.lastrowid
    c.execute("INSERT INTO profiles (emp_id) VALUES (?)", (emp_id,))

    conn.commit()
    conn.close()

    return redirect('/dashboard')

# ---------------- EDIT ----------------
@app.route('/edit_employee/<int:emp_id>', methods=['GET','POST'])
@login_required
def edit_employee(emp_id):

    conn=sqlite3.connect('database.db')
    c=conn.cursor()
    emp=c.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()

    if request.method=='POST':
        dept=request.form.get('department', 'Engineering')
        desig=request.form.get('designation', 'Employee')
        c.execute("UPDATE employees SET name=?,email=?,salary=?,department=?,designation=? WHERE id=?",
                  (request.form['name'],request.form['email'],request.form['salary'],dept,desig,emp_id))
        conn.commit()
        conn.close()
        return redirect('/dashboard')

    conn.close()
    return render_template('edit_employee.html',employee=emp)

# ---------------- DELETE ----------------
@app.route('/delete_employee/<int:emp_id>')
@login_required
def delete_employee(emp_id):

    conn=sqlite3.connect('database.db')
    c=conn.cursor()
    c.execute("DELETE FROM employees WHERE id=?", (emp_id,))
    conn.commit()
    conn.close()

    return redirect('/dashboard')

# ---------------- PDF DOWNLOAD ----------------
@app.route('/download_payslip/<int:emp_id>')
@login_required
def download_payslip(emp_id):

    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    emp = c.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    expenses = c.execute("SELECT * FROM expenses WHERE emp_id=?", (emp_id,)).fetchall()
    profile = ai_engine.get_financial_profile(emp_id, conn)
    conn.close()

    if not emp:
        return "Employee not found"

    salary = emp[3]
    total_expenses = sum(e[3] for e in expenses)
    behavior = ai_engine.analyze_behavior(salary, total_expenses, profile)
    burn_rate = ai_engine.calculate_survival_months(total_expenses, profile['emergency_fund'])
    score = ai_engine.calculate_health_score(salary, total_expenses, profile)

    buffer = io.BytesIO()
    p = canvas.Canvas(buffer)

    # PDF CONTENT
    p.setFont("Helvetica-Bold", 18)
    p.drawString(50, 800, f"AI Financial Intelligence Report: {emp[1]}")
    
    p.setFont("Helvetica", 12)
    p.drawString(50, 770, f"Base Salary: Rs {salary:,.2f}")
    p.drawString(50, 750, f"Fixed Monthly Expenses: Rs {total_expenses:,.2f}")
    
    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, 700, f"Health Score: {score}/100")
    
    p.setFont("Helvetica", 12)
    p.drawString(50, 670, f"AI Behavior Classification: {behavior['type']}")
    p.drawString(50, 650, f"Burn Rate / Survival Limit: {burn_rate} Months")
    p.drawString(50, 620, f"Insights: {behavior['message']}")
    
    p.setFont("Helvetica-Oblique", 10)
    p.drawString(50, 50, "Auto-Generated by Smart Salary Intelligence Engine")

    p.showPage()
    p.save()

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"ai_report_{emp[1]}.pdf",
        mimetype='application/pdf'
    )

# ---------------- AUTO SPLIT ----------------
@app.route('/auto_split/<int:emp_id>')
@login_required
def auto_split(emp_id):

    conn=sqlite3.connect('database.db')
    c=conn.cursor()
    emp=c.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    expenses = c.execute("SELECT * FROM expenses WHERE emp_id=?", (emp_id,)).fetchall()
    profile = ai_engine.get_financial_profile(emp_id, conn)
    conn.close()

    return render_template("auto_split.html",
                           employee=emp,
                           splits=ai_engine.dynamic_smart_split(emp[3], expenses, profile))

# ---------------- INSIGHTS & AI ----------------
@app.route('/advisor/<int:emp_id>')
@login_required
def advisor(emp_id):

    conn=sqlite3.connect('database.db')
    c=conn.cursor()
    emp=c.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    expenses = c.execute("SELECT * FROM expenses WHERE emp_id=?", (emp_id,)).fetchall()
    profile = ai_engine.get_financial_profile(emp_id, conn)
    conn.close()
    
    salary = emp[3]
    total_expenses = sum(e[3] for e in expenses)
    
    behavior = ai_engine.analyze_behavior(salary, total_expenses, profile)
    risks = ai_engine.check_risks(salary, total_expenses, profile)
    tax = ai_engine.smart_tax_engine(salary)
    burn_rate = ai_engine.calculate_survival_months(total_expenses, profile['emergency_fund'])

    return render_template("advisor.html",
                           employee=emp,
                           behavior=behavior,
                           risks=risks,
                           tax=tax,
                           burn_rate=burn_rate,
                           profile=profile)

# ---------------- SCORE ----------------
@app.route('/score/<int:emp_id>')
@login_required
def score(emp_id):

    conn=sqlite3.connect('database.db')
    c=conn.cursor()
    emp=c.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    expenses = c.execute("SELECT * FROM expenses WHERE emp_id=?", (emp_id,)).fetchall()
    profile = ai_engine.get_financial_profile(emp_id, conn)
    conn.close()

    salary=emp[3]
    total_expenses = sum(e[3] for e in expenses)
    
    score = ai_engine.calculate_health_score(salary, total_expenses, profile)

    expense_ratio = round((total_expenses / salary * 100) if salary > 0 else 0, 1)
    return render_template("score.html", employee=emp, score=score, profile=profile, total_expenses=total_expenses, expense_ratio=expense_ratio)

# ---------------- SIMULATOR ----------------
@app.route('/simulator/<int:emp_id>', methods=['GET', 'POST'])
@login_required
def simulator(emp_id):
    conn=sqlite3.connect('database.db')
    c=conn.cursor()
    emp=c.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    conn.close()
    
    result = None
    if request.method == 'POST':
        years = int(request.form.get('years', 10))
        savings_rate = float(request.form.get('savings_rate', 20)) / 100
        result = ai_engine.future_simulator(emp[3], years=years, monthly_savings_rate=savings_rate)
        
    return render_template("simulator.html", employee=emp, result=result, years=request.form.get('years', 10), rate=request.form.get('savings_rate', 20))

# ---------------- EXPENSES ----------------
@app.route('/manage_expenses/<int:emp_id>')
@login_required
def manage_expenses(emp_id):
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    emp = c.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    expenses = c.execute("SELECT * FROM expenses WHERE emp_id=?", (emp_id,)).fetchall()
    conn.close()
    return render_template("manage_expenses.html", employee=emp, expenses=expenses)

@app.route('/add_expense/<int:emp_id>', methods=['POST'])
@login_required
def add_expense(emp_id):
    reason = request.form['reason']
    amount = float(request.form['amount'])
    is_emi = 1 if 'is_emi' in request.form else 0
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("INSERT INTO expenses (emp_id, reason, amount, is_emi) VALUES (?, ?, ?, ?)",
              (emp_id, reason, amount, is_emi))
    conn.commit()
    conn.close()
    return redirect(f'/manage_expenses/{emp_id}')

@app.route('/delete_expense/<int:exp_id>')
@login_required
def delete_expense(exp_id):
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    exp = c.execute("SELECT emp_id FROM expenses WHERE id=?", (exp_id,)).fetchone()
    if exp:
        c.execute("DELETE FROM expenses WHERE id=?", (exp_id,))
        conn.commit()
    conn.close()
    
    if exp:
        return redirect(f'/manage_expenses/{exp[0]}')
    return redirect('/dashboard')

# ---------------- SETTINGS ----------------
@app.route('/settings', methods=['GET','POST'])
@login_required
def settings():

    if request.method=='POST':
        conn=sqlite3.connect('database.db')
        c=conn.cursor()

        c.execute("UPDATE users SET username=?,password=? WHERE id=1",
                  (request.form['username'],
                   generate_password_hash(request.form['password'])))

        conn.commit()
        conn.close()

        return redirect('/logout')

    return render_template("settings.html")

# ---------------- FILE CENTER ----------------
@app.route('/export/csv')
@login_required
def export_csv():
    conn = sqlite3.connect('database.db')
    df = pd.read_sql_query("SELECT id, name, email, salary FROM employees", conn)
    conn.close()
    return Response(
        df.to_csv(index=False),
        mimetype="text/csv",
        headers={"Content-disposition": "attachment; filename=employees.csv"}
    )

@app.route('/export/excel')
@login_required
def export_excel():
    conn = sqlite3.connect('database.db')
    df = pd.read_sql_query("SELECT id, name, email, salary FROM employees", conn)
    conn.close()
    
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Employees')
    
    output.seek(0)
    return send_file(
        output,
        as_attachment=True,
        download_name="employees.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

@app.route('/export/excel/<int:emp_id>')
@login_required
def export_excel_user(emp_id):
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    emp = c.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    expenses = c.execute("SELECT * FROM expenses WHERE emp_id=?", (emp_id,)).fetchall()
    conn.close()

    if not emp:
        return "Employee not found"
        
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df_emp = pd.DataFrame([{
            'ID': emp[0],
            'Name': emp[1],
            'Email': emp[2],
            'Salary': emp[3],
            'Department': emp[4] if len(emp) > 4 else '',
            'Designation': emp[5] if len(emp) > 5 else ''
        }])
        df_emp.to_excel(writer, index=False, sheet_name='Profile')
        
        if expenses:
            df_exp = pd.DataFrame([{
                'Expense ID': e[0],
                'Description': e[2],
                'Amount': e[3],
                'Type': 'EMI/Recurring' if e[4] else 'One-time'
            } for e in expenses])
        else:
            df_exp = pd.DataFrame(columns=['Expense ID', 'Description', 'Amount', 'Type'])
            
        df_exp.to_excel(writer, index=False, sheet_name='Expenses')
        
    output.seek(0)
    return send_file(
        output,
        as_attachment=True,
        download_name=f"{emp[1]}_details.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

@app.route('/export/pdf')
@login_required
def export_pdf():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    # Fetch all employees
    employees = c.execute("SELECT id, name, department, designation, salary FROM employees").fetchall()
    conn.close()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    elements = []
    
    styles = getSampleStyleSheet()
    elements.append(Paragraph("Enterprise Employee Roster", styles['Title']))
    elements.append(Spacer(1, 12))
    
    data = [["ID", "Name", "Department", "Role", "Base Salary"]]
    for emp in employees:
        dept = emp[2] if emp[2] else 'Engineering'
        role = emp[3] if emp[3] else 'Employee'
        salary_str = f"Rs {emp[4]:,.2f}"
        data.append([str(emp[0]), emp[1], dept, role, salary_str])
        
    table = Table(data, colWidths=[40, 150, 100, 100, 100])
    style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor("#ecf0f1")),
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor("#bdc3c7"))
    ])
    table.setStyle(style)
    elements.append(table)
    doc.build(elements)
    
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name="employee_roster.pdf",
        mimetype='application/pdf'
    )

@app.route('/import', methods=['POST'])
@login_required
def import_file():
    if 'file' not in request.files:
        return redirect('/dashboard')
    
    file = request.files['file']
    if file.filename == '':
        return redirect('/dashboard')
        
    try:
        if file.filename.endswith('.csv'):
            df = pd.read_csv(file.stream)
        elif file.filename.endswith('.xlsx'):
            df = pd.read_excel(file.stream, engine='openpyxl')
        else:
            return redirect('/dashboard')
            
        df.columns = df.columns.str.lower()
        if not {'name', 'salary'}.issubset(set(df.columns)):
            return redirect('/dashboard')
            
        conn = sqlite3.connect('database.db')
        c = conn.cursor()
        
        # Check if user wants to replace or add. If toggle is passed, handled here. 
        # For default, we add.
        if request.form.get('import_mode') == 'replace':
            c.execute("DELETE FROM employees")
            
        for _, row in df.iterrows():
            email = row.get('email', '')
            if pd.isna(email): email = ''
            
            c.execute("INSERT INTO employees (name, email, salary) VALUES (?, ?, ?)",
                      (row['name'], email, float(row['salary'])))
            
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"File import error: {e}")
        
    return redirect('/dashboard')

# ---------------- PROFILE ----------------
@app.route('/edit_profile/<int:emp_id>', methods=['GET', 'POST'])
@login_required
def edit_profile(emp_id):
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    emp = c.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    
    if request.method == 'POST':
        age = int(request.form.get('age', 25))
        risk = request.form.get('risk_level', 'Medium')
        savings = float(request.form.get('savings_balance', 0))
        fund = float(request.form.get('emergency_fund', 0))
        
        # Insert if it was bypassed
        try:
            c.execute("INSERT INTO profiles (emp_id, age, risk_level, savings_balance, emergency_fund) VALUES (?, ?, ?, ?, ?)",
                      (emp_id, age, risk, savings, fund))
        except sqlite3.IntegrityError:
            c.execute("UPDATE profiles SET age=?, risk_level=?, savings_balance=?, emergency_fund=? WHERE emp_id=?", 
                      (age, risk, savings, fund, emp_id))
              
        conn.commit()
        conn.close()
        return redirect(f'/advisor/{emp_id}')
        
    profile = ai_engine.get_financial_profile(emp_id, conn)
    conn.close()
    return render_template("edit_profile.html", employee=emp, profile=profile)

# ---------------- STATEMENT ----------------
@app.route('/statement/<int:emp_id>')
@login_required
def statement(emp_id):
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    emp = c.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    expenses = c.execute("SELECT * FROM expenses WHERE emp_id=?", (emp_id,)).fetchall()
    conn.close()

    if not emp:
        return redirect('/dashboard')

    return render_template("statement.html", employee=emp, expenses=expenses, now=datetime.now())

# ---------------- RUN ----------------
if __name__ == '__main__':
    app.run(debug=True)