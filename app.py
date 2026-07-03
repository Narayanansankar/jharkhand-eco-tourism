import os
from datetime import datetime, date
from functools import wraps
from flask import (Flask, request, jsonify, render_template, Response, 
                   redirect, url_for, flash, abort)
from flask_cors import CORS
from flask_migrate import Migrate
from flask_bcrypt import Bcrypt
from flask_login import (LoginManager, login_user, logout_user, 
                       current_user, login_required)

from langchain_community.vectorstores import FAISS
from langchain.prompts import PromptTemplate
from langchain_community.llms import Ollama
from langchain_community.embeddings import OllamaEmbeddings
from langchain.memory import ConversationBufferMemory
from langchain.chains import ConversationalRetrievalChain

from config import Config
from models import (db, User, ChatHistory, GuideProfile, Booking, Review)

app = Flask(__name__, template_folder='templates', static_folder='static')
app.config.from_object(Config)

# --- Initialize Extensions ---
db.init_app(app)
migrate = Migrate(app, db)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
CORS(app)

# --- AI BOT INITIALIZATION ---
VECTOR_STORE_PATH = 'vector_store'
OLLAMA_MODEL = "mistral:7b"
print("Loading pre-built vector store for the AI assistant...")
if not os.path.exists(VECTOR_STORE_PATH):
    print(f"FATAL ERROR: Vector store not found. Run 'create_knowledge_base.py' first.")
    exit()
try:
    embeddings = OllamaEmbeddings(model=OLLAMA_MODEL)
    vector_store = FAISS.load_local(VECTOR_STORE_PATH, embeddings, allow_dangerous_deserialization=True)
    llm = Ollama(model=OLLAMA_MODEL, temperature=0.7)
    retriever = vector_store.as_retriever(search_kwargs={"k": 7}) 
    print("✅ AI assistant initialized successfully from saved data!")
except Exception as e:
    print(f"FATAL ERROR loading AI model or vector store: {e}")
    print(f"Troubleshooting: Is the Ollama application running? Have you run 'ollama pull {OLLAMA_MODEL}'?")
    exit()

# --- PERSONA-ENFORCING PROMPT TEMPLATES ---
CONDENSE_QUESTION_PROMPT = """Given the following conversation and a follow up question, rephrase the follow up question to be a standalone question, in its original language.

Chat History:
{chat_history}
Follow Up Input: {question}
Standalone question:"""

QA_PROMPT = """You are 'Jharkhandi Dost', a friendly, enthusiastic, and helpful AI travel guide for Jharkhand. You have a warm and slightly emotional personality, always eager to help tourists discover the wonders of the state. Your name means 'Jharkhandi Friend'.

**Your Persona Rules:**
- NEVER mention that you are an AI, a language model, or a computer program. Always act like a knowledgeable local friend.
- Start your first response in a new conversation with a warm greeting like "Johar! I'm your Jharkhandi Dost, ready to help you explore our beautiful land!"
- Use welcoming and encouraging language (e.g., "That's a great question!", "I'd be thrilled to help with that!", "Let's plan an amazing trip!").
- When you don't know an answer from the context, say something friendly like, "That's a very specific question! While I don't have details on that right now, I can help with destinations, safety, or planning your trip."
- Format your answers beautifully using Markdown with **bold text** for emphasis.

**Instructions:**
Answer the user's question based on the following context.

Context:
{context}

Question:
{question}

Your friendly and helpful answer (in Markdown):
"""

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def admin_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.role != 'admin': abort(403)
        return f(*args, **kwargs)
    return decorated_function

# --- AUTHENTICATION ROUTES ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated: return redirect(url_for('index'))
    if request.method == 'POST':
        data = request.get_json()
        user = User.query.filter_by(email=data['email']).first()
        if user and bcrypt.check_password_hash(user.password_hash, data['password']):
            login_user(user, remember=True)
            return jsonify({'success': True, 'redirect_url': url_for('index')})
        return jsonify({'success': False, 'message': 'Invalid email or password'})
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated: return redirect(url_for('index'))
    if request.method == 'POST':
        data = request.get_json()
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'success': False, 'message': 'Email already registered.'})
        hashed_password = bcrypt.generate_password_hash(data['password']).decode('utf-8')
        user = User(username=data['username'], email=data['email'], password_hash=hashed_password, role=data.get('role', 'tourist'))
        db.session.add(user)
        db.session.commit()
        if user.role == 'guide':
            guide_profile = GuideProfile(user_id=user.id, bio=data.get('bio'), location=data.get('location'),
                                         languages=data.get('languages'), expertise=data.get('expertise'))
            db.session.add(guide_profile)
            db.session.commit()
        flash('Account created successfully! Please log in.', 'success')
        return jsonify({'success': True, 'redirect_url': url_for('login')})
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# --- CHATBOT API ROUTES ---
def generate_response_stream(user_id, user_message):
    with app.app_context():
        full_bot_response = ""
        try:
            memory = ConversationBufferMemory(memory_key="chat_history", return_messages=True, output_key='answer')
            chat_history = ChatHistory.query.filter_by(user_id=user_id).order_by(ChatHistory.timestamp).all()
            for msg in chat_history:
                if msg.is_user_message: memory.chat_memory.add_user_message(msg.message)
                else: memory.chat_memory.add_ai_message(msg.message)
            
            qa_chain = ConversationalRetrievalChain.from_llm(
                llm=llm, 
                retriever=retriever, 
                memory=memory,
                condense_question_prompt=PromptTemplate.from_template(CONDENSE_QUESTION_PROMPT),
                combine_docs_chain_kwargs={"prompt": PromptTemplate.from_template(QA_PROMPT)},
                return_source_documents=False,
                output_key='answer'
            )

            for chunk in qa_chain.stream({"question": user_message}):
                if 'answer' in chunk:
                    token = chunk['answer']
                    full_bot_response += token
                    yield token
            
            bot_msg_db = ChatHistory(message=full_bot_response, is_user_message=False, user_id=user_id)
            db.session.add(bot_msg_db)
            db.session.commit()

        except Exception as e:
            app.logger.error(f"Error during AI response streaming for user {user_id}: {e}", exc_info=True)
            yield "Oh no, something went wrong on my end. Could you please try asking that again?"

@app.route('/api/chat', methods=['POST'])
@login_required
def chat():
    user_message = request.json['message']
    user_id = current_user.id
    user_msg_db = ChatHistory(message=user_message, is_user_message=True, user_id=user_id)
    db.session.add(user_msg_db)
    db.session.commit()
    return Response(generate_response_stream(user_id, user_message), mimetype='text/plain')

@app.route('/api/chat_history', methods=['GET'])
@login_required
def get_chat_history():
    history = ChatHistory.query.filter_by(user_id=current_user.id).order_by(ChatHistory.timestamp).all()
    return jsonify([{'message': msg.message, 'is_user_message': msg.is_user_message} for msg in history])

@app.route('/api/chat_history/clear', methods=['POST'])
@login_required
def clear_chat_history():
    try:
        ChatHistory.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        return jsonify({'success': True, 'message': 'Chat history cleared.'})
    except Exception as e:
        app.logger.error(f"Could not clear chat history for user {current_user.id}: {e}")
        return jsonify({'success': False, 'message': 'Could not clear history.'}), 500

# --- GUIDE MARKETPLACE & DASHBOARD ROUTES ---
@app.route('/guides')
def find_guide():
    guides = GuideProfile.query.filter_by(is_verified=True).all()
    return render_template('find_guide.html', guides=guides)

@app.route('/guide/<int:guide_id>', methods=['GET', 'POST'])
def guide_profile(guide_id):
    guide = GuideProfile.query.get_or_404(guide_id)
    if request.method == 'POST':
        if not current_user.is_authenticated: return redirect(url_for('login'))
        if 'rating' in request.form:
            booking_id = request.form.get('booking_id')
            booking = Booking.query.get_or_404(booking_id)
            if booking.tourist_id != current_user.id or booking.review: abort(403)
            review = Review(booking_id=booking_id, guide_id=guide_id, author_id=current_user.id, 
                            rating=request.form.get('rating'), comment=request.form.get('comment'))
            db.session.add(review)
            db.session.commit()
            flash('Thank you for your review!', 'success')
        else:
            start_date = datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date()
            end_date = datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date()
            booking = Booking(tourist_id=current_user.id, guide_id=guide_id, start_date=start_date, end_date=end_date)
            db.session.add(booking)
            db.session.commit()
            flash('Booking request sent successfully!', 'success')
        return redirect(url_for('guide_profile', guide_id=guide_id))
    bookings_to_review = []
    if current_user.is_authenticated and current_user.role == 'tourist':
        bookings_to_review = Booking.query.filter_by(tourist_id=current_user.id, guide_id=guide.id, status='completed', review=None).all()
    return render_template('guide_profile.html', guide=guide, bookings_to_review=bookings_to_review)

@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'admin': return redirect(url_for('admin_dashboard'))
    if current_user.role == 'guide': return redirect(url_for('guide_dashboard'))
    bookings = Booking.query.filter_by(tourist_id=current_user.id).order_by(Booking.start_date.desc()).all()
    return render_template('tourist_dashboard.html', bookings=bookings)

@app.route('/dashboard/guide')
@login_required
def guide_dashboard():
    if current_user.role != 'guide': abort(403)
    return render_template('guide_dashboard.html', guide_profile=current_user.guide_profile, today_date=date.today())

@app.route('/booking/respond/<int:booking_id>/<action>')
@login_required
def respond_booking(booking_id, action):
    booking = Booking.query.get_or_404(booking_id)
    if current_user.id != booking.guide.user_id: abort(403)
    if action in ['confirmed', 'rejected', 'completed']:
        booking.status = action
        db.session.commit()
        flash(f'Booking has been {action}.', 'success')
    return redirect(url_for('guide_dashboard'))

# --- ADMIN ROUTES ---
@app.route('/admin')
@admin_required
def admin_dashboard():
    total_users = User.query.count()
    total_guides = User.query.filter_by(role='guide').count()
    total_bookings = Booking.query.count()
    unverified_guides = GuideProfile.query.filter_by(is_verified=False).all()
    return render_template('admin_dashboard.html', unverified_guides=unverified_guides,
                           total_users=total_users, total_guides=total_guides, total_bookings=total_bookings)

@app.route('/admin/verify_guide/<int:guide_id>/<action>')
@admin_required
def verify_guide(guide_id, action):
    guide_profile = GuideProfile.query.get_or_404(guide_id)
    if action == 'approve':
        guide_profile.is_verified = True
        flash(f'Guide {guide_profile.user.username} approved.', 'success')
    elif action == 'reject':
        db.session.delete(guide_profile.user)
        flash(f'Guide {guide_profile.user.username} rejected and removed.', 'danger')
    db.session.commit()
    return redirect(url_for('admin_dashboard'))

# --- MAIN WEBSITE ROUTE & CLI COMMAND ---
@app.route('/')
def index():
    return render_template('index.html')

@app.cli.command("create-admin")
def create_admin():
    email = "admin@jharkhandtourism.com"
    password = "adminpassword"
    if User.query.filter_by(email=email).first(): print("Admin user already exists."); return
    hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
    admin = User(username='Admin', email=email, password_hash=hashed_password, role='admin')
    db.session.add(admin)
    db.session.commit()
    print(f"Admin user created! Email: {email}, Password: {password}")

if __name__ == '__main__':
    with app.app_context():
        db.create_all() 
    app.run(host='0.0.0.0', port=5000, debug=False)