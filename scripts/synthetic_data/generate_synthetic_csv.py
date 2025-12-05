import os
import csv
import random
import json
from datetime import datetime, timedelta


def generate_synthetic_csvs(base_dir: str = None, users_count: int = 10_000) -> str:
    """Generate synthetic CSVs for users, questionnaire_responses, assessments, assessment_features.

    Files are written under base_dir (default: data/synthetic relative to project root).
    Returns the absolute output directory path.
    """
    random.seed(42)

    # Output directory
    if base_dir is None:
        base_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "data", "synthetic")
    base_dir = os.path.abspath(base_dir)
    os.makedirs(base_dir, exist_ok=True)

    # Helpers
    def random_date(days_back=180):
        return (datetime.now() - timedelta(days=random.randint(0, days_back))).strftime('%Y-%m-%d %H:%M:%S')

    def random_dob(min_age=10, max_age=90):
        age = random.randint(min_age, max_age)
        return (datetime.now() - timedelta(days=age*365 + random.randint(0, 365))).strftime('%Y-%m-%d')

    def generate_uuid():
        return f"{random.randint(10000000, 99999999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(100000000000, 999999999999)}"

    # Pools
    first_names = [
        "James","Mary","John","Patricia","Robert","Jennifer","Michael","Linda","William","Elizabeth",
        "David","Barbara","Richard","Susan","Joseph","Jessica","Thomas","Sarah","Charles","Karen",
        "Raj","Priya","Ahmed","Fatima","Chen","Wei","Diego","Maria","Ivan","Olga"
    ]
    last_names = [
        "Smith","Johnson","Williams","Brown","Jones","Garcia","Miller","Davis","Rodriguez","Martinez",
        "Patel","Singh","Kumar","Wang","Li","Zhang","Kim","Nguyen","Silva","Santos"
    ]
    places = [
        "New York","Los Angeles","Chicago","Houston","Phoenix","Mumbai","Delhi","Beijing","London","Paris",
        "Toronto","Sydney","Berlin","Tokyo","Singapore","Dubai","Boston","Seattle","Austin","Miami"
    ]
    industries = [
        "Healthcare","Technology","Education","Finance","Retail","Manufacturing","Construction","Hospitality",
        "Transportation","Real Estate","Consulting","Media","Legal","Government","Agriculture"
    ]

    users, questionnaire_responses, assessments, assessment_features = [], [], [], []

    qr_id = 1
    assess_id = 1
    af_id = 1

    for i in range(1, users_count + 1):
        gender = random.choice(["Male", "Female", "Other"])
        name = f"{random.choice(first_names)} {random.choice(last_names)}"
        u = {
            'id': i,
            'username': f"user{i}",
            'password_hash': f"$2b$12${random.randint(10**20, 10**22)}",
            'name': name,
            'dob': random_dob(),
            'gender': gender,
            'place': random.choice(places),
            'industry': random.choice(industries),
            'created_at': random_date(180)
        }
        users.append(u)

        user_age = (datetime.now() - datetime.strptime(u['dob'], '%Y-%m-%d')).days // 365
        num_assessments = random.choices([1, 2, 3], weights=[0.6, 0.3, 0.1])[0]

        for _ in range(num_assessments):
            session_id = generate_uuid()
            created_at = random_date(180)

            age = user_age
            gender = u['gender']

            # Height/weight distributions by gender
            if gender == "Male":
                height = int(random.gauss(175, 8))
                weight = int(random.gauss(80, 15))
            elif gender == "Female":
                height = int(random.gauss(162, 7))
                weight = int(random.gauss(65, 12))
            else:
                height = int(random.gauss(168, 10))
                weight = int(random.gauss(72, 14))

            height = max(130, min(210, height))
            weight = max(35, min(180, weight))
            bmi = weight / ((height/100) ** 2)

            smoking = "Yes" if random.random() < 0.25 else "No"
            alcohol = random.choices(["None","Occasional","Regular"], weights=[0.5,0.35,0.15])[0]

            # Activity vs BMI
            if bmi < 25:
                physical_activity = random.choices(["Sedentary","Light","Moderate","Active"], weights=[0.1,0.2,0.35,0.35])[0]
            elif bmi < 30:
                physical_activity = random.choices(["Sedentary","Light","Moderate","Active"], weights=[0.2,0.3,0.3,0.2])[0]
            else:
                physical_activity = random.choices(["Sedentary","Light","Moderate","Active"], weights=[0.4,0.3,0.2,0.1])[0]

            # Diet vs BMI
            if bmi < 25:
                diet_pattern = random.choices(["Poor","Moderate","Healthy"], weights=[0.1,0.3,0.6])[0]
            elif bmi < 30:
                diet_pattern = random.choices(["Poor","Moderate","Healthy"], weights=[0.2,0.5,0.3])[0]
            else:
                diet_pattern = random.choices(["Poor","Moderate","Healthy"], weights=[0.4,0.4,0.2])[0]

            sleep_hours = random.choices(["Short","Normal","Long"], weights=[0.2,0.6,0.2])[0]
            stress_level = random.choices(["Low","Medium","High"], weights=[0.3,0.5,0.2])[0]
            waist_circumference = "High" if bmi > 28 or random.random() < 0.3 else "Normal"

            bp_risk = min(0.8, (age - 20) / 100 + (bmi - 20) / 50)
            blood_pressure_status = random.choices(["Normal","Prehypertension","Hypertension"],
                                                   weights=[max(0.1, 0.6 - bp_risk), 0.3, min(0.6, bp_risk)])[0]

            chol_risk = min(0.7, (age - 20) / 80 + (bmi - 22) / 40)
            cholesterol_levels = random.choices(["Normal","Borderline","High"],
                                                weights=[max(0.2, 0.7 - chol_risk), 0.2, min(0.5, chol_risk)])[0]

            family_history = "Yes" if random.random() < 0.35 else "No"

            fbs_risk = (age - 20) / 100 + (bmi - 22) / 40
            fasting_blood_sugar = random.choices(["Normal","Impaired","Diabetic"],
                                                 weights=[max(0.3, 0.75 - fbs_risk),
                                                          min(0.4, 0.15 + fbs_risk/2),
                                                          min(0.3, fbs_risk/2)])[0]

            # Symptom clusters vs FBS
            if fasting_blood_sugar == "Diabetic":
                polyuria = "Yes" if random.random() < 0.7 else "No"
                polydipsia = "Yes" if random.random() < 0.7 else "No"
                polyphagia = "Yes" if random.random() < 0.6 else "No"
                sudden_weight_loss = "Yes" if random.random() < 0.5 else "No"
                weakness = "Yes" if random.random() < 0.6 else "No"
                visual_blurring = "Yes" if random.random() < 0.5 else "No"
                delayed_healing = "Yes" if random.random() < 0.5 else "No"
            elif fasting_blood_sugar == "Impaired":
                polyuria = "Yes" if random.random() < 0.4 else "No"
                polydipsia = "Yes" if random.random() < 0.4 else "No"
                polyphagia = "Yes" if random.random() < 0.3 else "No"
                sudden_weight_loss = "Yes" if random.random() < 0.2 else "No"
                weakness = "Yes" if random.random() < 0.3 else "No"
                visual_blurring = "Yes" if random.random() < 0.2 else "No"
                delayed_healing = "Yes" if random.random() < 0.2 else "No"
            else:
                polyuria = "Yes" if random.random() < 0.1 else "No"
                polydipsia = "Yes" if random.random() < 0.1 else "No"
                polyphagia = "Yes" if random.random() < 0.1 else "No"
                sudden_weight_loss = "Yes" if random.random() < 0.05 else "No"
                weakness = "Yes" if random.random() < 0.15 else "No"
                visual_blurring = "Yes" if random.random() < 0.1 else "No"
                delayed_healing = "Yes" if random.random() < 0.1 else "No"

            follow_up = "Yes" if random.random() < 0.3 else "No"

            # Risk score assembly
            risk_score = 0
            risk_score += min(25, (age - 20) * 0.4)
            if bmi >= 30: risk_score += 20
            elif bmi >= 25: risk_score += 10
            if fasting_blood_sugar == "Diabetic": risk_score += 35
            elif fasting_blood_sugar == "Impaired": risk_score += 20
            if waist_circumference == "High": risk_score += 8
            if blood_pressure_status == "Hypertension": risk_score += 10
            elif blood_pressure_status == "Prehypertension": risk_score += 5
            if cholesterol_levels == "High": risk_score += 8
            elif cholesterol_levels == "Borderline": risk_score += 4
            if family_history == "Yes": risk_score += 8
            if smoking == "Yes": risk_score += 5
            if alcohol == "Regular": risk_score += 3
            if physical_activity == "Sedentary": risk_score += 5
            if diet_pattern == "Poor": risk_score += 5
            if stress_level == "High": risk_score += 3
            symptoms = [polyuria, polydipsia, polyphagia, sudden_weight_loss, weakness, visual_blurring, delayed_healing]
            risk_score += symptoms.count("Yes") * 2
            if physical_activity == "Active": risk_score -= 8
            elif physical_activity == "Moderate": risk_score -= 4
            if diet_pattern == "Healthy": risk_score -= 8

            risk_score = max(0, min(100, int(risk_score)))
            if risk_score <= 33: risk_level = "Low"
            elif risk_score <= 66: risk_level = "Medium"
            else: risk_level = "High"

            ml_risk_score = max(0, min(100, risk_score + random.randint(-7, 7)))
            if ml_risk_score <= 33 and risk_level != "Low": ml_risk_score = 34
            elif 34 <= ml_risk_score <= 66 and risk_level != "Medium": ml_risk_score = 30 if risk_level == "Low" else 67
            elif ml_risk_score > 66 and risk_level != "High": ml_risk_score = 60

            # Interventions and justification
            interventions = []
            if bmi >= 25: interventions.append("Weight management recommended")
            if physical_activity in ["Sedentary","Light"]: interventions.append("Increase physical activity to 150 min/week")
            if diet_pattern != "Healthy": interventions.append("Adopt balanced diet with more vegetables and whole grains")
            if fasting_blood_sugar != "Normal": interventions.append("Consult physician for blood sugar management")
            if blood_pressure_status != "Normal": interventions.append("Monitor blood pressure regularly")
            if smoking == "Yes": interventions.append("Smoking cessation strongly recommended")
            if stress_level == "High": interventions.append("Practice stress reduction techniques")
            interventions_text = "; ".join(interventions) if interventions else "Maintain healthy lifestyle habits"

            justification_parts = []
            if fasting_blood_sugar == "Diabetic": justification_parts.append("diabetic blood sugar levels")
            elif fasting_blood_sugar == "Impaired": justification_parts.append("impaired fasting glucose")
            if bmi >= 30: justification_parts.append("obesity")
            elif bmi >= 25: justification_parts.append("overweight")
            if age > 60: justification_parts.append("advanced age")
            if family_history == "Yes": justification_parts.append("family history")
            if blood_pressure_status == "Hypertension": justification_parts.append("hypertension")
            if symptoms.count("Yes") >= 3: justification_parts.append("multiple diabetes symptoms")
            justification = f"Risk elevated due to: {', '.join(justification_parts)}" if justification_parts else \
                            "Low risk based on healthy lifestyle factors and normal metabolic indicators"

            # Responses JSON
            responses_json = {
                "age": age, "height": height, "weight": weight, "gender": gender,
                "smoking": smoking, "polyuria": polyuria, "weakness": weakness, "follow_up": follow_up,
                "polydipsia": polydipsia, "polyphagia": polyphagia, "sleep_hours": sleep_hours,
                "diet_pattern": diet_pattern, "stress_level": stress_level, "family_history": family_history,
                "delayed_healing": delayed_healing, "visual_blurring": visual_blurring,
                "physical_activity": physical_activity, "cholesterol_levels": cholesterol_levels,
                "sudden_weight_loss": sudden_weight_loss, "alcohol_consumption": alcohol,
                "fasting_blood_sugar": fasting_blood_sugar, "waist_circumference": waist_circumference,
                "blood_pressure_status": blood_pressure_status
            }

            # Encodings
            encodings = {
                'gender_enc': {'Male': 0, 'Female': 1, 'Other': 2}[gender],
                'smoking_enc': {'No': 0, 'Yes': 1}[smoking],
                'polyuria_enc': {'No': 0, 'Yes': 1}[polyuria],
                'weakness_enc': {'No': 0, 'Yes': 1}[weakness],
                'follow_up_enc': {'No': 0, 'Yes': 1}[follow_up],
                'polydipsia_enc': {'No': 0, 'Yes': 1}[polydipsia],
                'polyphagia_enc': {'No': 0, 'Yes': 1}[polyphagia],
                'sleep_hours_enc': {'Short': 0, 'Normal': 1, 'Long': 2}[sleep_hours],
                'diet_pattern_enc': {'Poor': 0, 'Moderate': 1, 'Healthy': 2}[diet_pattern],
                'stress_level_enc': {'Low': 0, 'Medium': 1, 'High': 2}[stress_level],
                'family_history_enc': {'No': 0, 'Yes': 1}[family_history],
                'delayed_healing_enc': {'No': 0, 'Yes': 1}[delayed_healing],
                'visual_blurring_enc': {'No': 0, 'Yes': 1}[visual_blurring],
                'physical_activity_enc': {'Sedentary': 0, 'Light': 1, 'Moderate': 2, 'Active': 3}[physical_activity],
                'cholesterol_levels_enc': {'Normal': 0, 'Borderline': 1, 'High': 2}[cholesterol_levels],
                'sudden_weight_loss_enc': {'No': 0, 'Yes': 1}[sudden_weight_loss],
                'alcohol_consumption_enc': {'None': 0, 'Occasional': 1, 'Regular': 2}[alcohol],
                'fasting_blood_sugar_enc': {'Normal': 0, 'Impaired': 1, 'Diabetic': 2}[fasting_blood_sugar],
                'waist_circumference_enc': {'Normal': 0, 'High': 1}[waist_circumference],
                'blood_pressure_status_enc': {'Normal': 0, 'Prehypertension': 1, 'Hypertension': 2}[blood_pressure_status]
            }

            # Append rows
            questionnaire_responses.append({
                'id': qr_id, 'user_id': u['id'], 'session_id': session_id,
                'responses': json.dumps(responses_json), 'created_at': created_at
            })
            assessments.append({
                'id': assess_id, 'user_id': u['id'], 'session_id': session_id,
                'risk_level': risk_level, 'risk_score': risk_score, 'ml_risk_score': ml_risk_score,
                'interventions': interventions_text, 'justification': justification, 'created_at': created_at
            })
            assessment_features.append({
                'id': af_id, 'assessment_id': assess_id, 'user_id': u['id'], 'session_id': session_id,
                'age': age, 'height': height, 'weight': weight, 'gender': gender, 'smoking': smoking,
                'polyuria': polyuria, 'weakness': weakness, 'follow_up': follow_up, 'polydipsia': polydipsia,
                'polyphagia': polyphagia, 'sleep_hours': sleep_hours, 'diet_pattern': diet_pattern,
                'stress_level': stress_level, 'family_history': family_history, 'delayed_healing': delayed_healing,
                'visual_blurring': visual_blurring, 'physical_activity': physical_activity,
                'cholesterol_levels': cholesterol_levels, 'sudden_weight_loss': sudden_weight_loss,
                'alcohol_consumption': alcohol, 'fasting_blood_sugar': fasting_blood_sugar,
                'waist_circumference': waist_circumference, 'blood_pressure_status': blood_pressure_status,
                **encodings
            })
            qr_id += 1; assess_id += 1; af_id += 1

    def write_csv(path, rows, fieldnames):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(rows)

    write_csv(os.path.join(base_dir, "users.csv"),
              users, ['id','username','password_hash','name','dob','gender','place','industry','created_at'])
    write_csv(os.path.join(base_dir, "questionnaire_responses.csv"),
              questionnaire_responses, ['id','user_id','session_id','responses','created_at'])
    write_csv(os.path.join(base_dir, "assessments.csv"),
              assessments, ['id','user_id','session_id','risk_level','risk_score','ml_risk_score','interventions','justification','created_at'])
    af_fieldnames = ['id','assessment_id','user_id','session_id','age','height','weight','gender','smoking','polyuria',
                     'weakness','follow_up','polydipsia','polyphagia','sleep_hours','diet_pattern','stress_level',
                     'family_history','delayed_healing','visual_blurring','physical_activity','cholesterol_levels',
                     'sudden_weight_loss','alcohol_consumption','fasting_blood_sugar','waist_circumference',
                     'blood_pressure_status','gender_enc','smoking_enc','polyuria_enc','weakness_enc','follow_up_enc',
                     'polydipsia_enc','polyphagia_enc','sleep_hours_enc','diet_pattern_enc','stress_level_enc',
                     'family_history_enc','delayed_healing_enc','visual_blurring_enc','physical_activity_enc',
                     'cholesterol_levels_enc','sudden_weight_loss_enc','alcohol_consumption_enc','fasting_blood_sugar_enc',
                     'waist_circumference_enc','blood_pressure_status_enc']
    write_csv(os.path.join(base_dir, "assessment_features.csv"), assessment_features, af_fieldnames)

    return base_dir


if __name__ == "__main__":
    out_dir = generate_synthetic_csvs()
    print(f"Synthetic CSVs saved under: {out_dir}")
