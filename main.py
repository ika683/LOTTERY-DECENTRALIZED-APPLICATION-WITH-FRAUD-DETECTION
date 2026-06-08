import pandas as pd
import numpy as np
import pickle
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
import hashlib
import json
from datetime import datetime

# ==========================
# 1 DATA READING
# ==========================

print("===== DATA READING =====")

df = pd.read_csv("financial_data.csv")

print("Dataset Shape:", df.shape)

print("\nFirst 10 Rows of Dataset:")
print(df.head(10))


# ==========================
# 2 HANDLE MISSING VALUES
# ==========================

print("\n===== MISSING VALUES =====")

print("Missing values before cleaning:")
print(df.isnull().sum())

for col in df.columns:

    if df[col].dtype == "object":
        df[col] = df[col].fillna(df[col].mode()[0])
    else:
        df[col] = df[col].fillna(df[col].median())

print("\nMissing values after cleaning:")
print(df.isnull().sum())


# ==========================
# 3 REMOVE DUPLICATES
# ==========================

print("\n===== DUPLICATE CHECK =====")

print("Duplicate rows before:", df.duplicated().sum())

df = df.drop_duplicates()

print("Duplicate rows after:", df.duplicated().sum())


# ==========================
# 4 CONVERT TRANSACTION TIME
# ==========================

print("\n===== TIME CONVERSION =====")

df["transaction_time"] = pd.to_datetime(df["transaction_time"]).dt.hour

print("Transaction Time Converted to Hour")


# ==========================
# 5 LABEL ENCODING
# ==========================

print("\n===== LABEL ENCODING =====")

le = LabelEncoder()

categorical_cols = df.select_dtypes(include=['object']).columns

print("Categorical Columns:", list(categorical_cols))

for col in categorical_cols:
    
    df[col] = le.fit_transform(df[col])
    
    print(f"Encoded Column: {col}")

print("\nData Types After Encoding:")
print(df.dtypes)


# ==========================
# 6 FEATURE SELECTION
# ==========================

print("\n===== FEATURE SELECTION =====")

X = df[["amount","customer_age","transaction_time"]]

y = df["is_fraudulent"]

print("Selected Features:")
print(X.head())


# ==========================
# 7 FEATURE SCALING
# ==========================

print("\n===== FEATURE SCALING =====")

scaler = StandardScaler()

X = scaler.fit_transform(X)

print("Feature Scaling Completed")


# ==========================
# 8 TRAIN TEST SPLIT
# ==========================

print("\n===== TRAIN TEST SPLIT =====")

X_train, X_test, y_train, y_test = train_test_split(
    X,y,test_size=0.2,random_state=42
)

print("Training Data Shape:", X_train.shape)
print("Testing Data Shape:", X_test.shape)


# ==========================
# 9 MODEL TRAINING
# ==========================

print("\n===== ALGORITHM ACCURACY =====")


# --------------------------
# Logistic Regression
# --------------------------

print("\nTraining Logistic Regression...")

model = LogisticRegression()

model.fit(X_train,y_train)

lr_pred = model.predict(X_test)

lr_accuracy = accuracy_score(y_test,lr_pred)*100

print("Logistic Regression Accuracy:",lr_accuracy,"%")



# --------------------------
# Random Forest
# --------------------------

print("\nTraining Random Forest...")

rf = RandomForestClassifier(random_state=42)

rf.fit(X_train,y_train)

rf_pred = rf.predict(X_test)

rf_accuracy = accuracy_score(y_test,rf_pred)*100

print("Random Forest Accuracy:",rf_accuracy,"%")



# --------------------------
# Hybrid Model
# --------------------------

print("\nTraining Hybrid Model (Rules + Random Forest)...")

def rule_based_prediction(data):

    rule_preds = []

    for row in data:

        amount = row[0]
        age = row[1]
        hour = row[2]

        rule_flag = 0

        # Example Fraud Rules
        if amount > 5000:
            rule_flag = 1

        if hour < 4:
            rule_flag = 1

        rule_preds.append(rule_flag)

    return np.array(rule_preds)


rule_preds = rule_based_prediction(X_test)

hybrid_predictions = []

for rule,ml in zip(rule_preds,rf_pred):

    if rule == 1:
        hybrid_predictions.append(1)
    else:
        hybrid_predictions.append(ml)

hybrid_predictions = np.array(hybrid_predictions)

hybrid_accuracy = accuracy_score(y_test,hybrid_predictions)*100

print("Hybrid Model Accuracy:",hybrid_accuracy,"%")


# ==========================
# 10 SAVE MODEL
# ==========================

print("\n===== SAVING MODEL =====")

pickle.dump(model,open("fraud_model.pkl","wb"))
pickle.dump(scaler,open("scaler.pkl","wb"))

print("Model Saved Successfully")


# ==========================
# 11 LOAD MODEL
# ==========================

print("\n===== LOADING MODEL =====")

model = pickle.load(open("fraud_model.pkl","rb"))
scaler = pickle.load(open("scaler.pkl","rb"))

print("Model Loaded Successfully")


# ==========================
# 12 PREDICTION SYSTEM
# ==========================

print("\n===== FRAUD DETECTION =====")

amount = float(input("Enter Amount: "))
age = int(input("Enter Customer Age: "))
time = int(input("Enter Transaction Hour (0-23): "))

input_data = np.array([[amount,age,time]])

input_scaled = scaler.transform(input_data)

prediction = model.predict(input_scaled)


if prediction[0] == 1:
    
    print("⚠️ Fraudulent Transaction")
    
else:
    
    print("✅ Genuine Transaction")
    
# ==========================
# 13 BLOCKCHAIN HASHKEy
# ==========================
    
def generate_prediction_hash(amount, age, time, prediction, confidence):
    """
    Generate unique hash for each prediction
    Different hash for genuine vs fraud results
    """
    # Create unique data for hash
    hash_data = {
        'amount': amount,
        'age': age,
        'time': time,
        'prediction': int(prediction),
        'confidence': float(confidence),
        'timestamp': datetime.now().isoformat(),
        'random_nonce': str(np.random.random())  # Ensures uniqueness
    }
    
    # Convert to string and hash
    data_string = json.dumps(hash_data, sort_keys=True)
    hash_object = hashlib.sha256(data_string.encode())
    
    return hash_object.hexdigest()

# Update your prediction section to include hash generation
print("\n===== FRAUD DETECTION WITH BLOCKCHAIN HASH =====")

amount = float(input("Enter Amount: "))
age = int(input("Enter Customer Age: "))
time = int(input("Enter Transaction Hour (0-23): "))

input_data = np.array([[amount, age, time]])
input_scaled = scaler.transform(input_data)

# Get prediction
prediction = model.predict(input_scaled)[0]

# Get confidence score
probabilities = model.predict_proba(input_scaled)[0]
confidence = probabilities[1] * 100  # Confidence in fraud prediction

# Generate unique hash for this prediction
prediction_hash = generate_prediction_hash(amount, age, time, prediction, confidence)

if prediction == 1:
    print("⚠️ Fraudulent Transaction")
    print(f"🔴 Fraud Confidence: {confidence:.2f}%")
else:
    print("✅ Genuine Transaction")
    print(f"🟢 Genuine Confidence: {100-confidence:.2f}%")

# Blockchain information
print("\n===== BLOCKCHAIN STORAGE =====")
print(f"🔑 Unique Hash Key: {prediction_hash}")
print(f"📅 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"📦 Ready to store on Ganache")
print(f"🔗 Contract Address: 0x... (your deployed contract address)")
