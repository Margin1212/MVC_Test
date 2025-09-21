# app.py
# Job Fair MVC (Flask) — with JSON persistence + Jinja templates in /templates

from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime
import json, os, re
from typing import List, Dict, Optional

from flask import Flask, render_template, request, redirect, url_for, session, flash, abort

app = Flask(__name__)
app.secret_key = "dev-secret-change-me"

# ------------------------------
# "Persistence" layer (JSON files)
# ------------------------------
DATA_DIR = os.path.join(os.path.dirname(__file__), "_data")
os.makedirs(DATA_DIR, exist_ok=True)

PATHS = {
    'companies': os.path.join(DATA_DIR, 'companies.json'),
    'jobs': os.path.join(DATA_DIR, 'jobs.json'),
    'candidates': os.path.join(DATA_DIR, 'candidates.json'),
    'applications': os.path.join(DATA_DIR, 'applications.json'),
    'users': os.path.join(DATA_DIR, 'users.json'),
}

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

# ------------------------------
# Models
# ------------------------------
@dataclass
class Company:
    company_id: str
    name: str
    email: str
    location: str

@dataclass
class Job:
    job_id: str
    title: str
    description: str
    company_id: str
    deadline: str
    is_open: bool
    job_type: str  # 'regular' | 'internship'

@dataclass
class Candidate:
    candidate_id: str
    first_name: str
    last_name: str
    email: str
    status: str  # 'studying' | 'graduated'

@dataclass
class Application:
    app_id: str
    job_id: str
    candidate_id: str
    applied_at: str

# Business-rule specific Models
class InternshipApplicationModel:
    @staticmethod
    def can_apply(candidate: Candidate) -> bool:
        return candidate.status == 'studying'

class RegularApplicationModel:
    @staticmethod
    def can_apply(candidate: Candidate) -> bool:
        return candidate.status == 'graduated'

# ------------------------------
# Repository helpers
# ------------------------------
def _load(name: str) -> List[Dict]:
    path = PATHS[name]
    if not os.path.exists(path):
        return []
    with open(path, 'r', encoding='utf-8') as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []

def _save(name: str, rows: List[Dict]):
    with open(PATHS[name], 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)

# ------------------------------
# Seed data
# ------------------------------
def _assert_id(x: str):
    if not re.fullmatch(r"[1-9][0-9]{7}", x):
        raise ValueError("ID must be 8 digits, first digit not 0")

def _assert_email(x: str):
    if not EMAIL_RE.match(x):
        raise ValueError("Invalid email format")

def seed():
    if not _load('companies'):
        companies = [
            Company('10000001','SkyGroove Co., Ltd.','hr@skygroove.com','Bangkok'),
            Company('20000002','ByteCraft Solutions','jobs@bytecraft.io','Chiang Mai'),
        ]
        _save('companies', [asdict(c) for c in companies])

    if not _load('jobs'):
        jobs = [
            Job('30000001','Backend Engineer (Python)','APIs, Flask, SQL','10000001','2025-10-31',True,'regular'),
            Job('30000002','Frontend Developer','React, UI, Tailwind','10000001','2025-11-15',True,'regular'),
            Job('30000003','QA Engineer (Intern)','Test automation basics','10000001','2025-10-15',True,'internship'),
            Job('30000004','Data Analyst (Intern)','Pandas, dashboards','10000001','2025-11-01',True,'internship'),
            Job('30000005','DevOps Engineer','CI/CD, Docker','10000001','2025-12-01',False,'regular'),
            Job('30000006','Mobile Intern (Android)','Kotlin basics','20000002','2025-10-20',True,'internship'),
            Job('30000007','iOS Developer','SwiftUI','20000002','2025-11-30',True,'regular'),
            Job('30000008','SRE (Intern)','Observability','20000002','2025-10-10',True,'internship'),
            Job('30000009','Security Engineer','Threat modeling','20000002','2025-12-31',True,'regular'),
            Job('30000010','UX Research Intern','User studies','20000002','2025-10-25',False,'internship'),
        ]
        _save('jobs', [asdict(j) for j in jobs])

    if not _load('candidates'):
        candidates = [
            Candidate('40000001','Anan','Sakul','anan@example.com','studying'),
            Candidate('40000002','Boon','Krit','boon@example.com','graduated'),
            Candidate('40000003','Chan','Manee','chan@example.com','studying'),
            Candidate('40000004','Dao','Chai','dao@example.com','graduated'),
            Candidate('40000005','Ekk','Prasert','ekk@example.com','studying'),
            Candidate('40000006','Fah','Pim','fah@example.com','graduated'),
            Candidate('40000007','Gai','Rit','gai@example.com','studying'),
            Candidate('40000008','Hong','Tee','hong@example.com','graduated'),
            Candidate('40000009','Ing','Rin','ing@example.com','studying'),
            Candidate('40000010','Jom','Wut','jom@example.com','graduated'),
        ]
        _save('candidates', [asdict(c) for c in candidates])

    if not _load('applications'):
        _save('applications', [])

    if not _load('users'):
        users = [
            {"username": "admin", "password": "admin123", "role": "admin"},
            {"username": "anan",  "password": "pass", "role": "student", "candidate_id": "40000001"},
            {"username": "boon",  "password": "pass", "role": "student", "candidate_id": "40000002"},
        ]
        _save('users', users)

seed()

# ------------------------------
# Utilities
# ------------------------------
def get_company(cid: str) -> Optional[Dict]:
    for c in _load('companies'):
        if c['company_id'] == cid:
            return c
    return None

def get_job(jid: str) -> Optional[Dict]:
    for j in _load('jobs'):
        if j['job_id'] == jid:
            return j
    return None

def get_candidate(cid: str) -> Optional[Dict]:
    for c in _load('candidates'):
        if c['candidate_id'] == cid:
            return c
    return None

def _next_id(rows: List[Dict], field: str) -> str:
    used = [int(r[field]) for r in rows if r.get(field)] or [10000000]
    nxt = max(used) + 1
    return f"{nxt:08d}"

# ------------------------------
# Controllers / Routes
# ------------------------------
@app.route('/')
def root():
    return redirect(url_for('list_jobs'))

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','')
        for u in _load('users'):
            if u['username'] == username and u['password'] == password:
                session['user'] = u
                flash('Logged in as %s' % username, 'success')
                return redirect(url_for('list_jobs'))
        flash('Invalid credentials', 'error')
    return render_template('login.html', user=session.get('user'))

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        first = request.form.get('first','').strip()
        last = request.form.get('last','').strip()
        email = request.form.get('email','').strip()
        status = request.form.get('status','studying')
        username = request.form.get('username','').strip()
        password = request.form.get('password','')
        try:
            _assert_email(email)
            if status not in ('studying','graduated'):
                raise ValueError('Invalid status')
            next_id = _next_id(_load('candidates'), 'candidate_id')
            cand = Candidate(next_id, first, last, email, status)
            cands = _load('candidates'); cands.append(asdict(cand)); _save('candidates', cands)
            users = _load('users'); users.append({"username": username, "password": password, "role": "student", "candidate_id": next_id}); _save('users', users)
            flash('Registered. You can login now.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            flash(str(e), 'error')
    return render_template('register.html', user=session.get('user'))

@app.route('/jobs')
def list_jobs():
    jobs = [j for j in _load('jobs') if j['is_open']]
    jobs.sort(key=lambda j: j['deadline'])
    for j in jobs:
        comp = get_company(j['company_id'])
        j['company_name'] = comp['name'] if comp else 'Unknown'
    return render_template('jobs.html', jobs=jobs, user=session.get('user'))

@app.route('/jobs/<job_id>')
def job_detail(job_id):
    job = get_job(job_id)
    if not job or not job['is_open']:
        abort(404)
    company = get_company(job['company_id'])
    return render_template('job_detail.html', job=job, company=company, user=session.get('user'))

@app.route('/apply/<job_id>', methods=['POST'])
def apply(job_id):
    job = get_job(job_id)
    if not job or not job['is_open']:
        abort(404)

    candidate_id = request.form.get('candidate_id')
    user = session.get('user')
    if user and user.get('role') == 'student':
        candidate_id = user.get('candidate_id')

    candidate = get_candidate(candidate_id) if candidate_id else None
    if not candidate:
        flash('Candidate not found or not logged in', 'error')
        return redirect(url_for('job_detail', job_id=job_id))

    email = candidate['email']
    if not EMAIL_RE.match(email):
        flash('Invalid candidate email', 'error')
        return redirect(url_for('job_detail', job_id=job_id))

    if job['job_type'] == 'internship':
        allowed = InternshipApplicationModel.can_apply(Candidate(**candidate))
        rule_text = 'Internship requires status: studying'
    else:
        allowed = RegularApplicationModel.can_apply(Candidate(**candidate))
        rule_text = 'Regular position requires status: graduated'

    if not allowed:
        flash(f'Application rejected. {rule_text}', 'error')
        return redirect(url_for('job_detail', job_id=job_id))

    client_ts = request.form.get('client_ts')
    applied_at = client_ts if client_ts else datetime.now().isoformat(timespec='seconds')

    apps = _load('applications')
    app_id = _next_id(apps, 'app_id')
    apps.append(asdict(Application(app_id, job_id, candidate['candidate_id'], applied_at)))
    _save('applications', apps)

    flash('Application submitted!', 'success')
    return redirect(url_for('list_jobs'))

@app.route('/admin', methods=['GET','POST'])
def admin():
    user = session.get('user')
    if not user or user.get('role') != 'admin':
        abort(403)
    if request.method == 'POST':
        cand_id = request.form.get('candidate_id')
        grade = request.form.get('grade')
        cands = _load('candidates')
        for c in cands:
            if c['candidate_id'] == cand_id:
                c['grade'] = grade
                break
        _save('candidates', cands)
        flash('Grade saved', 'success')
    cands = _load('candidates')
    return render_template('admin.html', candidates=cands, user=user)

# ------------------------------
# Run
# ------------------------------
if __name__ == '__main__':
    app.run(debug=True, port=5000)
