from flask import Flask, request, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from flask_session import Session
import redis
import os
from datetime import datetime

app = Flask(__name__)

# Configuration de la base de données
app.config['SQLALCHEMY_DATABASE_URI'] = (
    f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@"
    f"{os.getenv('POSTGRES_HOST')}:{os.getenv('POSTGRES_PORT', 5432)}/"
    f"{os.getenv('POSTGRES_DB')}"
)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_pre_ping': True,
    'pool_recycle': 300,
}

# Configuration de la session Redis
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')
app.config['SESSION_TYPE'] = 'redis'
app.config['SESSION_PERMANENT'] = False
app.config['SESSION_USE_SIGNER'] = True
app.config['SESSION_REDIS'] = redis.Redis(
    host=os.getenv('REDIS_HOST', 'redis'),
    port=int(os.getenv('REDIS_PORT', 6379)),
    decode_responses=True
)

db = SQLAlchemy(app)
Session(app)

# Modèle User
class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }

    def __repr__(self):
        return f'<User {self.username}>'

# Création des tables
with app.app_context():
    db.create_all()

# Routes CRUD

@app.route("/users", methods=["POST"])
def create_user():
    """Créer un nouvel utilisateur"""
    try:
        data = request.get_json()
        
        if not data or 'username' not in data or 'email' not in data:
            return jsonify({"error": "username et email requis"}), 400
        
        # Vérifier si l'utilisateur existe déjà
        if User.query.filter_by(username=data['username']).first():
            return jsonify({"error": "Username déjà utilisé"}), 409
        
        if User.query.filter_by(email=data['email']).first():
            return jsonify({"error": "Email déjà utilisé"}), 409
        
        user = User(username=data["username"], email=data["email"])
        db.session.add(user)
        db.session.commit()
        
        # Mise à jour du cache
        session['last_action'] = f"Created user {user.id}"
        
        return jsonify(user.to_dict()), 201
    
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@app.route("/users", methods=["GET"])
def list_users():
    """Lister tous les utilisateurs"""
    try:
        users = User.query.order_by(User.created_at.desc()).all()
        session['last_action'] = f"Listed {len(users)} users"
        return jsonify([u.to_dict() for u in users]), 200
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/users/<int:id>", methods=["GET"])
def get_user(id):
    """Récupérer un utilisateur par ID"""
    try:
        user = User.query.get_or_404(id)
        session['last_action'] = f"Retrieved user {id}"
        return jsonify(user.to_dict()), 200
    
    except Exception as e:
        return jsonify({"error": "Utilisateur non trouvé"}), 404

@app.route("/users/<int:id>", methods=["PUT"])
def update_user(id):
    """Modifier un utilisateur"""
    try:
        user = User.query.get_or_404(id)
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "Aucune donnée fournie"}), 400
        
        if 'username' in data:
            # Vérifier unicité du nouveau username
            existing = User.query.filter(User.username == data['username'], User.id != id).first()
            if existing:
                return jsonify({"error": "Username déjà utilisé"}), 409
            user.username = data['username']
        
        if 'email' in data:
            # Vérifier unicité du nouvel email
            existing = User.query.filter(User.email == data['email'], User.id != id).first()
            if existing:
                return jsonify({"error": "Email déjà utilisé"}), 409
            user.email = data['email']
        
        db.session.commit()
        session['last_action'] = f"Updated user {id}"
        
        return jsonify(user.to_dict()), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@app.route("/users/<int:id>", methods=["DELETE"])
def delete_user(id):
    """Supprimer un utilisateur"""
    try:
        user = User.query.get_or_404(id)
        username = user.username
        
        db.session.delete(user)
        db.session.commit()
        
        session['last_action'] = f"Deleted user {id}"
        
        return jsonify({
            "message": "Utilisateur supprimé avec succès",
            "username": username
        }), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

# Routes utilitaires

@app.route("/health")
def health():
    """Health check pour Docker"""
    try:
        # Vérifier la connexion à PostgreSQL
        db.session.execute(db.text('SELECT 1'))
        
        # Vérifier la connexion à Redis
        app.config['SESSION_REDIS'].ping()
        
        return jsonify({
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "services": {
                "postgresql": "connected",
                "redis": "connected"
            }
        }), 200
    
    except Exception as e:
        return jsonify({
            "status": "unhealthy",
            "error": str(e)
        }), 503

@app.route("/")
def home():
    """Page d'accueil de l'API"""
    return jsonify({
        "message": "Bienvenue sur l'API de gestion des utilisateurs",
        "version": "1.0.0",
        "endpoints": {
            "POST /users": "Créer un utilisateur",
            "GET /users": "Lister les utilisateurs",
            "GET /users/<id>": "Récupérer un utilisateur",
            "PUT /users/<id>": "Modifier un utilisateur",
            "DELETE /users/<id>": "Supprimer un utilisateur",
            "GET /health": "Vérifier l'état du service"
        }
    }), 200

@app.route("/stats")
def stats():
    """Statistiques de l'application"""
    try:
        user_count = User.query.count()
        last_action = session.get('last_action', 'Aucune action')
        
        return jsonify({
            "total_users": user_count,
            "last_action": last_action,
            "timestamp": datetime.utcnow().isoformat()
        }), 200
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)