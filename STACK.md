# Tech Stack Mapping

Every technology actually used in this project and the exact file(s) where it appears:

| Technology | How It Is Used | Exact File(s) |
| :--- | :--- | :--- |
| **Python 3** | Backend web server, database helpers, ML pipeline, escalation logic, and tests | `app.py`, `admin_routes.py`, `auth.py`, `db.py`, `ml_utils.py`, `train_model.py`, `escalation.py`, `complaints_helper.py`, `migrate.py`, `seed.py` |
| **Flask** | Routing, Jinja2 HTML templates, session authentication, flash messages, Blueprints, and `/api/complaints` | `app.py`, `admin_routes.py`, `auth.py` |
| **Werkzeug** (bundled with Flask) | Secure password hashing (`generate_password_hash`, `check_password_hash`) | `auth.py`, `seed.py` |
| **HTML & CSS** | Server-rendered Jinja2 templates, sidebar layout, tables, and `#F6F8F5` / `#14532D` stylesheet | `templates/*.html`, `static/css/style.css` |
| **SQLite (`sqlite3`)** | Built-in relational storage for `complaints`, `users`, `escalation_log`, and `settings` | `db.py`, `migrate.py`, `escalation.py`, `complaints_helper.py`, `auth.py`, `seed.py` |
| **Scikit-learn** | `TfidfVectorizer`, `LogisticRegression` (primary), `MultinomialNB` & `LinearSVC` (comparison), `train_test_split`, metrics | `train_model.py`, `ml_utils.py` |
| **NLTK** | Text cleaning (`word_tokenize` and English `stopwords`) | `ml_utils.py`, `train_model.py` |
| **Pandas & NumPy** | Reading `dataset.csv` and building numeric chart arrays | `train_model.py` |
| **Matplotlib & Seaborn** | Generating saved evaluation PNG charts (`confusion_matrix.png`, `model_comparison.png`, `category_metrics.png`) | `train_model.py`, `templates/evaluation.html` |
