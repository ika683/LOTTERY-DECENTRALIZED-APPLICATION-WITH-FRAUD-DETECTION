from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, g
import sqlite3
import pickle
import numpy as np
import hashlib
import json
from datetime import datetime
from web3 import Web3
from functools import wraps
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import random
import os
import time

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'
app.config['SESSION_TYPE'] = 'filesystem'

# ==========================
# DATABASE CONNECTION MANAGEMENT
# ==========================
DATABASE = 'lottery.db'

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE, timeout=20, check_same_thread=False)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('PRAGMA synchronous=NORMAL')
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def query_db(query, args=(), one=False):
    try:
        cur = get_db().execute(query, args)
        rv = cur.fetchall()
        cur.close()
        return (rv[0] if rv else None) if one else rv
    except Exception as e:
        print(f"Query error: {e}")
        return None if one else []

def execute_db(query, args=()):
    db = get_db()
    try:
        cur = db.execute(query, args)
        db.commit()
        cur.close()
        return cur.lastrowid
    except Exception as e:
        db.rollback()
        print(f"Execute error: {e}")
        return None

# ==========================
# EMAIL CONFIGURATION
# ==========================
EMAIL_ADDRESS = "developerharry18@gmail.com"
EMAIL_PASSWORD = "byhz hoiw divd spsm"
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

def send_email(to_email, subject, body):
    try:
        msg = MIMEMultipart()
        msg['From'] = EMAIL_ADDRESS
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'html'))
        
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"Email error: {str(e)}")
        return False

# ==========================
# DATABASE SETUP
# ==========================
def init_db():
    if os.path.exists(DATABASE):
        try:
            os.remove(DATABASE)
            print("✅ Deleted old database")
        except:
            pass
    
    conn = sqlite3.connect(DATABASE, timeout=20)
    c = conn.cursor()
    
    c.execute('PRAGMA journal_mode=WAL')
    c.execute('PRAGMA synchronous=NORMAL')
    
    c.execute('''
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            email TEXT NOT NULL,
            role TEXT DEFAULT 'player',
            is_active INTEGER DEFAULT 0,
            session_id TEXT,
            last_activity TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    c.execute('''
        CREATE TABLE active_games (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_id TEXT UNIQUE NOT NULL,
            players TEXT,
            current_players INTEGER DEFAULT 0,
            max_players INTEGER DEFAULT 3,
            status TEXT DEFAULT 'waiting',
            winning_number TEXT,
            prize_amount REAL DEFAULT 1000,
            winner_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    c.execute('''
        CREATE TABLE game_participants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_id TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            lottery_number TEXT,
            spin_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    c.execute('''
        CREATE TABLE lottery_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_id TEXT NOT NULL,
            lottery_number TEXT NOT NULL,
            amount REAL NOT NULL,
            winner_id INTEGER,
            is_fraudulent INTEGER DEFAULT 0,
            transaction_hash TEXT,
            block_number INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (winner_id) REFERENCES users (id)
        )
    ''')
    
    c.execute('''
        CREATE TABLE fraud_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            lottery_number TEXT,
            game_id TEXT,
            alert_type TEXT,
            message TEXT,
            is_read INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # Create test users
    import hashlib
    test_password = hashlib.sha256("test123".encode()).hexdigest()
    
    test_users = [
        ("player1", test_password, "player1@test.com", "player"),
        ("player2", test_password, "player2@test.com", "player"),
        ("player3", test_password, "player3@test.com", "player"),
        ("admin", test_password, "admin@test.com", "admin")
    ]
    
    for username, password, email, role in test_users:
        try:
            c.execute("INSERT INTO users (username, password, email, role) VALUES (?, ?, ?, ?)",
                     (username, password, email, role))
        except:
            pass
    
    conn.commit()
    conn.close()
    print("✅ Database initialized successfully")
    print("📝 Test Users: player1, player2, player3, admin (password: test123)")

init_db()

# ==========================
# BLOCKCHAIN SETUP (GANACHE) - WITH ERROR HANDLING
# ==========================
GANACHE_URL = "http://127.0.0.1:7545"
web3 = Web3(Web3.HTTPProvider(GANACHE_URL))

blockchain_available = False
contract = None
DEFAULT_ACCOUNT = None

if web3.is_connected():
    print("✅ Connected to Ganache")
    print(f"📡 Network ID: {web3.net.version}")
    print(f"👤 Default Account: {web3.eth.accounts[0] if web3.eth.accounts else 'None'}")
    
    if web3.eth.accounts:
        DEFAULT_ACCOUNT = web3.eth.accounts[0]
        
        # Contract ABI for FraudStorage
        CONTRACT_ABI = [
            {
                "inputs": [
                    {"internalType": "uint256", "name": "_amount", "type": "uint256"},
                    {"internalType": "uint256", "name": "_customerAge", "type": "uint256"},
                    {"internalType": "uint256", "name": "_transactionHour", "type": "uint256"},
                    {"internalType": "bool", "name": "_isFraudulent", "type": "bool"},
                    {"internalType": "uint256", "name": "_confidence", "type": "uint256"},
                    {"internalType": "string", "name": "_resultHash", "type": "string"}
                ],
                "name": "storePrediction",
                "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
                "stateMutability": "nonpayable",
                "type": "function"
            },
            {
                "inputs": [],
                "name": "getPredictionsCount",
                "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
                "stateMutability": "view",
                "type": "function"
            },
            {
                "inputs": [{"internalType": "uint256", "name": "_index", "type": "uint256"}],
                "name": "getPredictionByIndex",
                "outputs": [
                    {"internalType": "uint256", "name": "amount", "type": "uint256"},
                    {"internalType": "uint256", "name": "customerAge", "type": "uint256"},
                    {"internalType": "uint256", "name": "transactionHour", "type": "uint256"},
                    {"internalType": "bool", "name": "isFraudulent", "type": "bool"},
                    {"internalType": "uint256", "name": "confidence", "type": "uint256"},
                    {"internalType": "uint256", "name": "timestamp", "type": "uint256"},
                    {"internalType": "string", "name": "resultHash", "type": "string"},
                    {"internalType": "string", "name": "resultType", "type": "string"}
                ],
                "stateMutability": "view",
                "type": "function"
            },
            {
                "inputs": [],
                "name": "getStatistics",
                "outputs": [
                    {"internalType": "uint256", "name": "totalPredictions", "type": "uint256"},
                    {"internalType": "uint256", "name": "totalFraud", "type": "uint256"},
                    {"internalType": "uint256", "name": "totalGenuine", "type": "uint256"},
                    {"internalType": "uint256", "name": "lastTimestamp", "type": "uint256"},
                    {"internalType": "uint256", "name": "averageConfidence", "type": "uint256"}
                ],
                "stateMutability": "view",
                "type": "function"
            }
        ]
        
        CONTRACT_ADDRESS = "0x30bFBc798ECf9500E380c498E646f0235C7D9791"
        
        try:
            # Check if contract exists at the address
            code = web3.eth.get_code(CONTRACT_ADDRESS)
            if code and len(code) > 3:
                contract = web3.eth.contract(address=CONTRACT_ADDRESS, abi=CONTRACT_ABI)
                print("✅ Contract initialized successfully")
                
                # Test the contract
                try:
                    total = contract.functions.getPredictionsCount().call()
                    print(f"📊 Total predictions stored: {total}")
                    blockchain_available = True
                except Exception as e:
                    print(f"⚠️ Contract call failed: {str(e)}")
                    print("⚠️ Contract may not be deployed or ABI mismatch")
                    blockchain_available = False
            else:
                print("❌ No contract found at address: " + CONTRACT_ADDRESS)
                print("⚠️ Please deploy your contract first")
                blockchain_available = False
        except Exception as e:
            print(f"❌ Failed to initialize contract: {str(e)}")
            blockchain_available = False
    else:
        print("❌ No accounts found in Ganache")
        blockchain_available = False
else:
    print("❌ Failed to connect to Ganache")
    print("⚠️ Make sure Ganache is running on " + GANACHE_URL)
    blockchain_available = False

# ==========================
# HELPER FUNCTIONS
# ==========================
def generate_game_id():
    return f"GAME-{datetime.now().strftime('%Y%m%d%H%M%S')}-{random.randint(1000, 9999)}"

def generate_lottery_number():
    return f"{random.randint(100000, 999999)}"

def store_in_blockchain(game_id, lottery_number, amount, winner, is_fraudulent):
    """Store lottery result in blockchain - with proper error handling"""
    if not blockchain_available or not contract or not DEFAULT_ACCOUNT:
        print("⚠️ Blockchain not available - skipping storage")
        return {'success': False, 'error': 'Blockchain not available', 'skipped': True}
    
    try:
        result_hash = hashlib.sha256(f"{game_id}{lottery_number}{amount}{winner}{time.time()}".encode()).hexdigest()
        confidence = 100 if is_fraudulent else 0
        
        # Build transaction
        tx_hash = contract.functions.storePrediction(
            int(amount), 30, datetime.now().hour,
            is_fraudulent, confidence, result_hash
        ).transact({
            'from': DEFAULT_ACCOUNT,
            'gas': 3000000,
            'gasPrice': web3.eth.gas_price
        })
        
        # Wait for receipt
        tx_receipt = web3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
        
        print(f"✅ Transaction stored in block: {tx_receipt['blockNumber']}")
        print(f"🔗 Transaction hash: {tx_hash.hex()}")
        
        return {
            'success': True, 
            'tx_hash': tx_hash.hex(), 
            'block_number': tx_receipt['blockNumber'],
            'result_hash': result_hash
        }
    except Exception as e:
        print(f"❌ Blockchain error: {str(e)}")
        return {'success': False, 'error': str(e), 'skipped': False}

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login first', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'admin':
            flash('Admin access required', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def player_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'player':
            flash('Player access required', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def check_and_create_game():
    """Check if we have 3 active players and create a game"""
    try:
        active_players = query_db("SELECT id, username, email FROM users WHERE role='player' AND is_active=1")
        
        existing_game = query_db("SELECT * FROM active_games WHERE status IN ('ready', 'spinning') ORDER BY created_at DESC LIMIT 1", one=True)
        
        if len(active_players) >= 3 and not existing_game:
            game_id = generate_game_id()
            players_list = json.dumps([p['id'] for p in active_players[:3]])
            
            execute_db("INSERT INTO active_games (game_id, players, current_players, status) VALUES (?, ?, ?, ?)",
                      (game_id, players_list, 3, 'ready'))
            
            print(f"✅ New game created: {game_id}")
            
            for player in active_players[:3]:
                email_body = f"<h2>🎰 Lottery Game Ready!</h2><p>Dear {player['username']},</p><p>A new lottery game is ready! Please go to your dashboard and spin the wheel.</p><p><strong>Game ID:</strong> {game_id}</p>"
                send_email(player['email'], "Lottery Game Ready!", email_body)
    except Exception as e:
        print(f"Error creating game: {e}")

# ==========================
# AUTHENTICATION ROUTES
# ==========================
@app.route('/')
def index():
    if 'user_id' in session:
        if session.get('role') == 'admin':
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('player_dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = hashlib.sha256(request.form['password'].encode()).hexdigest()
        email = request.form['email']
        role = request.form.get('role', 'player')
        
        try:
            execute_db("INSERT INTO users (username, password, email, role) VALUES (?, ?, ?, ?)",
                      (username, password, email, role))
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username already exists!', 'error')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = hashlib.sha256(request.form['password'].encode()).hexdigest()
        
        user = query_db("SELECT id, username, email, role FROM users WHERE username = ? AND password = ?",
                       (username, password), one=True)
        
        if user:
            session_id = request.remote_addr + str(time.time())
            execute_db("UPDATE users SET is_active=1, session_id=?, last_activity=? WHERE id=?",
                      (session_id, datetime.now().isoformat(), user['id']))
            
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['user_email'] = user['email']
            session['role'] = user['role']
            
            flash(f'Welcome {username}!', 'success')
            
            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                check_and_create_game()
                return redirect(url_for('player_dashboard'))
        else:
            flash('Invalid username or password!', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    if 'user_id' in session:
        execute_db("UPDATE users SET is_active=0, session_id=NULL WHERE id=?", (session['user_id'],))
    session.clear()
    flash('You have been logged out', 'info')
    return redirect(url_for('login'))

# ==========================
# PLAYER ROUTES
# ==========================
@app.route('/player/dashboard')
@player_required
def player_dashboard():
    # Get active game
    active_game = query_db("""
        SELECT * FROM active_games 
        WHERE status IN ('ready', 'spinning', 'completed') 
        ORDER BY created_at DESC LIMIT 1
    """, one=True)
    
    game_data = None
    has_spun = False
    player_lottery_number = None
    all_participants = []
    winner_declared = False
    is_winner = False
    
    if active_game:
        game_id = active_game['game_id']
        
        # Check if player already spun
        participant = query_db("""
            SELECT * FROM game_participants 
            WHERE game_id=? AND user_id=?
        """, (game_id, session['user_id']), one=True)
        
        if participant:
            has_spun = True
            player_lottery_number = participant['lottery_number']
        
        # Get all participants with their numbers
        participants = query_db("""
            SELECT u.username, gp.lottery_number, gp.spin_time 
            FROM game_participants gp 
            JOIN users u ON gp.user_id = u.id 
            WHERE gp.game_id=?
        """, (game_id,))
        
        for p in participants:
            all_participants.append({
                'username': p['username'],
                'lottery_number': p['lottery_number'],
                'spin_time': p['spin_time']
            })
        
        # Check if winner is declared
        winner_declared = active_game['winning_number'] is not None
        is_winner = (winner_declared and player_lottery_number == active_game['winning_number'])
        
        game_data = {
            'game_id': game_id,
            'status': active_game['status'],
            'total_players': active_game['current_players'],
            'has_spun': has_spun,
            'lottery_number': player_lottery_number,
            'prize_amount': active_game['prize_amount'],
            'winning_number': active_game['winning_number'],
            'winner_declared': winner_declared,
            'is_winner': is_winner
        }
    
    # Get active players count
    active_players = query_db("SELECT username FROM users WHERE role='player' AND is_active=1")
    active_players_count = len(active_players)
    
    return render_template('player_dashboard.html',
                         username=session['username'],
                         game_data=game_data,
                         active_players_count=active_players_count,
                         active_players=active_players,
                         all_participants=all_participants,
                         blockchain_available=blockchain_available)

@app.route('/player/spin-wheel', methods=['POST'])
@player_required
def spin_wheel():
    data = request.get_json()
    game_id = data.get('game_id')
    
    game = query_db("SELECT * FROM active_games WHERE game_id=?", (game_id,), one=True)
    
    if not game:
        return jsonify({'success': False, 'error': 'Game not found'})
    
    if game['status'] == 'completed':
        return jsonify({'success': False, 'error': 'Game already completed'})
    
    existing = query_db("SELECT * FROM game_participants WHERE game_id=? AND user_id=?", 
                        (game_id, session['user_id']), one=True)
    
    if existing:
        return jsonify({'success': False, 'error': 'You have already spun the wheel!'})
    
    lottery_number = generate_lottery_number()
    
    execute_db("INSERT INTO game_participants (game_id, user_id, lottery_number) VALUES (?, ?, ?)",
              (game_id, session['user_id'], lottery_number))
    
    spun_count = query_db("SELECT COUNT(*) as count FROM game_participants WHERE game_id=?", (game_id,), one=True)['count']
    total_players = game['current_players']
    
    # Don't set to completed - keep it as spinning
    if spun_count >= total_players:
        execute_db("UPDATE active_games SET status='spinning' WHERE game_id=?", (game_id,))
        all_spun = True
    else:
        all_spun = False
    
    return jsonify({
        'success': True,
        'lottery_number': lottery_number,
        'all_spun': all_spun,
        'spun_count': spun_count,
        'total_players': total_players
    })

@app.route('/player/verify-number', methods=['POST'])
@player_required
def verify_number():
    """Allow players to verify if their number is genuine or fraudulent"""
    data = request.get_json()
    game_id = data.get('game_id')
    entered_number = data.get('entered_number')
    
    # Get game info
    game = query_db("SELECT * FROM active_games WHERE game_id=?", (game_id,), one=True)
    
    if not game:
        return jsonify({'success': False, 'error': 'Game not found'})
    
    winning_number = game['winning_number']
    
    if not winning_number:
        return jsonify({'success': False, 'error': 'Winner not declared yet'})
    
    # Get player's actual lottery number from database
    player_participant = query_db("""
        SELECT lottery_number FROM game_participants 
        WHERE game_id=? AND user_id=?
    """, (game_id, session['user_id']), one=True)
    
    if not player_participant:
        return jsonify({'success': False, 'error': 'You are not a participant in this game'})
    
    actual_number = player_participant['lottery_number']
    
    # Check if the entered number matches the actual number
    if entered_number == actual_number:
        # Number matches - check if it's a winner
        if entered_number == winning_number:
            result = {
                'status': 'WINNER',
                'message': f'✅ GENUINE! Your number {entered_number} is the WINNING number!',
                'class': 'winner',
                'is_fraudulent': False
            }
            # Record in lottery results if not already recorded
            existing_result = query_db("""
                SELECT * FROM lottery_results WHERE game_id=? AND winner_id=?
            """, (game_id, session['user_id']), one=True)
            
            if not existing_result:
                execute_db("""
                    UPDATE lottery_results SET winner_id=?, is_fraudulent=0 
                    WHERE game_id=?
                """, (session['user_id'], game_id))
                
                # Send win email
                email_body = f"""
                <h2>🎉 Congratulations! You Won the Lottery! 🎉</h2>
                <p>Dear {session['username']},</p>
                <p>Your lottery number <strong>{entered_number}</strong> matched the winning number <strong>{winning_number}</strong>!</p>
                <p><strong>Prize Amount:</strong> ${game['prize_amount']:,.2f}</p>
                """
                send_email(session['user_email'], "You Won the Lottery!", email_body)
        else:
            result = {
                'status': 'GENUINE',
                'message': f'✅ GENUINE! Your number {entered_number} is valid but not a winner. Winning number was {winning_number}',
                'class': 'genuine',
                'is_fraudulent': False
            }
    else:
        # Fraud detected - entered number doesn't match actual number
        result = {
            'status': 'FRAUDULENT',
            'message': f'⚠️ FRAUD ALERT! You claimed {entered_number} but your actual lottery number is {actual_number}',
            'class': 'fraudulent',
            'is_fraudulent': True,
            'actual_number': actual_number
        }
        
        # Record fraud alert
        fraud_message = f"Attempted fraud: Claimed {entered_number} but actual number is {actual_number}"
        execute_db("""
            INSERT INTO fraud_alerts (user_id, lottery_number, game_id, alert_type, message)
            VALUES (?, ?, ?, ?, ?)
        """, (session['user_id'], entered_number, game_id, 'verification_fraud', fraud_message))
        
        # Send fraud email
        email_body = f"""
        <h2>⚠️ Fraud Alert!</h2>
        <p>Dear {session['username']},</p>
        <p>Fraudulent activity detected on your account!</p>
        <p><strong>Claimed Number:</strong> {entered_number}</p>
        <p><strong>Your Actual Number:</strong> {actual_number}</p>
        <p><strong>Winning Number:</strong> {winning_number}</p>
        <p>This incident has been recorded on the blockchain.</p>
        """
        send_email(session['user_email'], "Fraud Alert - Lottery System", email_body)
        
        # Store in blockchain
        store_in_blockchain(game_id, entered_number, 0, session['username'], True)
    
    return jsonify(result)

@app.route('/player/game-status/<game_id>')
@player_required
def game_status(game_id):
    participants = query_db("""
        SELECT u.username, gp.lottery_number, gp.spin_time 
        FROM game_participants gp 
        JOIN users u ON gp.user_id = u.id 
        WHERE gp.game_id=?
    """, (game_id,))
    
    game = query_db("SELECT * FROM active_games WHERE game_id=?", (game_id,), one=True)
    
    participants_data = []
    for p in participants:
        participants_data.append({
            'username': p['username'],
            'lottery_number': p['lottery_number'],
            'spin_time': p['spin_time']
        })
    
    return jsonify({
        'status': game['status'] if game else 'unknown',
        'winning_number': game['winning_number'] if game else None,
        'participants': participants_data,
        'total_players': game['current_players'] if game else 0
    })

# ==========================
# ADMIN ROUTES
# ==========================
@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    # Get all games including those in progress
    games = query_db("""
        SELECT ag.*, 
               (SELECT COUNT(*) FROM game_participants gp WHERE gp.game_id=ag.game_id) as spun_count
        FROM active_games ag 
        ORDER BY ag.created_at DESC
    """)
    
    # Get active players count
    active_players = query_db("SELECT COUNT(*) as count FROM users WHERE role='player' AND is_active=1", one=True)
    active_players_count = active_players['count'] if active_players else 0
    
    total_players = query_db("SELECT COUNT(*) as count FROM users WHERE role='player'", one=True)['count']
    total_games = query_db("SELECT COUNT(*) as count FROM lottery_results", one=True)['count']
    
    total_payout_result = query_db("SELECT SUM(amount) as total FROM lottery_results", one=True)
    total_payout = total_payout_result['total'] if total_payout_result['total'] else 0
    unread_alerts = query_db("SELECT COUNT(*) as count FROM fraud_alerts WHERE is_read=0", one=True)['count']
    
    games_data = []
    for game in games:
        participants = query_db("""
            SELECT u.username, gp.lottery_number 
            FROM game_participants gp 
            JOIN users u ON gp.user_id = u.id 
            WHERE gp.game_id=?
        """, (game['game_id'],))
        
        games_data.append({
            'game_id': game['game_id'],
            'status': game['status'],
            'created_at': game['created_at'],
            'participants': [{'username': p['username'], 'lottery_number': p['lottery_number']} for p in participants],
            'spun_count': len(participants),
            'total_players': game['current_players'],
            'winning_number': game['winning_number'],
            'prize_amount': game['prize_amount']
        })
    
    return render_template('admin_dashboard.html',
                         active_games=games_data,
                         active_players=active_players_count,
                         total_players=total_players,
                         total_games=total_games,
                         total_payout=total_payout,
                         unread_alerts=unread_alerts,
                         blockchain_available=blockchain_available)

@app.route('/admin/declare-winner', methods=['POST'])
@admin_required
def declare_winner():
    data = request.get_json()
    game_id = data.get('game_id')
    winning_number = data.get('winning_number')
    prize_amount = float(data.get('prize_amount', 1000))
    
    game = query_db("SELECT * FROM active_games WHERE game_id=?", (game_id,), one=True)
    
    if not game:
        return jsonify({'success': False, 'error': 'Game not found'})
    
    if game['winning_number'] is not None:
        return jsonify({'success': False, 'error': 'Winner already declared for this game'})
    
    # Update game with winning number and mark as completed
    execute_db("UPDATE active_games SET winning_number=?, prize_amount=?, status='completed' WHERE game_id=?",
              (winning_number, prize_amount, game_id))
    
    # Store lottery result
    execute_db("INSERT INTO lottery_results (game_id, lottery_number, amount) VALUES (?, ?, ?)",
              (game_id, winning_number, prize_amount))
    
    # Get all participants
    participants = query_db("""
        SELECT u.username, u.email, gp.lottery_number
        FROM game_participants gp 
        JOIN users u ON gp.user_id = u.id 
        WHERE gp.game_id=?
    """, (game_id,))
    
    # Store in blockchain (will handle errors gracefully)
    blockchain_result = store_in_blockchain(game_id, winning_number, prize_amount, "Admin Declared", False)
    
    # Send notifications to all participants
    for participant in participants:
        if participant['lottery_number'] == winning_number:
            subject = "🎉 You Won the Lottery! 🎉"
            body = f"""
            <h2>Congratulations!</h2>
            <p>Dear {participant['username']},</p>
            <p>Your lottery number <strong>{participant['lottery_number']}</strong> matched the winning number <strong>{winning_number}</strong>!</p>
            <p><strong>Prize Amount:</strong> ${prize_amount:,.2f}</p>
            <p>Please contact the admin to claim your prize.</p>
            """
        else:
            subject = "Lottery Result"
            body = f"""
            <h2>Lottery Result</h2>
            <p>Dear {participant['username']},</p>
            <p>The lottery game has been completed.</p>
            <p><strong>Your Number:</strong> {participant['lottery_number']}</p>
            <p><strong>Winning Number:</strong> {winning_number}</p>
            <p><strong>Prize Amount:</strong> ${prize_amount:,.2f}</p>
            <p>Better luck next time!</p>
            """
        send_email(participant['email'], subject, body)
    
    return jsonify({'success': True, 'message': f'Winning number {winning_number} declared!'})

@app.route('/admin/fraud-alerts')
@admin_required
def admin_fraud_alerts():
    execute_db("UPDATE fraud_alerts SET is_read=1 WHERE is_read=0")
    alerts = query_db("""
        SELECT fa.*, u.username, u.email 
        FROM fraud_alerts fa 
        JOIN users u ON fa.user_id = u.id 
        ORDER BY fa.created_at DESC
    """)
    return render_template('fraud_alerts.html', 
                          alerts=alerts, 
                          blockchain_available=blockchain_available)
@app.route('/admin/blockchain-data')
@admin_required
def admin_blockchain_data():
    if not blockchain_available or not contract:
        flash('Blockchain not available. Please check Ganache connection.', 'error')
        return render_template('admin_blockchain.html', 
                              results=[], 
                              blockchain_available=False,
                              total_results=0,
                              total_fraud=0,
                              total_genuine=0,
                              total_amount=0)
    
    try:
        total_count = contract.functions.getPredictionsCount().call()
        stats = contract.functions.getStatistics().call()
        
        recent_results = []
        start_idx = max(0, total_count - 20)
        
        for i in range(start_idx, total_count):
            result = contract.functions.getPredictionByIndex(i).call()
            recent_results.append({
                'index': i,
                'amount': result[0],
                'customer_age': result[1],
                'transaction_hour': result[2],
                'is_fraudulent': result[3],
                'confidence': result[4],
                'timestamp': datetime.fromtimestamp(result[5]).strftime('%Y-%m-%d %H:%M:%S'),
                'result_hash': result[6][:20] + '...' if len(result[6]) > 20 else result[6],
                'result_type': result[7]
            })
        
        return render_template('admin_blockchain.html', 
                              total_results=stats[0],
                              total_fraud=stats[1],
                              total_genuine=stats[2],
                              total_amount=stats[3],
                              results=recent_results[::-1],
                              blockchain_available=True)
    except Exception as e:
        flash(f'Error fetching blockchain data: {str(e)}', 'error')
        return render_template('admin_blockchain.html', 
                              results=[], 
                              blockchain_available=False,
                              total_results=0,
                              total_fraud=0,
                              total_genuine=0,
                              total_amount=0)
@app.route('/admin/players')
@admin_required
def admin_players():
    players = query_db("""
        SELECT id, username, email, 
               CASE WHEN is_active=1 THEN 'Yes' ELSE 'No' END as status, 
               created_at 
        FROM users 
        WHERE role='player' 
        ORDER BY created_at DESC
    """)
    return render_template('admin_players.html', 
                          players=players, 
                          blockchain_available=blockchain_available)

@app.route('/admin/spin-wheel', methods=['POST'])
@admin_required
def admin_spin_wheel():
    """Admin spin wheel to randomly select a winner from existing lottery numbers"""
    data = request.get_json()
    game_id = data.get('game_id')
    
    game = query_db("SELECT * FROM active_games WHERE game_id=?", (game_id,), one=True)
    
    if not game:
        return jsonify({'success': False, 'error': 'Game not found'})
    
    if game['winning_number'] is not None:
        return jsonify({'success': False, 'error': 'Winner already declared for this game'})
    
    # Get all participants with their lottery numbers
    participants = query_db("""
        SELECT u.id, u.username, u.email, gp.lottery_number
        FROM game_participants gp 
        JOIN users u ON gp.user_id = u.id 
        WHERE gp.game_id=?
    """, (game_id,))
    
    if not participants:
        return jsonify({'success': False, 'error': 'No participants found'})
    
    # Filter participants who have spun (have lottery numbers)
    valid_participants = [p for p in participants if p['lottery_number']]
    
    if not valid_participants:
        return jsonify({'success': False, 'error': 'No participants have spun the wheel yet'})
    
    # Randomly select a winner
    winner = random.choice(valid_participants)
    winning_number = winner['lottery_number']
    prize_amount = 200000  # ₹2 lakh rupees default
    
    # Update game with winning number and mark as completed
    execute_db("UPDATE active_games SET winning_number=?, prize_amount=?, status='completed' WHERE game_id=?",
              (winning_number, prize_amount, game_id))
    
    # Store lottery result
    execute_db("INSERT INTO lottery_results (game_id, lottery_number, amount, winner_id) VALUES (?, ?, ?, ?)",
              (game_id, winning_number, prize_amount, winner['id']))
    
    # Store in blockchain (will handle errors gracefully)
    blockchain_result = store_in_blockchain(game_id, winning_number, prize_amount, winner['username'], False)
    
    # Send notifications to all participants
    for participant in participants:
        if participant['lottery_number'] == winning_number:
            subject = "🎉 You Won the Lottery! 🎉"
            body = f"""
            <h2>Congratulations! 🎉</h2>
            <p>Dear {participant['username']},</p>
            <p>Your lottery number <strong>{participant['lottery_number']}</strong> has been selected as the winning number!</p>
            <p><strong>Prize Amount:</strong> ₹{prize_amount:,.2f}</p>
            <p><strong>Game ID:</strong> {game_id}</p>
            <p>Please contact the admin to claim your prize.</p>
            """
        else:
            subject = "Lottery Result"
            body = f"""
            <h2>Lottery Result</h2>
            <p>Dear {participant['username']},</p>
            <p>The lottery game has been completed.</p>
            <p><strong>Your Number:</strong> {participant['lottery_number']}</p>
            <p><strong>Winning Number:</strong> {winning_number}</p>
            <p><strong>Prize Amount:</strong> ₹{prize_amount:,.2f}</p>
            <p><strong>Winner:</strong> {winner['username']}</p>
            <p>Better luck next time!</p>
            """
        send_email(participant['email'], subject, body)
    
    return jsonify({
        'success': True, 
        'message': f'Winner selected! 🎉 {winner["username"]} with number {winning_number} wins ₹{prize_amount:,.2f}!',
        'winner': {
            'username': winner['username'],
            'lottery_number': winning_number,
            'prize_amount': prize_amount
        }
    })
# ==========================
# WALLET BEHAVIOR ANALYSIS
# ==========================
@app.route('/wallet-behavior', methods=['GET', 'POST'])
@login_required
def wallet_behavior():
    if request.method == 'POST':
        amount = float(request.form['amount'])
        age = int(request.form['age'])
        hour = int(request.form['hour'])
        frequency = int(request.form.get('frequency', 1))
        avg_trans = float(request.form.get('avg_transaction', 1000))
        
        analysis = analyze_wallet_behavior(amount, age, hour, frequency, avg_trans)
        
        return render_template('wallet_result.html', analysis=analysis, input_data={'amount': amount, 'age': age, 'hour': hour, 'frequency': frequency, 'avg_transaction': avg_trans})
    
    return render_template('wallet_behavior.html')

def analyze_wallet_behavior(amount, age, hour, transaction_frequency=1, avg_transaction=1000):
    analysis = {'risk_score': 0, 'risk_level': 'Low', 'findings': [], 'recommendations': []}
    
    if amount > 5000:
        analysis['risk_score'] += 30
        analysis['findings'].append("⚠️ Transaction amount is unusually high (>5000)")
    elif amount > 2000:
        analysis['risk_score'] += 10
        analysis['findings'].append("📊 Transaction amount is above average (>2000)")
    
    if hour < 4 or hour > 23:
        analysis['risk_score'] += 25
        analysis['findings'].append("🌙 Unusual transaction time (late night/early morning)")
    elif hour < 8:
        analysis['risk_score'] += 10
        analysis['findings'].append("⏰ Transaction during early morning hours")
    
    if age < 25:
        analysis['risk_score'] += 15
        analysis['findings'].append("👤 Young customer age group (higher risk demographic)")
    elif age > 60:
        analysis['risk_score'] += 5
        analysis['findings'].append("👴 Senior customer age group")
    
    if transaction_frequency > 10:
        analysis['risk_score'] += 20
        analysis['findings'].append("🔄 Unusually high transaction frequency")
    
    if amount > avg_transaction * 3:
        analysis['risk_score'] += 25
        analysis['findings'].append("💰 Amount significantly deviates from average transaction")
    
    if analysis['risk_score'] >= 50:
        analysis['risk_level'] = 'High'
    elif analysis['risk_score'] >= 25:
        analysis['risk_level'] = 'Medium'
    
    if analysis['risk_level'] == 'High':
        analysis['recommendations'].append("🚨 Additional verification required")
    elif analysis['risk_level'] == 'Medium':
        analysis['recommendations'].append("📝 Monitor this account for unusual patterns")
    else:
        analysis['recommendations'].append("✅ No additional verification needed")
    
    return analysis

if __name__ == '__main__':
    app.run(debug=True, port=5000, threaded=False)