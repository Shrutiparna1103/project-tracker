from flask import Flask, render_template, Response
import requests
from datetime import datetime
from collections import defaultdict
import os
from io import BytesIO
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

# Email libs
import smtplib
import schedule
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
import threading

app = Flask(__name__)

# GitHub repo details
GITHUB_OWNER = "kashik10k"
GITHUB_REPO = "toxifilter1"

# GitHub token (set as env variable)
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
HEADERS = {"Authorization": f"token {GITHUB_TOKEN}"} if GITHUB_TOKEN else {}

# Email settings
SENDER_EMAIL = "your_email@gmail.com"          # <-- put your sender email
SENDER_PASS = "your_app_password"              # <-- use Gmail app password
RECIPIENTS = [                                 # <-- add your professor + team here
    "professor@gmail.com",
    "teammate1@gmail.com",
    "teammate2@gmail.com"
]

# Define milestones with keywords
MILESTONES = {
    "Data Augmentation Module": ["data_augmentation", "augmentation"],
    "Toxic Model Training": ["train_toxic_model", "toxic training"],
    "Save Custom Toxic Model": ["custom_toxic_model.pt", "save toxic model"],
    "Sentence Model Loader (toxic)": ["sentence_model.py", "sentence model toxic"],
    "Sexual Model Training": ["train_sexual_model", "sexual training"],
    "Save Custom Sexual Model": ["custom_sexual_model.pt", "save sexual model"],
    "Combined Toxic + Sexual Model Loader": ["sentence_model_com", "multi-label model"],
    "Preprocessing Module": ["preprocess.py", "preprocessing"],
    "Exact Word Detection": ["word_match", "regex"],
    "Fuzzy Word Detection": ["fuzzy_match", "fuzzy detection"],
    "Sentence Classification (toxic + sexual)": ["sentence_model", "sentence classification"],
    "Text Sanitizer": ["text_sanitizer", "sanitize"],
    "Erase Toxic Words": ["erase.py", "erase"],
    "Keyboard Hook": ["keyboard_hook", "keyboard"],
    "Main Runtime": ["main.py", "main runtime"],
    "Build Executable": ["build.bat", "build.sh", "pyinstaller", "nuitka"]
}

# ----------- GitHub API ------------
def fetch_all_commits():
    """Fetch all commits with pagination"""
    all_commits = []
    page = 1
    while True:
        url = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/commits?per_page=100&page={page}"
        response = requests.get(url, headers=HEADERS)
        commits = response.json()
        if not commits or "message" in commits:
            break
        all_commits.extend(commits)
        page += 1
    return all_commits

# ----------- PDF Generator ------------
def generate_pdf_report():
    commits = fetch_all_commits()

    progress = {milestone: False for milestone in MILESTONES}
    weekly_commits = defaultdict(int)
    author_commits = defaultdict(int)

    for commit in commits:
        msg = commit["commit"]["message"].lower()
        date_str = commit["commit"]["author"]["date"]
        date_obj = datetime.strptime(date_str, "%Y-%m-%dT%H:%M:%SZ")
        week = date_obj.strftime("%Y-%W")
        weekly_commits[week] += 1
        author_commits[commit["commit"]["author"]["name"]] += 1

        for milestone, keywords in MILESTONES.items():
            if any(keyword.lower() in msg for keyword in keywords):
                progress[milestone] = True

    completed = sum(1 for v in progress.values() if v)
    percent = round((completed / len(MILESTONES)) * 100, 2)

    # --- Charts ---
    img_buffers = {}

    # Pie chart
    fig, ax = plt.subplots()
    ax.pie([completed, len(progress) - completed],
           labels=["Completed", "Pending"],
           colors=["#27ae60", "#bdc3c7"],
           autopct='%1.1f%%')
    ax.set_title("Project Completion")
    buf = BytesIO()
    plt.savefig(buf, format="png")
    buf.seek(0)
    img_buffers["pie"] = buf
    plt.close(fig)

    # Weekly commits chart
    if weekly_commits:
        weeks = sorted(weekly_commits.keys())
        counts = [weekly_commits[w] for w in weeks]
        fig, ax = plt.subplots()
        ax.bar(weeks, counts, color="#3498db")
        ax.set_title("Commits per Week")
        plt.xticks(rotation=45)
        buf = BytesIO()
        plt.savefig(buf, format="png", bbox_inches="tight")
        buf.seek(0)
        img_buffers["weekly"] = buf
        plt.close(fig)

    # Team contributions chart
    if author_commits:
        authors = list(author_commits.keys())
        counts = [author_commits[a] for a in authors]
        fig, ax = plt.subplots()
        ax.bar(authors, counts, color="#8e44ad")
        ax.set_title("Commits per Teammate")
        plt.xticks(rotation=30)
        buf = BytesIO()
        plt.savefig(buf, format="png", bbox_inches="tight")
        buf.seek(0)
        img_buffers["authors"] = buf
        plt.close(fig)

    # --- Build PDF ---
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    pdf.setTitle("Project Progress Report")

    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(180, 750, "🚀 Project Progress Report")
    pdf.setFont("Helvetica", 12)
    pdf.drawString(50, 720, f"Overall Completion: {percent}%")

    y = 690
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, y, "Milestones:")
    y -= 20

    pdf.setFont("Helvetica", 10)
    for task, done in progress.items():
        status = "✅ Completed" if done else "⏳ Pending"
        pdf.drawString(60, y, f"- {task}: {status}")
        y -= 15
        if y < 200:
            pdf.showPage()
            y = 750

    y_chart = 400
    for buf in img_buffers.values():
        img = ImageReader(buf)
        pdf.drawImage(img, 100, y_chart, width=400, height=250)
        y_chart -= 280
        if y_chart < 100:
            pdf.showPage()
            y_chart = 500

    pdf.save()
    buffer.seek(0)
    return buffer

# ----------- Email Sender ------------
def send_email_report():
    pdf_buffer = generate_pdf_report()

    msg = MIMEMultipart()
    msg["From"] = SENDER_EMAIL
    msg["To"] = ", ".join(RECIPIENTS)
    msg["Subject"] = "Weekly Project Progress Report 🚀"

    body = "Hello Team,\n\nPlease find attached the weekly project progress report.\n\nRegards,\nProject Tracker Bot"
    msg.attach(MIMEText(body, "plain"))

    part = MIMEApplication(pdf_buffer.read(), Name="progress_report.pdf")
    part["Content-Disposition"] = 'attachment; filename="progress_report.pdf"'
    msg.attach(part)

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(SENDER_EMAIL, SENDER_PASS)
        server.sendmail(SENDER_EMAIL, RECIPIENTS, msg.as_string())

    print("✅ Weekly report sent successfully!")

# ----------- Flask Routes ------------
@app.route("/")
def index():
    commits = fetch_all_commits()
    progress = {milestone: False for milestone in MILESTONES}
    weekly_commits = defaultdict(int)
    author_commits = defaultdict(int)

    for commit in commits:
        msg = commit["commit"]["message"].lower()
        date_str = commit["commit"]["author"]["date"]
        date_obj = datetime.strptime(date_str, "%Y-%m-%dT%H:%M:%SZ")
        week = date_obj.strftime("%Y-%W")
        weekly_commits[week] += 1
        author_commits[commit["commit"]["author"]["name"]] += 1

        for milestone, keywords in MILESTONES.items():
            if any(keyword.lower() in msg for keyword in keywords):
                progress[milestone] = True

    completed = sum(1 for v in progress.values() if v)
    percent = round((completed / len(MILESTONES)) * 100, 2)

    weeks = sorted(weekly_commits.keys())
    commits_per_week = [weekly_commits[w] for w in weeks]
    authors = list(author_commits.keys())
    commits_by_author = [author_commits[a] for a in authors]

    return render_template(
        "index.html",
        progress=progress,
        percent=percent,
        weeks=weeks,
        commits_per_week=commits_per_week,
        authors=authors,
        commits_by_author=commits_by_author
    )

@app.route("/report")
def report():
    pdf_buffer = generate_pdf_report()
    return Response(pdf_buffer, mimetype="application/pdf",
                    headers={"Content-Disposition": "attachment;filename=progress_report.pdf"})

# ----------- Scheduler ------------
schedule.every().monday.at("09:00").do(send_email_report)

def run_scheduler():
    while True:
        schedule.run_pending()
        time.sleep(60)

if __name__ == "__main__":
    threading.Thread(target=run_scheduler, daemon=True).start()
    app.run(debug=True)
