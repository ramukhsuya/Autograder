# Autograder — AI-Powered Assignment Grading

An automated short-answer grading web application built with **Flask**, **MongoDB**, and the **Google GenAI SDK (`gemini-2.5-flash`)**. Teachers can create classrooms and assignments (via text or PDF), and students receive instant, deterministic rubric-based scores, feedback, strengths, and areas for improvement.

---
## Live Demo
**[Autograder Live App](https://autograder-wobe.onrender.com)**

> **Note:** Hosted on Render's free tier—the first load after inactivity may take 30–50 seconds to wake up.

### Demo Credentials (Pre-seeded with a graded DBMS assignment)
* **Teacher Account:** xyz / wer4_!g45
* **Student Account:**  studentdemo / g3?_p5t@r

## Key Features

- **Role-Based Classrooms:** Teachers generate a unique 6-character classroom code on signup; students join using that code.
- **Text & PDF Support:** Supports both direct text entry and PDF uploads for questions, model answers, and student submissions (extracted via `PyMuPDF`).
- **Structured Rubric Grading:** Uses Gemini structured JSON outputs (`temperature=0.0`) with deterministic Python-side score clamping and reconciliation.
- **Quantitative Evaluation Harness:** Includes a reproducible benchmark suite (`eval/run_eval.py`, `eval/analyze.py`) evaluated against the Mohler Computer Science short-answer dataset.

---

## Evaluation Benchmark (Mohler CS Dataset)

Evaluated on a **100-sample held-out stratified test set** (rescaled to a 0–10 integer scale, disjoint from the 25-sample development set used for prompt calibration). Full per-sample results are committed in `eval/results_test_100.json`.

| Metric | Held-Out Test Set ($n = 100$) | Development Set ($n = 25$) |
| :--- | :---: | :---: |
| **QWK (AI vs. Human Avg)** | **`0.7648`** | `0.8701` |
| **Inter-Grader Agreement (Human–Human QWK)** | `0.4024` | `0.5808` |
| **MAE** | **`1.57 marks`** | `1.08 marks` |
| **±1-Point Agreement** | **`57.0%`** | `68.0%` |

---

## Tech Stack

- **Backend:** Python, Flask, PyMongo, Bcrypt
- **Database:** MongoDB
- **AI & PDF Processing:** `google-genai` (`gemini-2.5-flash`), `PyMuPDF`
- **Evaluation:** `scikit-learn` (Quadratic Weighted Kappa)

---

## Getting Started

### 1. Clone the Repository

```bash
git clone [https://github.com/ramukhsuya/Autograder.git](https://github.com/ramukhsuya/Autograder.git)
cd Autograder
```

### 2. Set Up Virtual Environment & Dependencies

```bash
python -m venv venv
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# macOS / Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the project root:

```env
MONGO_URL=<your-mongodb-connection-string>
GEMINI_API_KEY=<your-gemini-api-key>
```

Ensure your MongoDB service is running (or provide a MongoDB Atlas URI).

### 4. Run the Application

```bash
python app.py
```

Open `http://127.0.0.1:8080` in your browser.

### 5. Run the Evaluation Suite (Optional)

```bash
python eval/run_eval.py
python eval/analyze.py
```

---

## How It Works

### Teacher Flow
1. **Sign Up as a Teacher** — Automatically creates a classroom with a unique 6-character code.
2. **Add Assignments** — Enter questions with marks and model answers (or upload PDFs).
3. **Share Classroom Code** — Distribute the code so students can join and submit work.

### Student Flow
1. **Sign Up as a Student** — Join a classroom using the teacher's code.
2. **Submit Answers** — Submit text or PDF answers for instant AI grading.
3. **View Feedback** — Review the total score, criterion-by-criterion rubric breakdown, strengths, and areas for improvement.

### Question / Answer Format

```text
Q1. First question (x marks)
Q2. Second question (y marks)
```

```text
Q1. Answer for first question
Q2. Answer for second question
```