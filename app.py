import os
import pickle
import numpy as np
import logging
from functools import wraps
import secrets
import re
from flask import Flask, render_template, request, session, redirect, url_for
import face_recognition

# -------------------------------------------------------------
# Setup Backend Logging Security Pipeline (Python core tool) 
# -------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# Initialize Flask Application
app = Flask(__name__)
app.secret_key = "replace_this_with_random_string_123"
ADMIN_PASSWORD = "Ridhi@0807"

# Config Path Variables (Avoiding hardcoded slashes for cross-platform safety)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['KNOWN_FACES_DIR'] = 'known_faces'
app.config['PICKLE_FILE'] = 'encodings.pkl'

# Strict Backend File Whitelist Array
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg'}

# 16MB File Upload Limit Security Constraint
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024 

# Ensure OS directories safely exist across POSIX/NT systems
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['KNOWN_FACES_DIR'], exist_ok=True)

known_encodings = []
known_names = []


def allowed_file(filename):
    """ Helper logic validating against standard file extensions list. """
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


# -------------------------------------------------------------
# Application Startup -> ML Database Pickling Caching Strategy.
# -------------------------------------------------------------
def load_database():
    global known_encodings, known_names
    
    if os.path.exists(app.config['PICKLE_FILE']):
        logging.info(f"Loading cached face encodings from {app.config['PICKLE_FILE']}...")
        with open(app.config['PICKLE_FILE'], 'rb') as f:
            data = pickle.load(f)
            known_encodings = data['encodings']
            known_names = data['names']
        logging.info(f"Loaded {len(known_names)} identities locally.")
    else:
        logging.info(f"No cache found. Processing files in default {app.config['KNOWN_FACES_DIR']} directory...")
        for filename in os.listdir(app.config['KNOWN_FACES_DIR']):
            if filename.startswith('.'):
                continue
                
            filepath = os.path.join(app.config['KNOWN_FACES_DIR'], filename)
            
            try:
                image = face_recognition.load_image_file(filepath)
                encodings = face_recognition.face_encodings(image)
                
                if len(encodings) > 0:
                    known_encodings.append(encodings[0])
                    known_names.append(filename)
            except Exception as e:
                logging.warning(f"Silently skipping unreadable database file {filename}: {str(e)}")
        
        logging.info("Building computed `.pkl` embeddings cache...")
        with open(app.config['PICKLE_FILE'], 'wb') as f:
            pickle.dump({'encodings': known_encodings, 'names': known_names}, f)
        logging.info("Cache constructed securely!")

load_database()


# -------------------------------------------------------------
# Public Web Routes
# -------------------------------------------------------------
@app.route('/')
def index():
    return render_template('index.html')


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        password = request.form.get('password')
        if password == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            return redirect(url_for('admin_panel'))
        else:
            return render_template('admin_login.html', error="Incorrect password. Try again.")
    return render_template('admin_login.html')


@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('index'))


@app.route('/admin/panel')
@admin_required
def admin_panel():
    files = [f for f in os.listdir(app.config['KNOWN_FACES_DIR']) if not f.startswith('.')]
    persons = []
    
    for filename in sorted(files):
        # Cleans each filename: remove extension, replace underscores with spaces, title case
        clean_name = filename.rsplit('.', 1)[0].replace('_', ' ').title()
        persons.append({'filename': filename, 'clean_name': clean_name})
        
    return render_template('admin_panel.html', persons=persons, total=len(persons))


@app.route('/admin/upload-person', methods=['POST'])
@admin_required
def admin_upload_person():
    # Helper rendering local files dynamically bypassing heavy refresh loop
    def render_panel(error_msg=None, success_msg=None):
        files = [f for f in os.listdir(app.config['KNOWN_FACES_DIR']) if not f.startswith('.')]
        persons = [{'filename': f, 'clean_name': f.rsplit('.', 1)[0].replace('_', ' ').title()} for f in sorted(files)]
        return render_template('admin_panel.html', persons=persons, total=len(persons), error=error_msg, success=success_msg)

    file = request.files.get('photo')
    person_name = request.form.get('person_name', '').strip()

    if not person_name:
        return render_panel(error_msg="Person name cannot be empty.")
    if not file or file.filename == '':
        return render_panel(error_msg="No file selected.")
    if not allowed_file(file.filename):
        return render_panel(error_msg="Invalid file type. Please upload .jpg, .jpeg, or .png images only.")

    # Sanitize string input 
    sanitized_name = person_name.replace(' ', '_')
    sanitized_name = re.sub(r'[^a-zA-Z0-9_]', '', sanitized_name)
    
    if not sanitized_name:
        return render_panel(error_msg="Invalid name format. Letters and numbers only.")

    new_filename = f"{sanitized_name}.jpg"
    filepath = os.path.join(app.config['KNOWN_FACES_DIR'], new_filename)

    if os.path.exists(filepath):
        return render_panel(error_msg="A person with this exact name already exists! Please delete them first.")

    file.save(filepath)

    # Process extraction mapping instantly loading single instance 
    try:
        image = face_recognition.load_image_file(filepath)
        encodings = face_recognition.face_encodings(image)
        
        if len(encodings) == 0:
            os.remove(filepath)
            return render_panel(error_msg="No face detected in the uploaded photo. Please use a clear face photo.")
            
        global known_encodings, known_names
        # Inherently bypasses complete directory iteration updating actively immediately.
        known_encodings.append(encodings[0])
        known_names.append(new_filename)
        
        with open(app.config['PICKLE_FILE'], 'wb') as f:
            pickle.dump({'encodings': known_encodings, 'names': known_names}, f)
            
        logging.info(f"Admin securely uploaded identity mapping via panel -> {new_filename}")
        return render_panel(success_msg="Person added successfully!")
        
    except Exception as e:
        if os.path.exists(filepath):
            os.remove(filepath)
        logging.error(f"Error extracting deep-learning face embedding internally -> {e}")
        return render_panel(error_msg="Processing error encountered.")


@app.route('/admin/delete-person', methods=['POST'])
@admin_required
def admin_delete_person():
    filename = request.form.get('filename')
    
    if not filename:
        return redirect(url_for('admin_panel'))
        
    filepath = os.path.join(app.config['KNOWN_FACES_DIR'], filename)
    
    if os.path.exists(filepath):
        os.remove(filepath)
        
    global known_encodings, known_names
    
    # Target memory loops 
    indices_to_remove = [i for i, name in enumerate(known_names) if name == filename]
    
    # Destroy local arrays safely iterating backward
    for index in sorted(indices_to_remove, reverse=True):
        known_encodings.pop(index)
        known_names.pop(index)
        
    with open(app.config['PICKLE_FILE'], 'wb') as f:
        pickle.dump({'encodings': known_encodings, 'names': known_names}, f)
        
    logging.info(f"Admin safely deleted active identity -> {filename}")
    
    # Reroute with localized alert
    files = [f for f in os.listdir(app.config['KNOWN_FACES_DIR']) if not f.startswith('.')]
    persons = [{'filename': f, 'clean_name': f.rsplit('.', 1)[0].replace('_', ' ').title()} for f in sorted(files)]
    return render_template('admin_panel.html', persons=persons, total=len(persons), success="Person removed successfully!")


@app.route('/refresh-database')
def refresh_database():
    """ Public execution route resetting C++ memory arrays dynamically. """
    global known_encodings, known_names
    
    html_template = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Database Synchronized</title>
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
        <link rel="stylesheet" href="/static/style.css">
    </head>
    <body class="cyber-bg">
        <div class="header header-bar">
            <h1 class="header-title gradient-text">Find Missing Person Using AI</h1>
        </div>
        <div class="centered-wrapper">
            <div class="card-container glass-card">
                <h2 class="card-heading" style="margin-bottom: 2rem; color: #f8fafc;">Database Synchronization</h2>
                {message_html}
                <div style="margin-top: 2.5rem; display: flex; flex-direction: column; gap: 1rem;">
                    <a href="/" class="btn-outline" style="text-decoration: none;">&larr; Return to Neural Search</a>
                </div>
            </div>
        </div>
    </body>
    </html>
    """

    known_encodings.clear()
    known_names.clear()
    
    if os.path.exists(app.config['PICKLE_FILE']):
        os.remove(app.config['PICKLE_FILE'])
        
    files = [f for f in os.listdir(app.config['KNOWN_FACES_DIR']) if not f.startswith('.')]
    
    if not files:
        logging.warning("Warning: Admin refresh attempted but 0 images mathematically found.")
        msg = '<div class="alert-warning" style="text-align: center;">⚠️ No images isolated in active database limits.</div>'
        return html_template.replace('{message_html}', msg)
        
    for filename in files:
        filepath = os.path.join(app.config['KNOWN_FACES_DIR'], filename)
        
        try:
            image = face_recognition.load_image_file(filepath)
            encodings = face_recognition.face_encodings(image)
            
            if len(encodings) > 0:
                known_encodings.append(encodings[0])
                known_names.append(filename)
        except Exception as e:
            logging.warning(f"Exception handling internal database parse on {filename}: {str(e)}") 
            
    if known_names:
        with open(app.config['PICKLE_FILE'], 'wb') as f:
            pickle.dump({'encodings': known_encodings, 'names': known_names}, f)
            
    logging.info(f"Admin safely refreshed the active database state. {len(known_names)} identities imported.")
    msg = f'<div class="alert-success" style="text-align: center;">✅ Synchronization Complete. {len(known_names)} Identifiers Bound to RAM.</div>'
    return html_template.replace('{message_html}', msg)


# -------------------------------------------------------------
# Deep Learning Core POST Processing Wrapper
# -------------------------------------------------------------
@app.route('/detect', methods=['POST'])
def detect():
    # Defensive Global Variables
    filepath = None
    
    # 3. Wrapping logic natively executing an unexpected error trace 
    try:
        logging.info("Search attempt initiated via public /detect REST payload.")
        
        # Empty DB protection limits
        if not known_encodings:
            return render_template('result.html', match=False, error="No missing persons in database yet.")

        if 'file' not in request.files:
            return render_template('result.html', match=False, error="No file part in the request.")
            
        file = request.files['file']
        if file.filename == '':
            return render_template('result.html', match=False, error="No file selected.")

        if file:
            # 1. Server-Side Strictly Blocked Extensions
            if not allowed_file(file.filename):
                logging.warning(f"Access execution denied. Invalid file extension attempted: {file.filename}")
                return render_template(
                    'result.html', 
                    match=False, 
                    error="Invalid file type. Please upload JPG or PNG images only."
                )
                
            # 4. Enforce strict `os.path.join` natively overriding hardcoded folder slashes
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
            file.save(filepath)
            
            # 2. Add size filter against mathematically zero bytes payloads passing memory
            if os.path.getsize(filepath) == 0:
                os.remove(filepath)
                logging.warning("Access execution denied. Processed file equals exactly 0 literal bytes.")
                return render_template('result.html', match=False, error="Uploaded file appears to be empty.")
            
            # ML extraction
            unknown_image = face_recognition.load_image_file(filepath)
            uploaded_encodings = face_recognition.face_encodings(unknown_image)
            
            # Validation logic confirming payload mathematically contains a human face
            if len(uploaded_encodings) == 0:
                os.remove(filepath)
                logging.info(f"Target execution closed: No distinct face metrics mapped within payload dataset.")
                return render_template('result.html', match=False, error="No face detected in the uploaded image.")
            
            matches_found = []
            
            # Evaluate targets (looping arrays handles multiple faces inside a random picture natively)
            for face_encoding in uploaded_encodings:
                face_distances = face_recognition.face_distance(known_encodings, face_encoding)
                matches = face_recognition.compare_faces(known_encodings, face_encoding, tolerance=0.5)
                
                for i, match in enumerate(matches):
                    if match:
                        distance = face_distances[i]
                        confidence = (1 - distance) * 100
                        
                        matches_found.append({
                            'name': known_names[i],
                            'confidence': round(confidence, 2)
                        })

            # Clear transient processing data payload 
            os.remove(filepath)
            
            # Send Success and Log Positive Metrics (No personal file-names logged)
            if len(matches_found) > 0:
                logging.info(f"Match Found! Verification Triggered -> {len(matches_found)} positive identities isolated.")
                return render_template(
                    'result.html', 
                    match=True, 
                    matches=matches_found
                )
            else:
                logging.info("Query finished: No Match Found inside active parameter bounding.")
                return render_template('result.html', match=False, matches=[])
                
    except Exception as e:
        # Full Traceback Dump using built-in string arrays bypassing app-crashing exception throws
        logging.exception("An unexpected error mathematically occurred inside the /detect workflow process!")
        
        # Absolute garbage collection purging on error crash states
        if filepath and os.path.exists(filepath):
            os.remove(filepath)
            
        return render_template('result.html', match=False, error="An unexpected error occurred. Please try again.")


# Run Local Dev Network
if __name__ == '__main__':
    app.run(debug=True, port=5000)
