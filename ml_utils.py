import os
import pickle
import re

import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "complaint_model.pkl")

for _nltk_dir in (os.path.join(BASE_DIR, "nltk_data"), "/tmp/nltk_data"):
    if _nltk_dir not in nltk.data.path:
        nltk.data.path.insert(0, _nltk_dir)

# Department mapping for the 7 complaint categories.
DEPARTMENTS = {
    "Electrical": "Electrical Maintenance",
    "Plumbing": "Plumbing/Maintenance",
    "Internet/Wi-Fi": "IT Support",
    "Hostel": "Hostel Administration",
    "Academic/Administrative": "Academic Office",
    "Cleanliness": "Housekeeping",
    "Infrastructure": "Facilities/Maintenance",
}


# Ensure required NLTK corpora exist locally or download them into ./nltk_data.
def get_stopwords():
    try:
        nltk.data.find("tokenizers/punkt_tab")
        return set(stopwords.words("english"))
    except LookupError:
        target_dir = os.path.join(BASE_DIR, "nltk_data")
        try:
            os.makedirs(target_dir, exist_ok=True)
        except OSError:
            target_dir = "/tmp/nltk_data"
            os.makedirs(target_dir, exist_ok=True)
        if target_dir not in nltk.data.path:
            nltk.data.path.insert(0, target_dir)
        for pkg in ("stopwords", "punkt", "punkt_tab"):
            nltk.download(pkg, download_dir=target_dir, quiet=True)
        return set(stopwords.words("english"))


STOP_WORDS = get_stopwords()


# Clean complaint text using lowercase, NLTK tokenization, and stopword removal.
def clean_text(text):
    lowered = (text or "").lower()
    no_noise = re.sub(r"[^a-z0-9\s]", " ", lowered)
    tokens = word_tokenize(no_noise)
    kept = [tok for tok in tokens if tok.isalpha() and tok not in STOP_WORDS]
    return " ".join(kept)


# Assign priority level using the required urgency keyword rules.
def assign_priority(description):
    text = (description or "").lower()
    high_words = ["emergency", "fire", "flooding", "unsafe", "exposed wire"]
    medium_words = ["not working", "repeated issue", "significant inconvenience"]
    if any(word in text for word in high_words):
        return "High"
    if any(word in text for word in medium_words):
        return "Medium"
    return "Low"


# Return the exact keyword rule that determined a complaint's priority.
def get_priority_rule(description):
    text = (description or "").lower()
    for word in ["emergency", "fire", "flooding", "unsafe", "exposed wire"]:
        if word in text:
            return f"Matched High keyword: '{word}'"
    for word in ["not working", "repeated issue", "significant inconvenience"]:
        if word in text:
            return f"Matched Medium keyword: '{word}'"
    return "No urgency keyword matched (Low)"


# Load the trained scikit-learn complaint classification pipeline from disk.
def load_model():
    with open(MODEL_PATH, "rb") as model_file:
        return pickle.load(model_file)


# Predict category, probabilities, cleaned words, priority, and department.
def predict_details(model, description):
    raw_text = (description or "").strip()
    cleaned = clean_text(raw_text)
    model_input = cleaned if cleaned else raw_text.lower()
    category = model.predict([model_input])[0]
    probs = model.predict_proba([model_input])[0]
    classes = list(model.classes_)
    prob_list = [
        {"category": cls, "percent": round(float(prob) * 100, 1)}
        for cls, prob in sorted(zip(classes, probs), key=lambda x: x[1], reverse=True)
    ]
    priority = assign_priority(raw_text)
    return {
        "category": category,
        "confidence": round(float(max(probs)) * 100, 1),
        "cleaned_words": cleaned.split() if cleaned else [],
        "probabilities": prob_list,
        "priority": priority,
        "priority_rule": get_priority_rule(raw_text),
        "department": DEPARTMENTS[category],
    }
