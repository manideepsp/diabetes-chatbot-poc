# --- Scoring Function ---
def diabetes_risk_score(responses):
    score = 0
    symptom_keys = [
        'thirst', 'frequent_urination', 'unexplained_weight_loss',
        'tiredness', 'blurred_vision', 'slow_healing', 'numbness_or_tingling', 'frequent_infections', 'hunger'
    ]
    for k in symptom_keys:
        if responses.get(k, "No") == "Yes":
            score += 2
    if responses.get('family_history_diabetes', "No") == "Yes":
        score += 2
    if responses.get('hypertension', "No") == "Yes":
        score += 1
    if responses.get('cholesterol', "No") == "Yes":
        score += 1
    age = int(responses.get('age', 0))
    bmi = 0
    if responses.get('height') and responses.get('weight'):
        height_m = float(responses['height']) / 100
        bmi = float(responses['weight']) / (height_m ** 2)
        if bmi > 27:
            score += 2
    if age > 45:
        score += 1
    if responses.get('physical_activity', "Yes") == "No":
        score += 1
    if responses.get('diet') == "High in sugar and processed foods":
        score += 1
    if responses.get('smoking', "No") == "Yes":
        score += 1
    if responses.get('gestational_diabetes', "No") == "Yes":
        score += 2
    if responses.get('large_baby', "No") == "Yes":
        score += 1
    if responses.get('previous_test_result', "No") == "Yes":
        score += 3
    if score >= 8:
        risk = "High"
    elif score >= 4:
        risk = "Medium"
    else:
        risk = "Low"
    return risk, score