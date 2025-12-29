import pymysql
from dbutils.pooled_db import PooledDB
import os
from dotenv import load_dotenv

load_dotenv()

DB_HOST = '127.0.0.1'
DB_USER = 'root'
DB_PASSWORD = os.getenv('DB_PASSWORD')
DB_NAME = 'railway_management_system'

pool = PooledDB(
    creator=pymysql,
    mincached=2,
    maxcached=5,
    maxconnections=20,
    blocking=True, 
    host=DB_HOST,
    user=DB_USER,
    password=DB_PASSWORD,
    database=DB_NAME,
    cursorclass=pymysql.cursors.DictCursor,
    autocommit=True
)

def get_db_connection():
    return pool.connection()