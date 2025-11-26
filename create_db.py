from db import init_db
from app import app  # pra pegar o app context

with app.app_context():
    init_db()
print("Banco inicializado e tabelas criadas!")
