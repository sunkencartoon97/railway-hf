import pymysql.cursors
import os
from dotenv import load_dotenv
import random
from datetime import datetime, timedelta

load_dotenv()

# --- CONFIGURATION ---
DB_CONFIG = {
    'host': '127.0.0.1', 'user': 'root', 'password': os.getenv('DB_PASSWORD'),
    'database': 'railway_management_system', 'cursorclass': pymysql.cursors.DictCursor
}

# 1. DEFINITIVE STATION LIST (Coords included)
STATIONS = {
    'DEL': ('Delhi', 28.6139, 77.2090), 'NDLS': ('New Delhi', 28.6429, 77.2191),
    'JAI': ('Jaipur', 26.9124, 75.7873), 'LKO': ('Lucknow', 26.8467, 80.9462),
    'CHD': ('Chandigarh', 30.7333, 76.7794), 'AGR': ('Agra', 27.1767, 78.0081),
    'MUM': ('Mumbai', 19.0760, 72.8777), 'AHM': ('Ahmedabad', 23.0225, 72.5714),
    'SUR': ('Surat', 21.1702, 72.8311), 'PUN': ('Pune', 18.5204, 73.8567),
    'GOA': ('Goa', 15.2993, 74.1240), 'BHO': ('Bhopal', 23.2599, 77.4126),
    'NAG': ('Nagpur', 21.1458, 79.0882), 'JHS': ('Jhansi', 25.4484, 78.5685),
    'KOL': ('Kolkata', 22.5726, 88.3639), 'PAT': ('Patna', 25.5941, 85.1376),
    'BBS': ('Bhubaneswar', 20.2961, 85.8245), 'VIS': ('Visakhapatnam', 17.6868, 83.2185),
    'HYD': ('Hyderabad', 17.3850, 78.4867), 'BAN': ('Bangalore', 12.9716, 77.5946),
    'CHE': ('Chennai', 13.0827, 80.2707), 'COI': ('Coimbatore', 11.0168, 76.9558),
    'TRI': ('Trivandrum', 8.5241, 76.9366), 'BZA': ('Vijayawada', 16.5062, 80.6480)
}

# 2. NETWORK CONNECTIONS (The "Red Lines")
ROUTES_DATA = [
    ('CHD', 'DEL', 250, 4), ('DEL', 'AGR', 200, 3), ('AGR', 'JHS', 220, 4), 
    ('JHS', 'BHO', 300, 5), ('BHO', 'NAG', 390, 6), ('DEL', 'JAI', 280, 5), 
    ('JAI', 'AHM', 600, 9), ('AHM', 'SUR', 260, 4), ('SUR', 'MUM', 260, 4), 
    ('MUM', 'PUN', 150, 3), ('MUM', 'GOA', 590, 10), ('DEL', 'LKO', 500, 7), 
    ('LKO', 'PAT', 530, 8), ('PAT', 'KOL', 470, 8), ('NAG', 'HYD', 500, 8), 
    ('HYD', 'BAN', 570, 9), ('BAN', 'COI', 360, 6), ('COI', 'TRI', 400, 7),
    ('KOL', 'BBS', 440, 7), ('BBS', 'VIS', 440, 7), ('VIS', 'BZA', 350, 6),
    ('BZA', 'CHE', 450, 7), ('CHE', 'BAN', 350, 6), ('AGR', 'LKO', 330, 5), 
    ('NAG', 'BZA', 450, 7), ('HYD', 'VIS', 620, 10), ('PUN', 'HYD', 550, 9), 
    ('GOA', 'BAN', 560, 10)
]

def get_db_connection():
    return pymysql.connect(**DB_CONFIG)

def generate_time(start_h=0, end_h=23):
    h = random.randint(start_h, end_h)
    m = random.choice(['00', '15', '30', '45'])
    return f"{h:02d}:{m}:00" # Return as SQL TIME format

def add_hours(time_str, hours):
    t = datetime.strptime(time_str, "%H:%M:%S")
    t += timedelta(hours=hours)
    return t.strftime("%H:%M:%S")

def create_coaches(cursor, train_num, seat_batch):
    # Add 1 Sleeper (with 16 RAC) and 1 AC Coach per train
    coaches = [('S1', 'Sleeper', 72, 16), ('B1', 'AC3', 64, 8)]
    for c_name, c_class, berths, rac in coaches:
        cursor.execute("INSERT INTO Coaches (train_number, coach_name, coach_class, total_berths, total_rac_seats) VALUES (%s, %s, %s, %s, %s)",
                       (train_num, c_name, c_class, berths, rac))
        coach_id = cursor.lastrowid
        
        # Generate Berths
        for s in range(1, berths + 1):
            b_type = 'Lower' if s % 8 == 1 else 'Middle' if s % 8 == 2 else 'Upper'
            seat_batch.append((coach_id, str(s), b_type))
        
        # Generate RAC Seats (numbered R1, R2...)
        for r in range(1, rac + 1):
            seat_batch.append((coach_id, f"R{r}", 'RAC'))

def seed_full_system():
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        print("--- 1. Wiping Old Data (Foreign Key Checks OFF) ---")
        cursor.execute("SET FOREIGN_KEY_CHECKS=0")
        
        # --- CORRECTED DELETION ORDER ---
        # Delete tables that depend on others first
        print("   Dropping child tables...")
        cursor.execute("DROP TABLE IF EXISTS Tickets")
        cursor.execute("DROP TABLE IF EXISTS Passengers")
        cursor.execute("DROP TABLE IF EXISTS Bookings")
        cursor.execute("DROP TABLE IF EXISTS Seats")
        cursor.execute("DROP TABLE IF EXISTS Coaches")
        cursor.execute("DROP TABLE IF EXISTS Routes")
        
        # Now delete parent tables
        print("   Dropping parent tables...")
        cursor.execute("DROP TABLE IF EXISTS Trains")
        cursor.execute("DROP TABLE IF EXISTS Stations")
        # We leave Users table intact
        
        print("--- 2. Recreating All Tables ---")
        
        # --- CORRECT CREATION ORDER ---
        # Create tables without dependencies first
        print("   Creating Stations...")
        cursor.execute("""
            CREATE TABLE Stations (
                station_code VARCHAR(10) PRIMARY KEY,
                station_name VARCHAR(100) NOT NULL,
                latitude DECIMAL(10, 6),
                longitude DECIMAL(10, 6)
            )
        """)
        
        print("   Creating Routes...")
        cursor.execute("""
            CREATE TABLE Routes (
                route_id INT AUTO_INCREMENT PRIMARY KEY,
                start_station_code VARCHAR(10),
                end_station_code VARCHAR(10),
                distance_km INT NOT NULL,
                departure_time TIME,
                arrival_time TIME,
                FOREIGN KEY (start_station_code) REFERENCES Stations(station_code) ON DELETE CASCADE,
                FOREIGN KEY (end_station_code) REFERENCES Stations(station_code) ON DELETE CASCADE
            )
        """)
        
        print("   Creating Trains...")
        cursor.execute("""
            CREATE TABLE Trains (
                train_number VARCHAR(10) PRIMARY KEY,
                train_name VARCHAR(100) NOT NULL,
                base_fare DECIMAL(10, 2),
                departure_time TIME,
                arrival_time TIME
            )
        """)
        
        print("   Creating Coaches...")
        cursor.execute("""
            CREATE TABLE Coaches (
                coach_id INT AUTO_INCREMENT PRIMARY KEY,
                train_number VARCHAR(10),
                coach_name VARCHAR(10) NOT NULL,
                coach_class VARCHAR(20) NOT NULL,
                total_berths INT NOT NULL,
                total_rac_seats INT DEFAULT 0,
                FOREIGN KEY (train_number) REFERENCES Trains(train_number) ON DELETE CASCADE
            )
        """)
        
        print("   Creating Seats...")
        cursor.execute("CREATE TABLE Seats (seat_id INT AUTO_INCREMENT PRIMARY KEY, coach_id INT, seat_number VARCHAR(10) NOT NULL, berth_type VARCHAR(20) NOT NULL, FOREIGN KEY (coach_id) REFERENCES Coaches(coach_id) ON DELETE CASCADE)")
        
        # Ensure Users table exists
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS Users (
                user_id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) UNIQUE NOT NULL,
                email VARCHAR(100) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                is_admin BOOLEAN DEFAULT 0
            )
        """)
        
        print("   Creating Bookings...")
        cursor.execute("CREATE TABLE Bookings (pnr_number VARCHAR(20) PRIMARY KEY, user_id INT, train_number VARCHAR(10), journey_date DATE NOT NULL, booking_status VARCHAR(20) NOT NULL, total_fare DECIMAL(10, 2), booked_on TIMESTAMP DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (user_id) REFERENCES Users(user_id), FOREIGN KEY (train_number) REFERENCES Trains(train_number) ON DELETE CASCADE)")
        
        print("   Creating Passengers...")
        cursor.execute("CREATE TABLE Passengers (passenger_id INT AUTO_INCREMENT PRIMARY KEY, pnr_number VARCHAR(20), name VARCHAR(100) NOT NULL, age INT NOT NULL, gender VARCHAR(10) NOT NULL, seat_class VARCHAR(20) NOT NULL, FOREIGN KEY (pnr_number) REFERENCES Bookings(pnr_number) ON DELETE CASCADE)")
        
        print("   Creating Tickets...")
        cursor.execute("CREATE TABLE Tickets (ticket_id INT AUTO_INCREMENT PRIMARY KEY, passenger_id INT, seat_id INT, status VARCHAR(10) NOT NULL, seat_class VARCHAR(20) NOT NULL, berth_type VARCHAR(20), seat_number VARCHAR(10), FOREIGN KEY (passenger_id) REFERENCES Passengers(passenger_id) ON DELETE CASCADE, FOREIGN KEY (seat_id) REFERENCES Seats(seat_id))")


        print(f"--- 3. Inserting {len(STATIONS)} Stations ---")
        for code, data in STATIONS.items():
            cursor.execute("INSERT INTO Stations (station_code, station_name, latitude, longitude) VALUES (%s, %s, %s, %s)",
                           (code, data[0], data[1], data[2]))

        print(f"--- 4. Building Route Network ({len(ROUTES_DATA)} Connections) ---")
        for start, end, dist, duration in ROUTES_DATA:
            dep = generate_time(6, 18)
            arr = add_hours(dep, duration)
            cursor.execute("INSERT INTO Routes (start_station_code, end_station_code, distance_km, departure_time, arrival_time) VALUES (%s, %s, %s, %s, %s)",
                           (start, end, dist, dep, arr))
            dep_rev = generate_time(6, 18)
            arr_rev = add_hours(dep_rev, duration)
            cursor.execute("INSERT INTO Routes (start_station_code, end_station_code, distance_km, departure_time, arrival_time) VALUES (%s, %s, %s, %s, %s)",
                           (end, start, dist, dep_rev, arr_rev))

        print("--- 5. Generating 60 Trains ---")
        seat_batch = []
        station_codes = list(STATIONS.keys())
        for i in range(1, 61):
            t_num = f"{12000 + i}"
            start, end = random.sample(station_codes, 2)
            t_name = f"{STATIONS[start][0]} - {STATIONS[end][0]} Express"
            fare = random.randint(500, 2500)
            dep = generate_time()
            arr = generate_time()
            cursor.execute("INSERT INTO Trains VALUES (%s, %s, %s, %s, %s)", (t_num, t_name, fare, dep, arr))
            create_coaches(cursor, t_num, seat_batch)

        print(f"--- 6. Installing {len(seat_batch)} Seats ---")
        chunk_size = 5000
        query = "INSERT INTO Seats (coach_id, seat_number, berth_type) VALUES (%s, %s, %s)"
        for k in range(0, len(seat_batch), chunk_size):
            cursor.executemany(query, seat_batch[k:k+chunk_size])

        cursor.execute("SET FOREIGN_KEY_CHECKS=1")
        conn.commit()
        
        print("\n✅ SYSTEM UPGRADE COMPLETE!")
        print(f"   - {len(STATIONS)} Stations Mapped")
        print(f"   - {len(ROUTES_DATA)*2} Routes Established")
        print("   - 60 Trains Deployed with RAC/Sleeper Coaches")
    
    except Exception as e:
        print(f"❌ DATABASE SETUP FAILED: {e}")
        if conn: conn.rollback()
    
    finally:
        if conn: conn.close()

if __name__ == "__main__":
    seed_full_system()