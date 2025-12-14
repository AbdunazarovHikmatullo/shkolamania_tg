import sqlite3
import logging
import os

DB_PATH = os.path.join("data", "shkolamania.db")

def init_db():
    """Initialize database with proper permissions."""
    try:
        os.makedirs("data", exist_ok=True)
        conn = sqlite3.connect(DB_PATH, timeout=10)
        conn.execute('PRAGMA journal_mode=WAL')
        cursor = conn.cursor()
        
        # Create Users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                human_id INTEGER UNIQUE,
                name TEXT,
                photo_id TEXT
            )
        ''')
        
        # Create Stories table
        # target_id: The ID of the user the story is ABOUT
        # author_id: The ID of the user who WROTE the story
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_id INTEGER UNIQUE,
                content TEXT,
                author_id INTEGER,
                FOREIGN KEY(target_id) REFERENCES users(human_id)
            )
        ''')
        
        conn.commit()
        conn.close()
        
        # Set proper permissions
        try:
            os.chmod(DB_PATH, 0o666)
            os.chmod("data", 0o755)
        except Exception as e:
            logging.warning(f"Could not set permissions: {e}")
        
        logging.info("Database initialized.")
    except Exception as e:
        logging.error(f"Error initializing database: {e}")
        raise

def add_user(human_id, name, photo_id):
    """Add or update a user."""
    try:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        conn.execute('PRAGMA journal_mode=WAL')
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO users (human_id, name, photo_id)
            VALUES (?, ?, ?)
        ''', (human_id, name, photo_id))
        conn.commit()
        conn.close()
        logging.info(f"User {human_id} ({name}) added/updated.")
    except Exception as e:
        logging.error(f"Error adding user: {e}")
        raise

def get_all_users():
    """Get all registered users."""
    try:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        cursor = conn.cursor()
        cursor.execute('SELECT human_id, name FROM users ORDER BY name')
        users = cursor.fetchall()
        conn.close()
        return users
    except Exception as e:
        logging.error(f"Error getting all users: {e}")
        return []

def get_user(human_id):
    """Get a specific user by ID."""
    try:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        cursor = conn.cursor()
        cursor.execute('SELECT human_id, name, photo_id FROM users WHERE human_id = ?', (human_id,))
        user = cursor.fetchone()
        conn.close()
        return user
    except Exception as e:
        logging.error(f"Error getting user {human_id}: {e}")
        return None

def get_users_with_stories():
    """Get only users who have stories written about them."""
    try:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT DISTINCT u.human_id, u.name 
            FROM users u
            INNER JOIN stories s ON u.human_id = s.target_id
            ORDER BY u.name
        ''')
        users = cursor.fetchall()
        conn.close()
        return users
    except Exception as e:
        logging.error(f"Error getting users with stories: {e}")
        return []

def add_story(target_id, content, author_id):
    """Add or replace a story about a user."""
    try:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        conn.execute('PRAGMA journal_mode=WAL')
        cursor = conn.cursor()
        # Insert or Replace will overwrite the story for this target if it exists
        cursor.execute('''
            INSERT OR REPLACE INTO stories (target_id, content, author_id)
            VALUES (?, ?, ?)
        ''', (target_id, content, author_id))
        conn.commit()
        conn.close()
        logging.info(f"Story for user {target_id} added/updated by {author_id}.")
    except Exception as e:
        logging.error(f"Error adding story: {e}")
        raise

def get_story(target_id):
    """Get the story about a specific user."""
    try:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        cursor = conn.cursor()
        cursor.execute('SELECT content, author_id FROM stories WHERE target_id = ?', (target_id,))
        story = cursor.fetchone()
        conn.close()
        return story
    except Exception as e:
        logging.error(f"Error getting story for {target_id}: {e}")
        return None

def delete_user(human_id):
    """
    Delete a user and all related data:
    - User profile
    - Story about the user (where user is target)
    - All stories written by the user (where user is author)
    """
    try:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        conn.execute('PRAGMA journal_mode=WAL')
        cursor = conn.cursor()
        
        # Delete the story about this user
        cursor.execute('DELETE FROM stories WHERE target_id = ?', (human_id,))
        
        # Delete all stories written by this user
        cursor.execute('DELETE FROM stories WHERE author_id = ?', (human_id,))
        
        # Delete the user profile
        cursor.execute('DELETE FROM users WHERE human_id = ?', (human_id,))
        
        conn.commit()
        logging.info(f"User {human_id} and all related data deleted.")
    except sqlite3.Error as e:
        logging.error(f"Database error while deleting user {human_id}: {e}")
        raise
    finally:
        if conn:
            conn.close()