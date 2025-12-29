import pymysql.cursors
import os
from dotenv import load_dotenv
import random
from datetime import time

load_dotenv()

DB_CONFIG = {
    'host': '127.0.0.1', 'user': 'root', 'password': os.getenv('DB_PASSWORD'),
    'database': 'railway_management_system', 'cursorclass': pymysql.cursors.DictCursor
}

# --- 12 FAMOUS TRAINS (MANUAL DATA) ---
MANUAL_TRAINS = [
    ('12951', 'Mumbai Rajdhani', 1850.00, '17:00', '08:30'),
    ('12002', 'Bhopal Shatabdi', 900.00, '06:00', '14:00'),
    ('22436', 'Vande Bharat Exp', 1300.00, '15:00', '23:00'),
    ('12260', 'Duronto Express', 1500.00, '11:00', '06:00'),
    ('12627', 'Karnataka Express', 750.00, '06:00', '18:00'),
    ('12424', 'Dibrugarh Rajdhani', 2100.00, '16:00', '20:00'),
    ('12138', 'Punjab Mail', 600.00, '05:00', '21:30'),
    ('12860', 'Gitanjali Express', 680.00, '06:00', '20:30'),
    ('12054', 'Jan Shatabdi', 450.00, '14:30', '21:00'),
    ('12616', 'Grand Trunk Exp', 820.00, '18:40', '03:30'),
    ('12302', 'Kolkata Rajdhani', 1950.00, '16:50', '09:55'),
    ('12214', 'Yesvantpur AC Exp', 1100.00, '23:30', '07:45')
]

def get_db_connection():
    return pymysql.connect(**DB_CONFIG)

def generate_random_time():
    """Generates a random string time like '08:45'"""
    h = random.randint(0, 23)
    m = random.choice(['00', '15', '30', '45'])
    return f"{h:02d}:{m}"

def create_coaches(cursor, train_num, seat_batch):
    # Add 1 Sleeper and 1 AC Coach per train
    coaches = [('S1', 'Sleeper', 72), ('B1', 'AC3', 64)]
    for c_name, c_class, berths in coaches:
        cursor.execute("INSERT INTO Coaches (train_number, coach_name, coach_class, total_berths) VALUES (%s, %s, %s, %s)",
                       (train_num, c_name, c_class, berths))
        coach_id = cursor.lastrowid
        for s in range(1, berths + 1):
            b_type = 'Window'
            if c_class == 'Sleeper':
                if s%8==1: b_type='Lower'
                elif s%8==2: b_type='Middle'
                elif s%8==3: b_type='Upper'
                elif s%8==7: b_type='Side Lower'
            seat_batch.append((coach_id, str(s), b_type))

def seed_data():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    print("--- 1. Resetting Database ---")
    # CRITICAL FIX: Turn OFF checks and KEEP them off until tables are recreated
    cursor.execute("SET FOREIGN_KEY_CHECKS=0")
    
    cursor.execute("TRUNCATE TABLE Tickets")
    cursor.execute("TRUNCATE TABLE Seats")
    cursor.execute("TRUNCATE TABLE Coaches")
    # We can now safely drop the table because FK checks are ignored
    cursor.execute("DROP TABLE IF EXISTS Trains") 

    # Create the NEW Trains table with time columns
    cursor.execute("""
        CREATE TABLE Trains (
            train_number VARCHAR(10) PRIMARY KEY,
            train_name VARCHAR(100) NOT NULL,
            base_fare DECIMAL(10, 2),
            departure_time VARCHAR(10),
            arrival_time VARCHAR(10)
        )
    """)

    print("--- 2. Inserting 12 Manual Trains ---")
    seat_batch = []
    
    for t in MANUAL_TRAINS:
        cursor.execute("INSERT INTO Trains VALUES (%s, %s, %s, %s, %s)", t)
        create_coaches(cursor, t[0], seat_batch)

    print("--- 3. Generating 48 Random Trains ---")
    for i in range(1, 49):
        t_num = f"{14000+i}"
        t_name = f"Superfast Express {i}"
        fare = random.randint(400, 1200)
        dep = generate_random_time()
        arr = generate_random_time()
        
        cursor.execute("INSERT INTO Trains VALUES (%s, %s, %s, %s, %s)", 
                       (t_num, t_name, fare, dep, arr))
        create_coaches(cursor, t_num, seat_batch)

    print(f"--- 4. Inserting {len(seat_batch)} Seats ---")
    query = "INSERT INTO Seats (coach_id, seat_number, berth_type) VALUES (%s, %s, %s)"
    chunk_size = 5000
    for k in range(0, len(seat_batch), chunk_size):
        cursor.executemany(query, seat_batch[k:k+chunk_size])

    # CRITICAL FIX: Now we can turn checks back on
    cursor.execute("SET FOREIGN_KEY_CHECKS=1")
    
    conn.commit()
    conn.close()
    print("SUCCESS: 60 Trains with Unique Times Created!")

if __name__ == "__main__":
    seed_data()