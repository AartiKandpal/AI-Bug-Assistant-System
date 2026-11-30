# 🔍 BugLens — AI-Powered Code Analysis System

<p align="center">
  <strong>Understand Your Code. Detect Issues. Write Better Software.</strong>
</p>

<p align="center">
  A web-based code analysis platform designed to help developers identify potential bugs, detect code quality issues, understand vulnerabilities, and improve their source code.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.x-blue?logo=python" alt="Python">
  <img src="https://img.shields.io/badge/Flask-Web%20Framework-black?logo=flask" alt="Flask">
  <img src="https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite" alt="SQLite">
  <img src="https://img.shields.io/badge/AI-Local%20AI-purple" alt="AI">
  <img src="https://img.shields.io/badge/Status-Active-success" alt="Project Status">
</p>

---

## 📌 Overview

**BugLens** is an AI-powered code analysis system that provides developers with a centralized platform to examine source code and identify potential programming issues.

Instead of manually searching through code for every possible problem, BugLens combines automated, rule-based analysis with AI-assisted code review to make the debugging and code-understanding process easier.

The platform examines submitted code, identifies its programming language, runs relevant analysis modules, and presents findings through an organized dashboard.

Its goal is simple: **make code analysis more accessible, understandable, and efficient.**

## ✨ Key Features

| Feature | Description |
|---|---|
| 📂 Code Upload | Upload source-code files for analysis |
| 🔎 Language Detection | Identify the programming language of submitted files |
| ⚙️ Syntax Analysis | Detect syntax-related errors using language-appropriate checks |
| 🧠 Logic Analysis | Identify suspicious or potentially incorrect coding patterns |
| 🔐 Security Analysis | Flag potentially unsafe coding practices |
| 🚀 Performance Analysis | Identify patterns that may affect code efficiency |
| 🤖 AI-Assisted Review | Generate additional explanations and improvement suggestions |
| 📊 Analysis Dashboard | View organized analysis results and findings |
| 👤 User Authentication | Register, log in, and manage individual accounts |
| 🗂️ Analysis History | Access previously submitted code analyses |
| 📄 PDF Reports | Generate downloadable reports of analysis results |

## 🛠️ Technology Stack

**Backend**
- Python
- Flask
- Flask-SQLAlchemy

**Frontend**
- HTML5
- CSS3
- JavaScript

**Database**
- SQLite

**Code Analysis**
- Python AST and syntax checks
- Language-specific compiler checks where supported
- Rule-based analysis techniques
- Pygments for code highlighting and language-related processing

**AI Integration**
- Local AI-assisted review through a configured model service

**Report Generation**
- ReportLab for PDF report generation

## 🏗️ System Architecture

BugLens follows a modular architecture in which the Flask application coordinates different analysis components.

```mermaid
flowchart TD
    A["User"] --> B["Web Interface"]
    B --> C["Flask Application"]
    C --> D["File Validation"]
    D --> E["Language Detection"]
    E --> F["Analysis Engine"]
    F --> G["Syntax Analysis"]
    F --> H["Logic Analysis"]
    F --> I["Security Analysis"]
    F --> J["Performance Analysis"]
    F --> K["AI-Assisted Review"]
    G --> L["Result Processing"]
    H --> L
    I --> L
    J --> L
    K --> L
    L --> M["Database"]
    L --> N["Results Dashboard"]
    L --> O["PDF Report"]
```

## 🔄 How BugLens Works

1. **User Authentication:** The user registers or logs into the platform.
2. **Code Submission:** A source-code file is uploaded through the dashboard.
3. **File Validation:** The application validates the file type and size.
4. **Language Detection:** The system identifies the submitted programming language.
5. **Code Analysis:** Relevant analysis modules examine the source code.
6. **AI-Assisted Review:** The configured AI service can provide additional explanations and suggestions.
7. **Result Processing:** Findings are organized into a structured analysis result.
8. **Report Generation:** The user can view the results, access analysis history, and download a PDF report.

## 🧩 Analysis Modules

BugLens uses separate modules to keep its analysis functionality organized and maintainable.

| Module | Responsibility |
|---|---|
| `language.py` | Programming language identification |
| `syntax.py` | Syntax-related validation |
| `logic.py` | Detection of suspicious logic patterns |
| `security.py` | Identification of potentially unsafe practices |
| `performance.py` | Detection of potentially inefficient code patterns |
| `summary.py` | Preparation of analysis summaries |
| `ai_fix.py` | AI-assisted review and suggestions |
| `report.py` | PDF report generation |

## 📁 Project Structure

```text
AI-Bug-Assistant-System/
│
├── analyzers/
│   ├── ai_fix.py
│   ├── language.py
│   ├── logic.py
│   ├── performance.py
│   ├── report.py
│   ├── security.py
│   ├── summary.py
│   └── syntax.py
│
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── app.js
│
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   └── result.html
│
├── app.py
├── requirements.txt
├── test_syntax.py
├── .gitignore
└── README.md
```

## 🚀 Installation & Setup

Follow these steps to run BugLens locally.

### 1. Clone the Repository

```bash
git clone https://github.com/AartiKandpal/AI-Bug-Assistant-System.git
```

### 2. Navigate to the Project Directory

```bash
cd AI-Bug-Assistant-System
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

### 4. Activate the Virtual Environment

**Windows PowerShell:**

```powershell
.\venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
source venv/bin/activate
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the Application

```bash
python app.py
```

### 7. Open in Your Browser

```text
http://127.0.0.1:5000
```

Create an account and start analyzing your code!

## 📸 Application Preview

Add screenshots of your actual application here to showcase its interface.

Suggested screenshots:

- Dashboard and navigation
- Login and registration pages
- Code upload interface
- Analysis results
- AI-assisted review
- PDF report

<!-- Replace the placeholders below with actual screenshots -->

<!-- ![BugLens Dashboard](screenshots/dashboard.png) -->

## 🔒 Security & Design Considerations

- User authentication and account-based access.
- File extension and upload-size validation.
- Separation of analysis functionality into independent modules.
- Local database storage using SQLite.
- Automated analysis without requiring code execution for every analysis check.

**Note:** BugLens is a code-analysis aid, not a guarantee that submitted code is free of bugs or security vulnerabilities. Static and AI-assisted findings should be reviewed by a developer.

## 🔮 Future Enhancements

- Support for additional programming languages.
- More advanced static analysis techniques.
- Improved AI-generated explanations and code suggestions.
- Line-by-line issue highlighting.
- Integration with version control platforms.
- Advanced code quality metrics.
- More comprehensive automated testing.

## 🎯 Project Objective

The primary objective of BugLens is to simplify the process of identifying potential software defects and improving code quality through a combination of automated analysis techniques and AI-assisted feedback.

The project demonstrates the practical application of Python, web development, database management, modular software architecture, and AI integration in a real-world development tool.

## 👩‍💻 Developer

**Developed as an academic project at Graphic Era Hill University.**

**Project:** BugLens — AI-Powered Code Analysis System

**GitHub Repository:**  
https://github.com/AartiKandpal/AI-Bug-Assistant-System

---

<p align="center">
  <strong>BugLens — A Clearer View of Your Code. 🔍</strong>
</p>
