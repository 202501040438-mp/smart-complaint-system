# Smart Complaint Classification and Resolution System

A Flask + SQLite campus complaint system powered by NLTK text cleaning, TF-IDF + Logistic Regression classification, role-based portals (Student, Staff, Admin), and an automatic **Escalation Clock** so no complaint is ignored.

## Setup & Run

1. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
2. **Train the model & generate evaluation charts:**
   ```powershell
   python train_model.py
   ```
3. **Run database migration & seed staff accounts:**
   ```powershell
   python migrate.py
   python seed.py
   ```
4. **Start the application:**
   ```powershell
   python app.py
   ```
   Open `http://127.0.0.1:5000/`.
