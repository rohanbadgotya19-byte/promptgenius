from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

def init_models(db):
    """Initialize models with database instance"""
    
    class User(UserMixin, db.Model):
        __tablename__ = 'users'
        
        id = db.Column(db.Integer, primary_key=True)
        username = db.Column(db.String(80), unique=True, nullable=False)
        email = db.Column(db.String(120), unique=True, nullable=False)
        password_hash = db.Column(db.String(256), nullable=False)
        created_at = db.Column(db.DateTime, default=datetime.utcnow)
        
        # Relationship to prompts
        prompts = db.relationship('PromptHistory', backref='user', lazy=True, cascade='all, delete-orphan')
        
        def set_password(self, password):
            """Set password hash"""
            self.password_hash = generate_password_hash(password)
        
        def check_password(self, password):
            """Check if provided password matches hash"""
            return check_password_hash(self.password_hash, password)
        
        def __repr__(self):
            return f'<User {self.username}>'

    class PromptHistory(db.Model):
        __tablename__ = 'prompt_history'
        
        id = db.Column(db.Integer, primary_key=True)
        user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
        original_prompt = db.Column(db.Text, nullable=False)
        enhanced_prompt = db.Column(db.Text, nullable=False)
        tool_used = db.Column(db.String(50), nullable=False)
        created_at = db.Column(db.DateTime, default=datetime.utcnow)
        
        def __repr__(self):
            return f'<PromptHistory {self.id}>'
    
    return User, PromptHistory