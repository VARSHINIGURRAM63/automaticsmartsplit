def salary_advisor(salary):
    if salary < 20000:
        savings = 0.10
        investment = 0.05
        emergency = 0.05
    elif salary < 50000:
        savings = 0.20
        investment = 0.10
        emergency = 0.10
    elif salary < 100000:
        savings = 0.25
        investment = 0.15
        emergency = 0.10
    else:
        savings = 0.30
        investment = 0.20
        emergency = 0.10

    expenses = 1 - (savings + investment + emergency)

    return {
        "Savings": round(salary * savings, 2),
        "Investment": round(salary * investment, 2),
        "Emergency Fund": round(salary * emergency, 2),
        "Recommended Expenses": round(salary * expenses, 2),
        "Yearly Savings Projection": round(salary * savings * 12, 2)
    }
