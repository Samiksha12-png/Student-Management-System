# Student Management System

A beginner-friendly web application built with **Python**, **Flask**, **MySQL**, **HTML**, and **CSS** to manage student records easily from your browser.

## 🚀 Live Demo

[Click Here to Open My Student Management System](https://student-management-system-lz3r.onrender.com)

## Features

- **Private Per-Browser Records**: Each visitor gets a signed persistent browser cookie (`owner_id`), so they only view, add, search, edit, and delete their own student records without needing a login.
- **View All Students**: Displays all student records for the current browser along with the total student count.
- **Add Student**: Add a new student with Name, Roll Number, Branch, Email, and Phone Number (with input validation).
- **Edit Student**: Update an existing student's details on a dedicated edit page.
- **Delete Student**: Safely remove a student record using a `POST` request and confirmation prompt.
- **Search Students**: Search students by **Name** or **Roll Number** while keeping the search keyword visible, plus a **View All** button to reset the list.

## Project Structure

```text
student_management_system/
├── app.py               # Flask application routes, auth, and input validation
├── db.py                # .env loader and MySQL database connection helper
├── Procfile             # Production start command for cloud hosting (Render)
├── schema.sql           # SQL script to create the MySQL database and table
├── static/
│   └── style.css        # Shared CSS styles for all pages
├── templates/
│   ├── index.html       # Main dashboard (Add, Search, View All, Delete)
│   └── edit.html        # Edit student details page
├── .env                 # Local database credentials (ignored by Git)
├── .env.example         # Template for environment variables
├── .gitignore           # Excludes venv, passwords (.env), and cache files
├── requirements.txt     # Required Python packages
└── README.md            # Project documentation and setup guide
```

## Prerequisites

- **Python 3.10+**
- **MySQL Server** (running locally or accessible on your network)

## Setup Instructions

### 1. Create the MySQL Database and Table

Open MySQL (MySQL Workbench or command-line client) and run:

```sql
CREATE DATABASE IF NOT EXISTS student_management;
USE student_management;

CREATE TABLE IF NOT EXISTS students (
    id INT NOT NULL AUTO_INCREMENT,
    owner_id VARCHAR(64) NOT NULL DEFAULT '',
    name VARCHAR(100) DEFAULT NULL,
    roll_no VARCHAR(20) DEFAULT NULL,
    branch VARCHAR(50) DEFAULT NULL,
    email VARCHAR(100) DEFAULT NULL,
    phone VARCHAR(15) DEFAULT NULL,
    PRIMARY KEY (id),
    INDEX idx_students_owner_id (owner_id)
);
```

### 2. Create and Activate a Virtual Environment

On **Windows (PowerShell)**:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

On **macOS / Linux**:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables (`.env`)

Copy `.env.example` to `.env` (if `.env` does not already exist) and update it with your MySQL credentials:

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password_here
DB_NAME=student_management
SECRET_KEY=change-this-to-a-random-secret-key
FLASK_DEBUG=True
```

> **Note:** Never commit your `.env` file to GitHub. It is already listed in `.gitignore`.

### 5. Run the Application

```bash
python app.py
```

Open your browser and go to:

```text
http://127.0.0.1:5000
```
