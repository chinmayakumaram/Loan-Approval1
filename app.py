from flask import Flask, request, render_template, jsonify, redirect, url_for, session, flash
from werkzeug.security import check_password_hash, generate_password_hash
import pickle
import numpy as np
import pandas as pd
import csv
import os
from datetime import datetime
import gspread
from google.oauth2.service_account import Credentials

app = Flask(__name__)
app.secret_key = "Chinmaya@2005"

# Demo user store (replace with real DB in production)
USERS = {
    "admin": generate_password_hash("password123")
}

# Load the scaler and model from pickle files
scaler = pickle.load(open("Model/scalerr.pkl", "rb"))
model = pickle.load(open("Model/log_reg.pkl", "rb"))

# Authenticate
SCOPES = ['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive']
creds = Credentials.from_service_account_file('service-account.json', scopes=SCOPES)
client = gspread.authorize(creds)

# Open the sheet by ID
sheet = client.open_by_key('1MFZ653eam6CrnaFjo3fZKSQLSTwvLhm3rIlkM7ozGoI')

# Select the worksheet by name
worksheet = sheet.worksheet('Sheet1')  # Change 'Sheet1' to your actual tab name

def login_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.route('/')
def index():
    return render_template("index.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        pw_hash = USERS.get(username)
        if pw_hash and check_password_hash(pw_hash, password):
            session["user"] = username
            return redirect(url_for("predict"))
        flash("Invalid credentials", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))

@app.route('/predict', methods=["GET"])
@login_required
def predict():
    return render_template('predict.html')

@app.route('/predictdata', methods=['POST'])
@login_required
def predict_datapoint():
    if request.method == 'POST':
        # Retrieve and process form data
        no_of_dependents = int(request.form.get("no_of_dependents"))
        education = int(request.form.get("education"))
        self_employed = int(request.form.get("self_employed"))
        income_annum = float(request.form.get("income_annum"))
        loan_amount = float(request.form.get("loan_amount"))
        loan_term = float(request.form.get("loan_term"))
        cibil_score = float(request.form.get("cibil_score"))
        residential_assets_value = float(request.form.get("residential_assets_value"))
        commercial_assets_value = float(request.form.get("commercial_assets_value"))
        luxury_assets_value = float(request.form.get("luxury_assets_value"))
        bank_asset_value = float(request.form.get("bank_asset_value"))

        # Prepare data for prediction
        new_data = pd.DataFrame([[no_of_dependents, education, self_employed, income_annum,
                                  loan_amount, loan_term, cibil_score,
                                  residential_assets_value, commercial_assets_value,
                                  luxury_assets_value, bank_asset_value]],
                                columns=['no_of_dependents', 'education', 'self_employed', 'income_annum',
                                         'loan_amount', 'loan_term', 'cibil_score',
                                         'residential_assets_value', 'commercial_assets_value',
                                         'luxury_assets_value', 'bank_asset_value'])

        # Scale and predict
        new_data_scaled = scaler.transform(new_data)
        prediction = model.predict(new_data_scaled)

        result = 'Approved' if prediction[0] == 1 else 'Rejected'
        return render_template(
            'single_prediction.html',
            result=result,
            no_of_dependents=no_of_dependents,
            education=education,
            self_employed=self_employed,
            income_annum=income_annum,
            loan_amount=loan_amount,
            loan_term=loan_term,
            cibil_score=cibil_score,
            residential_assets_value=residential_assets_value,
            commercial_assets_value=commercial_assets_value,
            luxury_assets_value=luxury_assets_value,
            bank_asset_value=bank_asset_value
        )

@app.route('/api/dashboard')
def dashboard_data():
    data = {
        "bar": {
            "label": "Approvals",
            "labels": ["Approved", "Rejected", "Pending"],
            "values": [420, 180, 55],
            "colors": ["#4CAF50", "#F44336", "#FFC107"]
        },
        "pie": {
            "labels": ["Salaried", "Self-Employed", "Others"],
            "values": [320, 200, 80]
        },
        "scatter": {
            "label": "Income vs Loan Amount",
            "xLabel": "Annual Income",
            "yLabel": "Requested Loan",
            "points": [
                {"x": 50000, "y": 120000},
                {"x": 75000, "y": 200000},
                {"x": 30000, "y": 80000},
                {"x": 120000, "y": 500000}
            ]
        }
    } 
    return jsonify(data)

@app.route('/support', methods=['POST'])
def support():
    """Accepts support reports as JSON and appends to support_reports.csv."""
    try:
        payload = request.get_json(force=True)
        message = payload.get('message', '').strip()
        contact = payload.get('contact', '').strip()
        user = payload.get('user', '') or session.get('user', '') or 'anonymous'
        if not message:
            return jsonify({'ok': False, 'error': 'Empty message'}), 400

        row = [datetime.utcnow().isoformat(), user, contact, message]
        # Path to your service account credentials file
        creds_path = 'service-account.json'
        # Google Sheets document ID (from the URL)
        sheet_id = '1MFZ653eam6CrnaFjo3fZKSQLSTwvLhm3rIlkM7ozGoI'
        # Name of the worksheet/tab to write to
        worksheet_name = 'Sheet1'

        # Authenticate and open the sheet
        scopes = [
            'https://www.googleapis.com/auth/spreadsheets',
            'https://www.googleapis.com/auth/drive'
        ]
        creds = Credentials.from_service_account_file(creds_path, scopes=scopes)
        client = gspread.authorize(creds)
        sheet = client.open_by_key(sheet_id)
        worksheet = sheet.worksheet(worksheet_name)

        # If the sheet is empty, add header
        if worksheet.row_count == 0 or not worksheet.get_all_values():
            worksheet.append_row(['timestamp_utc', 'user', 'contact', 'message'])
        worksheet.append_row(row)

        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0")
