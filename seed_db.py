import sqlite3
from werkzeug.security import generate_password_hash

DATABASE = 'the-barber-cut.db'

def seed_database():
    db = sqlite3.connect(DATABASE)
    cursor = db.cursor()
    
    # Add services
    services = [
        ('Corte', 50.00),
        ('Tintura', 80.00),
        ('Barba e Bigode', 40.00),
        ('Barba + Corte', 85.00),
    ]
    
    for name, price in services:
        cursor.execute('INSERT OR IGNORE INTO services (name, price) VALUES (?, ?)', (name, price))
    
    # Add professionals
    professionals = [
        ('Edi Guizzo', 'Corte, Tintura'),
        ('Mark Zarqueteño', 'Corte, Barba'),
        ('Edi Toytui', 'Tintura, Barba'),
    ]
    
    for name, specialty in professionals:
        cursor.execute('INSERT OR IGNORE INTO professionals (name, specialty) VALUES (?, ?)', (name, specialty))
    
    db.commit()
    db.close()
    print("Database seeded successfully!")

if __name__ == '__main__':
    seed_database()
