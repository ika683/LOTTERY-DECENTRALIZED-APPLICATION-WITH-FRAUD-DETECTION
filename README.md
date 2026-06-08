# Decentralized Lottery + Fraud Detection (Flask + Solidity + Ganache)

This repository contains a **Flask web application** that runs a simple **decentralized-style lottery game** with **fraud detection**. The backend logs key fraud-related events/predictions onto an Ethereum-compatible chain via **Web3.py**, using a **Solidity smart contract** deployed to **Ganache**.

---

## Features (mapped to the codebase)

### Authentication & roles
- User registration and login.
- Role-based access:
  - **player**: spins the wheel, verifies their number.
  - **admin**: declares winners, views fraud alerts, views blockchain-stored prediction records.

### Lottery gameplay
- The system creates a lottery game when **≥ 3 active players** are available.
- Each player:
  - spins the wheel once per game
  - receives a “lottery number”
- Admin:
  - chooses a winner from spun participants
  - declares a `winning_number`
  - completes the game and notifies users by email

### Fraud detection & verification
- Players can verify a claimed lottery number:
  - If the entered number matches the player’s stored number:
    - status is **GENUINE** (winner or non-winner)
  - If it does not match:
    - status is **FRAUDULENT**
    - a fraud alert is stored in SQLite
    - a fraud record is also stored on the blockchain

### Blockchain integration (Ganache)
- Backend connects to Ganache at:
  - `http://127.0.0.1:7545`
- Uses Web3.py with a hardcoded contract address and ABI.
- Solidity contract stores:
  - amount, customerAge, transactionHour, isFraudulent, confidence, timestamp
  - a unique `resultHash`
  - `resultType` string (`"FRAUD"` or `"GENUINE"`)

### Wallet behavior analysis (risk heuristics)
- Additional analysis page estimates a risk score using hardcoded rules (amount/age/time/frequency style heuristics).

---

## Smart contract

**File:** `FraudStorage.sol`

Core functions used by the backend:
- `storePrediction(uint256 _amount, uint256 _customerAge, uint256 _transactionHour, bool _isFraudulent, uint256 _confidence, string _resultHash)`
- `getPredictionsCount()`
- `getPredictionByIndex(uint256 _index)`
- `getStatistics()`

The contract also exposes:
- `verifyHash(string _hash)`
- `getFraudPredictions()` / `getGenuinePredictions()`

---

## Backend architecture

**File:** `main.py`

Key components inside `main.py`:
- Flask app setup
- SQLite database management + schema creation
- Web3/Ganache connection + contract initialization
- Player routes:
  - `/player/dashboard`
  - `/player/spin-wheel`
  - `/player/verify-number`
  - `/player/game-status/<game_id>`
- Admin routes:
  - `/admin/dashboard`
  - `/admin/spin-wheel`
  - `/admin/declare-winner`
  - `/admin/fraud-alerts`
  - `/admin/blockchain-data`
  - `/admin/players`
- Fraud logging to blockchain via:
  - `store_in_blockchain(game_id, lottery_number, amount, winner, is_fraudulent)`

**Database:** `lottery.db` (SQLite)

---

## Fraud model artifacts

The repo includes ML artifacts for fraud detection such as:
- `fraud_model.pkl`
- `scaler.pkl`
- `linear_regression_model.pkl`
- `model_results.csv`
- `financial_data.csv`

And a training script-like file:
- `app.py` (contains data loading/training logic and an older/CLI-like fraud prediction + hashing concept)

> Note: The live Flask app (`main.py`) includes blockchain + lottery + verification logic and uses rule-based heuristics for wallet behavior. If you want the ML model to drive predictions in the web flow, you’ll need to connect the `.pkl` inference into the relevant Flask route(s).

---

## Setup & run

### 1) Prerequisites
- Python 3.x
- Ganache running locally (for Web3 integration)

### 2) Start Ganache
Run Ganache so that it listens on:
- `http://127.0.0.1:7545`

### 3) Deploy the smart contract
Deploy `FraudStorage.sol` to your Ganache instance.

Then ensure the backend contract address in `main.py` matches your deployed address:
- `CONTRACT_ADDRESS = "0x30bFBc798ECf9500E380c498E646f0235C7D9791"`

### 4) Install Python dependencies
Install dependencies required by the Flask app (Flask, web3, numpy/pandas/sklearn, etc.).

### 5) Run the server
Start the Flask application (the repo expects `main.py`):

```bash
python main.py
```

Then open the indicated Flask URL (typically `http://127.0.0.1:5000`).

### 6) Login credentials
On DB initialization, the app creates test users (as coded in `main.py`).
- Players: `player1`, `player2`, `player3`
- Admin: `admin`
- Password: `test123`

---

## Email notifications

`main.py` contains SMTP configuration and sends email notifications to players/admin.

> Important: `main.py` includes an `EMAIL_PASSWORD` value in code. For real usage, move secrets to environment variables.

---

## Security notes (as-is)
- Password hashing is done with SHA-256 (not a password hashing scheme like bcrypt/argon2).
- Flask `secret_key` is hardcoded.
- Email credentials are hardcoded.

---

## Project structure (high level)
- `main.py` - Flask server + DB + Web3 + routes
- `app.py` - data/model training + hashing logic (ML-related)
- `FraudStorage.sol` - Solidity contract storing prediction/fraud records
- `templates/` - HTML templates for player/admin views
- `*.pkl`, `*.csv`, `financial_data.csv`, `model_results.csv` - ML artifacts/data
- `lottery.db`, `users.db` - SQLite DBs

---

## Smart contract / backend compatibility

The ABI in `main.py` is aligned with functions in `FraudStorage.sol` (e.g., `storePrediction`, `getPredictionsCount`, `getPredictionByIndex`, `getStatistics`).

If you change the Solidity contract, regenerate ABI and update the backend accordingly.

