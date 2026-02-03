from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file
# Secure filename helper - use werkzeug if available, otherwise a safe fallback.
def secure_filename(filename):
    try:
        import importlib
        werkzeug_utils = importlib.import_module('werkzeug.utils')
        _secure = getattr(werkzeug_utils, 'secure_filename', None)
        if _secure:
            return _secure(filename)
    except Exception:
        pass
    import re as _re
    filename = str(filename).strip().replace(' ', '_')
    return _re.sub(r'[^A-Za-z0-9_.-]', '', filename)

from functools import wraps
import os
from datetime import datetime, timedelta
import json
import re
# dotenv helper - call actual load_dotenv if available, otherwise no-op
def load_dotenv(*args, **kwargs):
    try:
        import importlib
        dotenv = importlib.import_module('dotenv')
        _load = getattr(dotenv, 'load_dotenv', None)
        if _load:
            return _load(*args, **kwargs)
    except Exception:
        pass
    return None

# Load environment variables
load_dotenv()

app = Flask(__name__)

# Configuration - Use environment variables in production
app.secret_key = os.getenv('SECRET_KEY', 'your_secret_key_here_change_in_production')
app.config['MAX_CONTENT_LENGTH'] = int(os.getenv('MAX_CONTENT_LENGTH', 16 * 1024 * 1024))
app.config['ENV'] = os.getenv('FLASK_ENV', 'development')

UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER', 'uploads')
ALLOWED_EXTENSIONS = {'pdf', 'txt', 'doc', 'docx', 'png', 'jpg', 'jpeg', 'gif'}

# Create uploads folder if it doesn't exist
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Resume JSON storage path and loader
RESUME_JSON_PATH = os.getenv('RESUME_JSON_PATH', 'data/resume.json')

# Ensure data directory exists
data_dir = os.path.dirname(RESUME_JSON_PATH)
if data_dir and not os.path.exists(data_dir):
    os.makedirs(data_dir)

# Import resume parser utility (optional: used if pdfplumber is installed)
try:
    from utils.resume_parser import parse_resume_pdf, save_resume_json, load_resume_json
except Exception:
    parse_resume_pdf = None
    save_resume_json = None
    load_resume_json = None

# Load resume data if present
RESUME_DATA = load_resume_json(RESUME_JSON_PATH) if load_resume_json else {}

# Normalize parsed resume data (ensure unique project IDs and consistent structures)
def _normalize_parsed_resume(resume):
    if not resume or not isinstance(resume, dict):
        return resume or {}

    projects = resume.get('projects') or []
    if isinstance(projects, list) and projects:
        max_existing_id = max((p.get('id', 0) for p in PORTFOLIO_ITEMS), default=0)
        for idx, p in enumerate(projects, start=1):
            # assign unique id if missing or collides
            if not p.get('id') or any(existing.get('id') == p.get('id') for existing in PORTFOLIO_ITEMS):
                p['id'] = max_existing_id + idx
            # normalize technologies to list
            techs = p.get('technologies') or []
            if isinstance(techs, str):
                techs = [t.strip() for t in re.split(r'[|,;]', techs) if t.strip()]
            elif not isinstance(techs, list):
                try:
                    techs = list(techs)
                except Exception:
                    techs = []
            p['technologies'] = techs

    # normalize skills to list
    if 'skills' in resume and not isinstance(resume.get('skills'), list):
        s = resume.get('skills') or []
        if isinstance(s, str):
            resume['skills'] = [t.strip() for t in re.split(r'[|,;]', s) if t.strip()]
        else:
            try:
                resume['skills'] = list(s)
            except Exception:
                resume['skills'] = []

    return resume

# Apply normalization at startup


# Sample portfolio data
PORTFOLIO_ITEMS = [
    {
        'id': 1,
        'title': 'E-Commerce Platform',
        'description': 'A full-stack e-commerce platform with payment integration',
        'image': 'project1.jpg',
        'technologies': ['Python', 'Flask', 'PostgreSQL', 'Stripe']
    },
    {
        'id': 2,
        'title': 'Social Media Dashboard',
        'description': 'Real-time analytics dashboard for social media management',
        'image': 'project2.jpg',
        'technologies': ['React', 'Node.js', 'MongoDB', 'Chart.js']
    },
    {
        'id': 3,
        'title': 'Task Management App',
        'description': 'Collaborative task management application with real-time updates',
        'image': 'project3.jpg',
        'technologies': ['Vue.js', 'Django', 'Redis', 'PostgreSQL']
    }
]

SKILLS = {
    'Backend': ['Python', 'Flask', 'Django', 'Node.js', 'SQL'],
    'Frontend': ['HTML5', 'CSS3', 'JavaScript', 'React', 'Vue.js'],
    'Databases': ['PostgreSQL', 'MongoDB', 'MySQL', 'Redis'],
    'Tools': ['Git', 'Docker', 'Jenkins', 'AWS', 'Linux']
}

# Apply normalization now that sample data structures are defined
RESUME_DATA = _normalize_parsed_resume(RESUME_DATA)
try:
    if save_resume_json and RESUME_DATA:
        save_resume_json(RESUME_DATA, RESUME_JSON_PATH)
except Exception:
    pass

# Helper function to check allowed file extensions
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            flash('Please login first!', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# ==================== Routes ====================

@app.route('/')
def index():
    """Home page with portfolio overview"""
    visits = session.get('visits', 0)
    visits += 1
    session['visits'] = visits
    
    # Check for flash messages
    message = request.args.get('message', None)
    if message:
        flash(message, 'info')

    featured_projects = (RESUME_DATA.get('projects')[:3] if RESUME_DATA and RESUME_DATA.get('projects') else PORTFOLIO_ITEMS[:3])
    return render_template('index.html', projects=featured_projects, skills=SKILLS, resume_data=RESUME_DATA) 

@app.route('/about')
def about():
    """About page"""
    user_name = session.get('user', 'Guest')
    return render_template('about.html', user_name=user_name)

@app.route('/portfolio')
def portfolio():
    """Portfolio/Projects page"""
    projects = RESUME_DATA.get('projects') if RESUME_DATA and RESUME_DATA.get('projects') else PORTFOLIO_ITEMS
    resume_skills = RESUME_DATA.get('skills') if RESUME_DATA and RESUME_DATA.get('skills') else []
    # Keep SKILLS dict for the skills UI / compatibility
    return render_template('portfolio.html', projects=projects, skills=SKILLS, resume_skills=resume_skills)

@app.route('/project/<int:project_id>')
def project_detail(project_id):
    """Individual project detail page with variable rule"""
    # Combine parsed projects (if any) with sample portfolio items
    all_projects = (RESUME_DATA.get('projects') or []) + PORTFOLIO_ITEMS
    project = next((p for p in all_projects if p.get('id') == project_id), None)
    if project is None:
        flash('Project not found!', 'danger')
        return redirect(url_for('portfolio'))
    return render_template('project_detail.html', project=project)

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    """Contact page with form handling"""
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        subject = request.form.get('subject')
        message = request.form.get('message')
        
        # Validate form data
        if not all([name, email, subject, message]):
            flash('Please fill in all required fields!', 'danger')
            return redirect(url_for('contact'))
        
        # Save contact message (in production, send email)
        contact_data = {
            'name': name,
            'email': email,
            'phone': phone,
            'subject': subject,
            'message': message,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        # Store in session for demo purposes
        contacts = session.get('contacts', [])
        contacts.append(contact_data)
        session['contacts'] = contacts
        
        flash(f'Thank you {name}! Your message has been received. I will get back to you soon!', 'success')
        return redirect(url_for('contact'))
    
    return render_template('contact.html')

@app.route('/skills')
def skills():
    """Skills page"""
    return render_template('skills.html', skills=SKILLS)

@app.route('/services')
def services():
    """Services page"""
    services_list = [
        {
            'title': 'Web Development',
            'description': 'Full-stack web development with modern frameworks',
            'icon': '💻'
        },
        {
            'title': 'API Development',
            'description': 'RESTful and GraphQL API development',
            'icon': '⚙️'
        },
        {
            'title': 'Database Design',
            'description': 'Database architecture and optimization',
            'icon': '🗄️'
        },
        {
            'title': 'Consulting',
            'description': 'Technical consulting and code review',
            'icon': '📋'
        }
    ]
    return render_template('services.html', services=services_list)

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember = request.form.get('remember')
        
        # Simple authentication (in production, use proper database)
        if username and password == 'password123':
            session['user'] = username
            
            # Set session expiration
            if remember:
                session.permanent = True
                app.permanent_session_lifetime = timedelta(days=7)
            
            flash(f'Welcome back, {username}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password!', 'danger')
    
    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard():
    """User dashboard"""
    user = session.get('user')
    contacts = session.get('contacts', [])
    visits = session.get('visits', 0)
    
    return render_template('dashboard.html', user=user, contacts=contacts, visits=visits)

@app.route('/logout')
def logout():
    """Logout user"""
    user = session.get('user', 'User')
    session.clear()
    flash(f'Goodbye, {user}! You have been logged out.', 'info')
    return redirect(url_for('index', message=f'{user} logged out successfully!'))

@app.route('/resume', methods=['GET', 'POST'])
def resume():
    """Resume upload and download page"""
    if request.method == 'POST':
        # Check if file is in request
        if 'resume_file' not in request.files:
            flash('No file selected!', 'danger')
            return redirect(url_for('resume'))
        
        file = request.files['resume_file']
        
        if file.filename == '':
            flash('No file selected!', 'danger')
            return redirect(url_for('resume'))
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            # Add timestamp to filename to avoid conflicts
            filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            
            # Store in session
            uploaded_files = session.get('uploaded_files', [])
            uploaded_files.append({
                'filename': filename,
                'original_name': request.files['resume_file'].filename,
                'upload_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            session['uploaded_files'] = uploaded_files

            # If parser is available and file is PDF, attempt to parse and generate resume JSON
            try:
                if parse_resume_pdf and filename.lower().endswith('.pdf'):
                    uploaded_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    parsed = parse_resume_pdf(uploaded_path)
                    # Normalize parsed data
                    parsed = _normalize_parsed_resume(parsed)
                    # Save to data/resume.json
                    if save_resume_json:
                        save_resume_json(parsed, RESUME_JSON_PATH)
                    # Update in-memory data
                    global RESUME_DATA
                    RESUME_DATA = parsed
                    flash('Resume uploaded and parsed successfully!', 'success')
                else:
                    flash('Resume uploaded successfully! (parsing not available)', 'success')
            except Exception as e:
                flash(f'Resume uploaded but parsing failed: {str(e)}', 'warning')

            return redirect(url_for('resume'))
        else:
            flash('Invalid file type! Allowed types: pdf, txt, doc, docx, png, jpg, jpeg, gif', 'danger')
    
    uploaded_files = session.get('uploaded_files', [])
    latest_resume = uploaded_files[-1]['filename'] if uploaded_files else None
    return render_template('resume.html', uploaded_files=uploaded_files, resume_data=RESUME_DATA, latest_resume=latest_resume)

@app.route('/download/<filename>')
def download(filename):
    """Download uploaded file"""
    try:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        if os.path.exists(file_path):
            return send_file(file_path, as_attachment=True)
        else:
            flash('File not found!', 'danger')
            return redirect(url_for('resume'))
    except Exception as e:
        flash(f'Error downloading file: {str(e)}', 'danger')
        return redirect(url_for('resume'))

@app.route('/feedback', methods=['GET', 'POST'])
def feedback():
    """Feedback form with file upload"""
    if request.method == 'POST':
        feedback_text = request.form.get('feedback')
        rating = request.form.get('rating')
        
        if not feedback_text:
            flash('Please provide feedback!', 'danger')
            return redirect(url_for('feedback'))
        
        feedback_data = {
            'feedback': feedback_text,
            'rating': rating,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        # Handle optional file upload
        if 'attachment' in request.files:
            file = request.files['attachment']
            if file and file.filename != '':
                if allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                    feedback_data['attachment'] = filename
        
        # Store feedback
        feedbacks = session.get('feedbacks', [])
        feedbacks.append(feedback_data)
        session['feedbacks'] = feedbacks
        
        flash('Thank you for your feedback!', 'success')
        return redirect(url_for('feedback'))
    
    return render_template('feedback.html')

# ==================== Error Handlers ====================

@app.errorhandler(404)
def page_not_found(error):
    """Handle 404 errors"""
    return render_template('errors/404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors"""
    return render_template('errors/500.html'), 500

@app.errorhandler(403)
def forbidden(error):
    """Handle 403 errors"""
    return render_template('errors/403.html'), 403

# ==================== Context Processors ====================

@app.context_processor
def inject_user():
    """Inject user data into all templates"""
    return {
        'current_user': session.get('user'),
        'is_logged_in': 'user' in session
    }

# ==================== Main ====================

if __name__ == '__main__':
    app.run(debug=True, host='localhost', port=5000)
