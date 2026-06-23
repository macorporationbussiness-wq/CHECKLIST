# Profile settings route (now in correct place)

## (Removed duplicate delete_checklist route from top. It is now only at the bottom of the file.)
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    checklists = db.relationship('Checklist', backref='owner', lazy=True)

class Checklist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    heading = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship('ChecklistItem', backref='checklist', lazy=True)

class ChecklistItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    checklist_id = db.Column(db.Integer, db.ForeignKey('checklist.id'), nullable=False)
    goal = db.Column(db.String(300), nullable=False)
    date = db.Column(db.Date, nullable=False)
    day = db.Column(db.String(20), nullable=False)
    status = db.Column(db.Boolean, default=False)

# utility
def login_required(func):
    from functools import wraps
    @wraps(func)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return func(*args, **kwargs)
    return wrapper

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        flash('Thank you for contacting us!', 'success')
        return redirect(url_for('index'))
    return render_template('contact.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        # werkzeug expects methods like 'pbkdf2:sha256' or simply omit to use default
        hashed = generate_password_hash(password)
        user = User(name=name, email=email, password=hashed)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful. Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['username'] = user.name
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

@app.route('/create_checklist', methods=['GET', 'POST'])
@login_required
def create_checklist():
    if request.method == 'POST':
        data = request.get_json()
        heading = data.get('heading', '')
        items_data = data
        checklist = Checklist(user_id=session['user_id'], heading=heading)
        db.session.add(checklist)
        db.session.commit()
        for item in items_data.get('items', []):
            date_val = datetime.strptime(item['date'], '%Y-%m-%d').date()
            day_name = date_val.strftime('%A')
            status = item.get('status', False)
            ci = ChecklistItem(checklist_id=checklist.id, goal=item['goal'], date=date_val, day=day_name, status=status)
            db.session.add(ci)
        db.session.commit()
        return {'success': True}
    return render_template('create_checklist.html')

@app.route('/save_checklist/<int:cid>', methods=['POST'])
@login_required
def save_checklist(cid):
    data = request.get_json()
    for entry in data.get('items', []):
        item = ChecklistItem.query.get(entry['id'])
        if item and item.checklist_id == cid:
            item.status = entry.get('status', False)
    db.session.commit()
    return {'success': True}

@app.route('/history')
@login_required
def history():
    checklists = Checklist.query.filter_by(user_id=session['user_id']).order_by(Checklist.created_at.desc()).all()
    return render_template('history.html', checklists=checklists)

@app.route('/view/<int:cid>', methods=['GET','POST'])
@login_required
def view_checklist(cid):
    checklist = Checklist.query.get_or_404(cid)
    if checklist.user_id != session['user_id']:
        return redirect(url_for('history'))
    if request.method == 'POST':
        data = request.get_json()
        for entry in data.get('items', []):
            item = ChecklistItem.query.get(entry['id'])
            if item and item.checklist_id == cid:
                item.status = entry.get('status', False)
        db.session.commit()
        return {'success': True}
    return render_template('view_checklist.html', checklist=checklist)

@app.route('/delete_checklist/<int:cid>', methods=['POST'])
@login_required
def delete_checklist(cid):
    checklist = Checklist.query.get_or_404(cid)
    if checklist.user_id != session['user_id']:
        flash('Unauthorized', 'danger')
        return redirect(url_for('history'))
    ChecklistItem.query.filter_by(checklist_id=cid).delete()
    db.session.delete(checklist)
    db.session.commit()
    flash('Checklist deleted.', 'success')
    return redirect(url_for('history'))

@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    user = User.query.get(session['user_id'])
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        user.name = name
        user.email = email
        if password:
            user.password = generate_password_hash(password)
        db.session.commit()
        session['username'] = user.name
        flash('Profile updated!', 'success')
        return redirect(url_for('settings'))
    return render_template('settings.html', user=user)

if __name__ == '__main__':
    if not os.path.exists('database.db'):
        with app.app_context():
            db.create_all()
    app.run(debug=True)