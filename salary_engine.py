def split_salary(salary, expenses=None):
    if expenses is None:
        expenses = []
        
    result = {}
    
    # First priority: Deduct specific EMIs and Expenses guarantees
    remaining_salary = salary
    for exp in expenses:
        reason = exp[2]
        amount = exp[3]
        is_emi = exp[4]
        label = "EMI" if is_emi else "Expense"
        result[f"{label}: {reason}"] = amount
        remaining_salary -= amount
        
    if remaining_salary < 0:
        remaining_salary = 0 # Cannot allocate negative amounts
        
    # Then split the remainder using the standard rules
    rules = {
        "Bank (Daily Needs)": 0.60,
        "Savings": 0.20,
        "Investment": 0.10,
        "Insurance": 0.05,
        "Tax": 0.05
    }
    
    for category, percent in rules.items():
        result[category] = round(remaining_salary * percent, 2)

    return result
