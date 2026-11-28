from app import app
from models import db, User

with app.app_context():
    User.query.filter_by(username="vinay").delete()
    user = User(username="vinay")
    user.set_password("vinay123")
    db.session.add(user)
    db.session.commit()
    print("User created: vinay / vinay123")