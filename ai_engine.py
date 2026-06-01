import math

def get_financial_profile(emp_id, conn):
    c = conn.cursor()
    profile = c.execute("SELECT * FROM profiles WHERE emp_id=?", (emp_id,)).fetchone()
    if profile:
        return {"age": profile[1], "risk_level": profile[2], "savings_balance": profile[3], "emergency_fund": profile[4]}
    return {"age": 25, "risk_level": "Medium", "savings_balance": 0.0, "emergency_fund": 0.0}

def analyze_behavior(salary, total_expenses, profile):
    ratio = (total_expenses / salary) if salary > 0 else 0
    if ratio > 0.7:
        return {"type": "💸 High Spender", "message": "You spend >70% heavily on non-essentials. Restrict discretionary spending immediately.", "color": "danger"}
    elif ratio > 0.4:
        return {"type": "⚖️ Balanced Spender", "message": "You maintain a solid expense-to-income ratio. Good job.", "color": "warning"}
    else:
        return {"type": "🧠 Smart Saver", "message": "You have excellent spending habits and high financial discipline.", "color": "success"}

def check_risks(salary, total_expenses, profile):
    risks = []
    expense_ratio = total_expenses / salary if salary > 0 else 0
    if expense_ratio > 0.4:
        risks.append("⚠️ High EMI/Expense burden (>40% of salary).")
    if profile['emergency_fund'] < total_expenses * 3:
        risks.append(f"⚠️ Low Emergency Fund. Try saving at least ₹{round(total_expenses * 3)}.")
    if profile['savings_balance'] == 0:
        risks.append("⚠️ No tracked savings. Start a recurring deposit!")
    return risks

def calculate_survival_months(total_expenses, emergency_fund):
    return round(emergency_fund / total_expenses, 1) if total_expenses > 0 else 99.9

def calculate_health_score(salary, total_expenses, profile):
    score = 100
    expense_ratio = total_expenses / salary if salary > 0 else 0
    
    # 1. EMI Burden
    if expense_ratio > 0.5:
        score -= int((expense_ratio - 0.5) * 100)
    elif expense_ratio > 0.3:
        score -= int((expense_ratio - 0.3) * 50)
        
    # 2. Emergency Fund Presence
    if profile['emergency_fund'] < total_expenses * 3:
        score -= 20
    elif profile['emergency_fund'] < total_expenses * 6:
        score -= 10
        
    # 3. Investment/Savings
    if profile['savings_balance'] < salary * 0.5:
        score -= 15
        
    return max(0, min(100, int(score)))

def smart_tax_engine(salary):
    yearly_salary = salary * 12
    taxes = 0
    if yearly_salary > 1500000:
        taxes = (yearly_salary - 1500000) * 0.3 + 150000
    elif yearly_salary > 1200000:
        taxes = (yearly_salary - 1200000) * 0.2 + 90000
    elif yearly_salary > 900000:
        taxes = (yearly_salary - 900000) * 0.15 + 45000
    elif yearly_salary > 600000:
        taxes = (yearly_salary - 600000) * 0.1 + 15000
    elif yearly_salary > 300000:
        taxes = (yearly_salary - 300000) * 0.05
        
    suggestions = []
    savings_opportunity = 0
    
    if yearly_salary > 500000:
        suggestions.append("Apply for Section 80C (PPF, ELSS, EPF). Investing ₹1.5L can save you up to ₹45,000 in taxes.")
        savings_opportunity += 45000
        suggestions.append("Consider Health Insurance under Section 80D to save an additional ₹7,500 tax.")
        savings_opportunity += 7500
    if yearly_salary > 1000000:
        suggestions.append("Invest ₹50,000 in NPS (Section 80CCD) for extra deduction.")
        savings_opportunity += 15000
        
    return {"estimated_tax_yearly": round(taxes, 2), "estimated_tax_monthly": round(taxes/12, 2), "suggestions": suggestions, "savings_opportunity": savings_opportunity}

def future_simulator(salary, years, increment_rate=0.08, return_rate=0.10, monthly_savings_rate=0.2):
    total_corpus = 0
    current_salary = salary
    for m in range(years * 12):
        saved = current_salary * monthly_savings_rate
        total_corpus += saved
        total_corpus *= (1 + return_rate / 12)
        if m % 12 == 11:
            current_salary *= (1 + increment_rate)
            
    return round(total_corpus, 2)

def dynamic_smart_split(salary, expenses, profile):
    # Adjust standard rules based on Risk Type and Age
    
    total_expenses = sum(e[3] for e in expenses)
    remaining = salary - total_expenses
    if remaining < 0:
        remaining = 0
        
    age = profile['age']
    risk = profile['risk_level']
    
    # Base defaults logic
    savings_pct = 0.20
    invest_pct = 0.10
    daily_pct = 0.60
    
    if age < 30:
        if risk == "High": invest_pct += 0.15; daily_pct -= 0.15
        elif risk == "Medium": invest_pct += 0.05; savings_pct += 0.05; daily_pct -= 0.10
    else:
        if risk == "Low": savings_pct += 0.15; daily_pct -= 0.15
        
    result = {}
    for exp in expenses:
        label = "EMI" if exp[4] else "Expense"
        result[f"{label}: {exp[2]}"] = exp[3]
        
    result["Bank (Adjusted Needs)"] = round(remaining * daily_pct, 2)
    result["High-Yield Savings"] = round(remaining * savings_pct, 2)
    result["Market Investments"] = round(remaining * invest_pct, 2)
    result["Insurance & Tax Buffer"] = round(remaining * 0.10, 2)
    
    return result
