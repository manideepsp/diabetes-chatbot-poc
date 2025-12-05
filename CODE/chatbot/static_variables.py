industry_occupation_map = {
    "Healthcare": ["Doctor", "Nurse", "Pharmacist", "Medical Technician", "Healthcare Administrator"],
    "Education": ["Teacher", "Professor", "Administrator", "Researcher", "Librarian"],
    "Information Technology": ["Software Engineer", "Data Scientist", "System Administrator", "IT Support", "Cybersecurity Analyst"],
    "Finance": ["Accountant", "Financial Analyst", "Banker", "Auditor", "Investment Manager"],
    "Manufacturing": ["Factory Worker", "Engineer", "Quality Inspector", "Production Manager"],
    "Retail": ["Sales Associate", "Store Manager", "Cashier", "Inventory Clerk"],
    "Transportation": ["Driver", "Pilot", "Logistics Coordinator", "Mechanic"],
    "Hospitality": ["Chef", "Waiter", "Hotel Manager", "Housekeeping"],
    "Public Sector": ["Government Official", "Police Officer", "Firefighter", "Social Worker"],
    "Other": ["Other"]
}


all_questions = [
    # Core Demographics
    {"id": 1, "key": "age", "question": "How old are you?", "type": "number"},
    {"id": 2, "key": "gender", "question": "What is your gender?", "type": "options", "options": ["Male", "Female", "Other"]},
    {"id": 3, "key": "height", "question": "What is your height (in cm)?", "type": "number"},
    {"id": 4, "key": "weight", "question": "What is your weight (in kg)?", "type": "number"},

    # Major Risk Factors
    {"id": 5, "key": "family_history", "question": "Is there a family history of diabetes?", 
     "type": "options", "options": ["No", "One Parent", "Both Parents", "Sibling", "Not Sure"]},

    {"id": 6, "key": "waist_circumference", 
     "question": "What is your waist circumference range?", 
     "type": "options", 
     "options": [
        "Male < 90 cm / Female < 80 cm",
        "Male 90–99 cm / Female 80–89 cm",
        "Male ≥ 100 cm / Female ≥ 90 cm"
     ]},

    {"id": 7, "key": "physical_activity", 
     "question": "How often do you engage in physical activity?", 
     "type": "options", 
     "options": ["Daily", "3–5 days/week", "1–2 days/week", "Rarely", "Never"]},

    {"id": 8, "key": "smoking", "question": "Do you smoke?", "type": "options", "options": ["Yes", "No"]},

    {"id": 9, "key": "alcohol_consumption", 
     "question": "How often do you consume alcohol?", 
     "type": "options", 
     "options": ["Never", "Occasional", "Regular"]},

    # Diet & Lifestyle
    {"id": 10, "key": "diet_pattern", 
     "question": "How would you describe your dietary habits?", 
     "type": "options", 
     "options": ["Mostly Healthy", "Mixed", "Mostly Unhealthy"]},

    {"id": 11, "key": "sleep_hours", 
     "question": "How many hours of sleep do you get per night?", 
     "type": "options", 
     "options": ["<5", "5–6", "7–8", ">8"]},

    {"id": 12, "key": "stress_level", 
     "question": "How would you rate your stress levels?", 
     "type": "options", 
     "options": ["Low", "Moderate", "High"]},

    # Symptoms (High Predictive Value)
    {"id": 13, "key": "polyuria", "question": "Do you frequently urinate (polyuria)?", "type": "options", "options": ["Yes", "No"]},
    {"id": 14, "key": "polydipsia", "question": "Do you often feel excessive thirst (polydipsia)?", "type": "options", "options": ["Yes", "No"]},
    {"id": 15, "key": "sudden_weight_loss", "question": "Have you experienced sudden weight loss recently?", "type": "options", "options": ["Yes", "No"]},
    {"id": 16, "key": "weakness", "question": "Do you often feel weakness or fatigue?", "type": "options", "options": ["Yes", "No"]},
    {"id": 17, "key": "delayed_healing", "question": "Do your wounds take longer than usual to heal?", "type": "options", "options": ["Yes", "No"]},
    {"id": 18, "key": "visual_blurring", "question": "Do you have episodes of visual blurring?", "type": "options", "options": ["Yes", "No"]},
    {"id": 19, "key": "polyphagia", "question": "Do you experience increased hunger (polyphagia)?", "type": "options", "options": ["Yes", "No"]},

    # Optional Clinical Values
    {"id": 20, "key": "fasting_blood_sugar", 
     "question": "What are your fasting blood sugar levels?", 
     "type": "options", 
     "options": ["Normal", "Prediabetic", "Diabetic", "Not Measured"]},

    {"id": 21, "key": "cholesterol_levels", 
     "question": "Do you know your cholesterol levels?", 
     "type": "options", 
     "options": ["Normal", "Borderline", "High", "Unknown"]},

    {"id": 22, "key": "blood_pressure_status", 
     "question": "What best describes your blood pressure?", 
     "type": "options", 
     "options": ["Normal", "Elevated", "Hypertension", "Unknown"]},

    # Meta
    {"id": 23, "key": "follow_up", 
     "question": "Would you like personalized lifestyle suggestions after this questionnaire?", 
     "type": "options", 
     "options": ["Yes", "No"]},
]
