import pymysql
from werkzeug.security import generate_password_hash
import os
from dotenv import load_dotenv

# Load your DB Password from .env
load_dotenv()

# Database Configuration
DB_CONFIG = {
    'host': '127.0.0.1',
    'user': 'root',
    'password': os.getenv('DB_PASSWORD'),
    'database': 'railway_management_system',
    'cursorclass': pymysql.cursors.DictCursor
}

def create_admin_account():
    print("--- CONFIGURING ADMIN ACCOUNT ---")
    
    # 1. Define your Admin Credentials here
    admin_email = "admin@gmail.com"
    admin_pass = "admin123"
    admin_user = "ChiefAdmin"

    try:
        # 2. Connect to Database
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # 3. Hash the password (Security Requirement)
        hashed_pw = generate_password_hash(admin_pass)

        # 4. Check if this email already exists
        cursor.execute("SELECT user_id FROM Users WHERE email = %s", (admin_email,))
        user = cursor.fetchone()

        if user:
            print(f"User '{admin_email}' already exists. Updating to Admin...")
            # Update existing user to be Admin
            cursor.execute("""
                UPDATE Users 
                SET is_admin = 1, password_hash = %s 
                WHERE email = %s
            """, (hashed_pw, admin_email))
        else:
            print(f"Creating NEW Admin user '{admin_email}'...")
            # Insert new Admin user
            cursor.execute("""
                INSERT INTO Users (username, email, password_hash, is_admin) 
                VALUES (%s, %s, %s, 1)
            """, (admin_user, admin_email, hashed_pw))

        conn.commit()
        print("✅ SUCCESS: Admin Saved to Database!")
        print(f"   Login Email:    {admin_email}")
        print(f"   Login Password: {admin_pass}")

    except Exception as e:
        print(f"❌ ERROR: {e}")
    finally:
        if 'conn' in locals() and conn.open:
            conn.close()

if __name__ == "__main__":
    create_admin_account()