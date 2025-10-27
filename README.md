# Exercice 4 : Stack complète avec Docker Compose


## Objectif du TP

Mettre en place une **application web complète** orchestrée avec **Docker Compose**, comprenant :
- Une **API Flask** en Python
- Une **base de données PostgreSQL**
- Un **cache Redis** pour les sessions
- Un **outil d'administration** Adminer

L'application permet la gestion complète des utilisateurs via des endpoints CRUD.

---

## 1. Architecture du projet

### Structure du dossier

```
fullstack-app/
├── docker-compose.yml
├── .env
└── web/
    ├── app.py
    ├── requirements.txt
    └── Dockerfile
```

### Schéma 

```
[Client HTTP] 
    ↓
[Flask API :5000] ↔ [PostgreSQL :5432]
    ↕
[Redis :6379]
    ↓
[Adminer :8080] → [PostgreSQL]
```

**Rôles des services :**
- **Flask (web)** : API REST exposant les endpoints CRUD
- **PostgreSQL (db)** : Stockage persistant des utilisateurs
- **Redis (cache)** : Gestion des sessions côté serveur
- **Adminer** : Interface web pour administrer PostgreSQL

---
## 2️. Développement de l’API Flask

L’API Flask aura pour rôle :
- de **gérer les utilisateurs** (CRUD),
- de **se connecter à PostgreSQL** via SQLAlchemy,
- et d’utiliser **Redis** comme cache de session.

### a) Installation des dépendances

Dans le dossier `app`, on crée un fichier `requirements.txt` :

```
Flask
Flask-SQLAlchemy
psycopg2-binary
redis
```

---

### b) Code principal (`app.py`)

```python
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
import redis
import os

app = Flask(__name__)

# Configuration base de données
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:postgres@db:5432/users_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Connexion Redis
cache = redis.Redis(host='cache', port=6379)

# Modèle utilisateur
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)

# Routes CRUD
@app.route('/users', methods=['POST'])
def create_user():
    data = request.get_json()
    user = User(name=data['name'], email=data['email'])
    db.session.add(user)
    db.session.commit()
    return jsonify({'message': 'Utilisateur créé !'})

@app.route('/users', methods=['GET'])
def get_users():
    users = User.query.all()
    return jsonify([{'id': u.id, 'name': u.name, 'email': u.email} for u in users])

@app.route('/users/<int:id>', methods=['GET'])
def get_user(id):
    user = User.query.get(id)
    return jsonify({'id': user.id, 'name': user.name, 'email': user.email}) if user else ('Utilisateur introuvable', 404)

@app.route('/users/<int:id>', methods=['PUT'])
def update_user(id):
    data = request.get_json()
    user = User.query.get(id)
    if not user:
        return ('Utilisateur introuvable', 404)
    user.name = data['name']
    user.email = data['email']
    db.session.commit()
    return jsonify({'message': 'Utilisateur modifié !'})

@app.route('/users/<int:id>', methods=['DELETE'])
def delete_user(id):
    user = User.query.get(id)
    if not user:
        return ('Utilisateur introuvable', 404)
    db.session.delete(user)
    db.session.commit()
    return jsonify({'message': 'Utilisateur supprimé !'})

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=5000)
```


## 3. Création du fichier `docker-compose.yml`

```yaml
version: '3.8'

services:
  web:
    build: ./app
    container_name: flask_app
    ports:
      - "5000:5000"
    environment:
      - FLASK_ENV=development
    depends_on:
      - db
      - cache
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:5000/users"]
      interval: 30s
      timeout: 10s
      retries: 5

  db:
    image: postgres:13
    container_name: postgres_db
    restart: always
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: users_db
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 10s
      retries: 5

  cache:
    image: redis:latest
    container_name: redis_cache
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      retries: 5

  adminer:
    image: adminer
    container_name: adminer_ui
    ports:
      - "8080:8080"
    depends_on:
      - db

volumes:
  postgres_data:
```

---

## 4. Volumes persistants pour PostgreSQL
Le volume `postgres_data` permet de **conserver les données** même si le conteneur PostgreSQL est supprimé.  
Cela évite de perdre les utilisateurs déjà enregistrés.

---

## 5. Variables d’environnement
Les variables définies dans la section `environment` (comme `POSTGRES_USER`, `POSTGRES_PASSWORD`) permettent de **configurer le service PostgreSQL** et d’y accéder depuis Flask.

---

## 6. Dépendances entre services
Grâce à `depends_on`, Docker s’assure que **la base de données** et **Redis** soient démarrés avant l’application Flask.

---

## 7. Lancement de la stack complète

Depuis le dossier principal :
```bash
docker-compose up --build
```

L’application sera disponible sur :  
[http://localhost:5000](http://localhost:5000)  
et Adminer sur :  
[http://localhost:8080](http://localhost:8080)

---

## 8. Test de la connectivité

On peut vérifier que :
- Flask peut communiquer avec PostgreSQL (création et lecture d’utilisateurs),
- Redis fonctionne (ping possible),
- Adminer se connecte à la base `users_db`.

---

## 9. Service Adminer
**Adminer** est une interface web légère pour gérer PostgreSQL.  
Elle permet de visualiser les tables, insérer ou supprimer des lignes, etc.

---

## 10. Health Checks
Les `healthcheck` dans le fichier Compose servent à **vérifier la bonne santé** de chaque service.  
Par exemple :
- Flask : teste si `/users` répond.  
- PostgreSQL : exécute `pg_isready`.  
- Redis : exécute `redis-cli ping`.

---

---

## Conclusion

Ce projet montre comment **Docker Compose** peut orchestrer plusieurs services :  
- un **backend Flask**,  
- une **base de données PostgreSQL**,  
- un **cache Redis**,  
- et un outil d’administration **Adminer**.  

Chaque service est isolé dans un conteneur, mais tous communiquent entre eux grâce au réseau Docker.  
Cette approche facilite le déploiement, les tests et la maintenance d’applications **Full Stack modernes**.
