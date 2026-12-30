import os
import psycopg
from psycopg.rows import dict_row

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://tracker:tracker_dev_password@localhost:5432/price_tracker",
)

def get_connection():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)
