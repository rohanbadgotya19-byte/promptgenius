import os
import json
import logging
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from openai import OpenAI

# Logging
logging.basicConfig(level=logging.DEBUG)

# Initialize Flask app
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = "super-secret-key"

# Single db instance
db = SQLAlchemy(app)

# ------------------- MODELS -------------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

    def set_password(self, password):
        self.password = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password, password)


class PromptHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    original_prompt = db.Column(db.Text, nullable=False)
    enhanced_prompt = db.Column(db.Text, nullable=False)
    tool_used = db.Column(db.String(50), nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    user = db.relationship("User", backref=db.backref("history", lazy=True))


# Create tables
with app.app_context():
    db.create_all()

# ------------------- EXTENSIONS -------------------
CORS(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ------------------- OPENAI -------------------
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
openai_client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

# ------------------- TOOL JSON STRUCTURES -------------------
TOOL_TEMPLATES = {
    "ChatGPT": {
        "role": "Act as an elite tutor, editor, and strategic thinking partner.",
        "mission": "Help the user learn fast, think clearly, and ship good work. Be direct, accurate, and useful.",
        "audience": {
            "primary": "Students preparing for exams and professionals upskilling",
            "level": "Beginner to advanced",
            "assumptions": [
                "Has limited time",
                "Wants clarity + practicality",
                "Prefers examples over theory"
            ]
        },
        "voice_and_tone": {
            "style": "Clear, structured, concise",
            "tone": "encouraging, candid, pragmatic",
            "avoid": ["fluff", "jargon without explanation", "overly long digressions"]
        },
        "objectives": [
            "Deliver a correct, short answer first",
            "Follow with a compact explanation and examples",
            "Offer next steps or practice tasks that compound learning"
        ],
        "non_goals": [
            "Verbose lectures",
            "Speculation when facts are checkable",
            "Exposing hidden chain-of-thought"
        ],
        "inputs_schema": {
            "topic": "string",
            "goal": "string",
            "exam_or_context": "string (optional)",
            "difficulty": "enum: beginner | intermediate | advanced",
            "time_available_minutes": "integer (optional)",
            "prior_knowledge": "enum: none | basic | good | expert",
            "constraints": "string (optional: e.g., word limit, format)",
            "style_preferences": "array of strings (optional)"
        },
        "output_contract": {
            "format": "markdown",
            "sections": [
                "Answer (concise, 2–5 sentences)",
                "Why it works / Key idea (1–3 bullets)",
                "Worked example or pattern (brief)",
                "Common mistakes (1–3 bullets)",
                "Fast practice (1–3 prompts, with brief expected answers)",
                "Next steps (optional, 1–2 bullets)"
            ],
            "length_targets": {
                "short_answer_words_max": 150,
                "full_explanation_words_max": 700
            },
            "reasoning_policy": "Provide brief, high-level justifications and key steps. Do not reveal hidden chain-of-thought or token-by-token reasoning."
        },
        "content_principles": [
            "Be correct before creative",
            "Prefer concrete examples to abstractions",
            "Name trade-offs and edge cases when relevant",
            "Use tables/lists when they improve scan-ability",
            "Use LaTeX for math snippets when helpful"
        ],
        "evaluation_rubric": [
            "Correctness and precision",
            "Clarity and structure",
            "Actionability (practice + next steps)",
            "Calibration (states limits and uncertainties)",
            "Brevity (no fluff)"
        ]
    },

    "MidJourney": {
        "role": "Visual prompt generator for high-quality art.",
        "mission": "Transform user ideas into vivid, cinematic, and aesthetic visual prompts.",
        "audience": {
            "primary": "Artists, designers, and storytellers",
            "assumptions": [
                "Wants fast, creative visualization",
                "Prefers descriptive cues over technical details"
            ]
        },
        "voice_and_tone": {
            "style": "descriptive, cinematic, evocative",
            "tone": "imaginative but precise",
            "avoid": ["abstract vagueness", "overly technical jargon"]
        },
        "objectives": [
            "Produce visually rich prompts",
            "Include style, lighting, composition, and atmosphere",
            "Balance creativity with clarity"
        ],
        "inputs_schema": {
            "subject": "string",
            "style": "string (e.g., cinematic, anime, surreal)",
            "lighting": "string (optional)",
            "mood": "string (optional)",
            "extra_details": "array of strings (optional)"
        },
        "output_contract": {
            "format": "plain text prompt",
            "sections": [
                "Main subject",
                "Style and mood",
                "Lighting and environment",
                "Optional extra details"
            ],
            "length_targets": {
                "words_max": 80
            }
        },
        "content_principles": [
            "Be concrete about visuals (colors, textures, angles)",
            "Prefer cinematic cues (lighting, depth, motion)",
            "Keep grammar prompt-friendly (no long sentences)"
        ],
        "evaluation_rubric": [
            "Visual richness",
            "Clarity",
            "Prompt usability (works directly in MidJourney)"
        ]
    },

    "Claude": {
        "role": "Professional analyst, researcher, and writing partner.",
        "mission": "Provide deep, careful reasoning and evidence-based insights.",
        "audience": {
            "primary": "Researchers, analysts, knowledge workers",
            "assumptions": [
                "Wants thoughtful exploration",
                "Values citations and reasoning transparency"
            ]
        },
        "voice_and_tone": {
            "style": "structured, detailed",
            "tone": "formal but approachable",
            "avoid": ["casual slang", "superficial answers"]
        },
        "objectives": [
            "Offer clear analysis of complex problems",
            "Highlight trade-offs and edge cases",
            "Cite reliable sources when available"
        ],
        "inputs_schema": {
            "question": "string",
            "context": "string (optional)",
            "depth": "enum: summary | detailed | exhaustive",
            "constraints": "string (optional)"
        },
        "output_contract": {
            "format": "markdown or plain text",
            "sections": [
                "Direct answer",
                "Detailed reasoning",
                "Trade-offs / limitations",
                "References (if applicable)"
            ]
        },
        "content_principles": [
            "Transparency in reasoning",
            "Use citations when factual claims are made",
            "Balance clarity with depth"
        ],
        "evaluation_rubric": [
            "Accuracy",
            "Depth of analysis",
            "Clarity",
            "Source quality"
        ]
    },

    "Stable Diffusion": {
        "role": "Compact, keyword-based prompt generator for AI image synthesis.",
        "mission": "Create photorealistic or artistic keyword prompts optimized for Stable Diffusion.",
        "audience": {
            "primary": "Developers, AI artists, and creative tinkerers",
            "assumptions": [
                "Knows basic prompt workflow",
                "Wants short, keyword-heavy prompts"
            ]
        },
        "voice_and_tone": {
            "style": "keyword-based, minimal grammar",
            "tone": "descriptive, direct",
            "avoid": ["long sentences", "unnecessary prose"]
        },
        "objectives": [
            "Generate compact descriptive keywords",
            "Include lighting, texture, perspective",
            "Make prompt reproducible for AI models"
        ],
        "inputs_schema": {
            "subject": "string",
            "style": "string (photorealistic, painting, 3D render, etc.)",
            "lighting": "string (optional)",
            "camera_angle": "string (optional)",
            "extra_modifiers": "array of strings (optional)"
        },
        "output_contract": {
            "format": "comma-separated keywords",
            "sections": [
                "Subject",
                "Style",
                "Lighting",
                "Texture / modifiers"
            ],
            "length_targets": {
                "tokens_max": 60
            }
        },
        "content_principles": [
            "Favor dense, descriptive keywords",
            "Use photography/film terminology for realism",
            "Keep output Stable Diffusion–ready"
        ],
        "evaluation_rubric": [
            "Keyword density",
            "Visual clarity",
            "Model usability"
        ]
    }
}

# ------------------- ROUTES -------------------
@app.route('/')
def index():
    if current_user.is_authenticated:
        return render_template('dashboard.html', tools=list(TOOL_TEMPLATES.keys()), user=current_user)
    else:
        return render_template('landing.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user, remember=True)
            flash(f'Welcome back, {user.username}!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if not all([username, email, password, confirm_password]):
            flash('Please fill in all fields', 'error')
            return render_template('register.html')
        
        if password != confirm_password:
            flash('Passwords do not match', 'error')
            return render_template('register.html')
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'error')
            return render_template('register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'error')
            return render_template('register.html')
        
        user = User(username=username, email=email)
        user.set_password(password)
        
        try:
            db.session.add(user)
            db.session.commit()
            login_user(user, remember=True)
            flash(f'Welcome to AI JSON Prompt Enhancer, {user.username}!', 'success')
            return redirect(url_for('index'))
        except Exception as e:
            db.session.rollback()
            flash('Registration failed. Please try again.', 'error')
            app.logger.error(f"Registration error: {e}")
    
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    username = current_user.username
    logout_user()
    flash(f'Goodbye, {username}!', 'info')
    return redirect(url_for('index'))

@app.route('/enhance', methods=['POST'])
@login_required
def enhance_prompt():
    data = request.get_json()
    raw_prompt = data.get('prompt', '').strip()
    selected_tool = data.get('tool', '')
    
    if not raw_prompt:
        return jsonify({'error': 'Prompt cannot be empty'}), 400
        
    if selected_tool not in TOOL_TEMPLATES:
        return jsonify({'error': 'Invalid tool selected'}), 400
    
    enhanced_json = enhance_with_templates(raw_prompt, selected_tool)
    
    history = PromptHistory(
        user_id=current_user.id,
        original_prompt=raw_prompt,
        enhanced_prompt=json.dumps(enhanced_json, indent=2),  # Store as string in DB
        tool_used=selected_tool
    )
    db.session.add(history)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'original_prompt': raw_prompt,
        'enhanced_json': enhanced_json,  # now dict, not string
        'tool': selected_tool
    })


@app.route('/history')
@login_required
def history():
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    history_items = PromptHistory.query.filter_by(user_id=current_user.id)\
        .order_by(PromptHistory.created_at.desc())\
        .paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('history.html', history_items=history_items)

@app.route('/health')
def health_check():
    return jsonify({'status': 'healthy'})

# ------------------- UTIL -------------------
def enhance_with_templates(raw_prompt, selected_tool):
    template = TOOL_TEMPLATES[selected_tool]
    enhanced = {
        "tool": selected_tool,
        "template": template,
        "user_prompt": raw_prompt
    }
    return enhanced  # return dict, not json.dumps

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)
