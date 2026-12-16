import json
import os
import pickle

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from ml_utils import clean_text

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGES_DIR = os.path.join(BASE_DIR, "static", "images")
METRICS_PATH = os.path.join(BASE_DIR, "model_metrics.json")


# Load dataset.csv with Pandas and apply NLTK text cleaning to each row.
def load_cleaned_dataset():
    data = pd.read_csv(os.path.join(BASE_DIR, "dataset.csv"))
    data["cleaned"] = data["complaint"].apply(clean_text)
    return data


# Train Logistic Regression, Naive Bayes, and Linear SVM and return results.
def train_and_compare(X_train, X_test, y_train, y_test):
    candidates = {
        "Logistic Regression": LogisticRegression(max_iter=1000),
        "Multinomial Naive Bayes": MultinomialNB(),
        "Linear SVM": LinearSVC(random_state=42),
    }
    pipelines = {}
    scores = {}
    for name, clf in candidates.items():
        pipe = Pipeline([("tfidf", TfidfVectorizer()), ("classifier", clf)])
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)
        pipelines[name] = pipe
        scores[name] = round(float(accuracy_score(y_test, preds)) * 100, 2)
    return pipelines, scores


# Save confusion matrix, model comparison, and per-category metric PNG charts.
def save_evaluation_charts(y_test, preds, class_names, report, model_scores):
    os.makedirs(IMAGES_DIR, exist_ok=True)
    plt.rcParams["axes.facecolor"] = "#FFFFFF"
    plt.rcParams["figure.facecolor"] = "#F6F8F5"

    # 1. Confusion Matrix heatmap
    cm = confusion_matrix(y_test, preds, labels=class_names)
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    sns.heatmap(cm, annot=True, fmt="d", cmap="Greens", xticklabels=class_names, yticklabels=class_names, ax=ax)
    ax.set_title("Logistic Regression Confusion Matrix", color="#14201A", pad=12)
    ax.set_xlabel("Predicted Category", color="#14201A")
    ax.set_ylabel("Actual Category", color="#14201A")
    plt.xticks(rotation=30, ha="right", fontsize=8)
    plt.yticks(rotation=0, fontsize=8)
    plt.tight_layout()
    fig.savefig(os.path.join(IMAGES_DIR, "confusion_matrix.png"), dpi=140)
    plt.close(fig)

    # 2. Model accuracy comparison bar chart
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    names = list(model_scores.keys())
    vals = np.array(list(model_scores.values()))
    colors = ["#14532D" if n == "Logistic Regression" else "#8FB99C" for n in names]
    bars = ax.bar(names, vals, color=colors, edgecolor="#14201A", linewidth=0.8)
    ax.set_ylim(0, 105)
    ax.set_ylabel("Accuracy (%)", color="#14201A")
    ax.set_title("Model Comparison (Primary vs Comparison)", color="#14201A")
    for bar, val in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 2, f"{val:.1f}%", ha="center", fontsize=9)
    plt.tight_layout()
    fig.savefig(os.path.join(IMAGES_DIR, "model_comparison.png"), dpi=140)
    plt.close(fig)

    # 3. Per-category F1 score chart
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    f1_vals = [round(report[c]["f1-score"] * 100, 1) for c in class_names]
    y_pos = np.arange(len(class_names))
    ax.barh(y_pos, f1_vals, color="#14532D", edgecolor="#0E3B2B")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(class_names, fontsize=9)
    ax.set_xlim(0, 105)
    ax.set_xlabel("F1 Score (%)", color="#14201A")
    ax.set_title("Per-Category F1 Score (Logistic Regression)", color="#14201A")
    plt.tight_layout()
    fig.savefig(os.path.join(IMAGES_DIR, "category_metrics.png"), dpi=140)
    plt.close(fig)


# Train the primary model, save pickle and metrics JSON, and generate charts.
def run_training():
    data = load_cleaned_dataset()
    X_train, X_test, y_train, y_test = train_test_split(
        data["cleaned"], data["category"], test_size=0.25, random_state=42, stratify=data["category"]
    )
    pipelines, model_scores = train_and_compare(X_train, X_test, y_train, y_test)
    primary_model = pipelines["Logistic Regression"]
    preds = primary_model.predict(X_test)
    class_names = sorted(data["category"].unique().tolist())
    report = classification_report(y_test, preds, zero_division=0, output_dict=True)

    with open(os.path.join(BASE_DIR, "complaint_model.pkl"), "wb") as model_file:
        pickle.dump(primary_model, model_file)

    save_evaluation_charts(y_test, preds, class_names, report, model_scores)

    summary = {
        "total_samples": int(len(data)),
        "test_samples": int(len(X_test)),
        "primary_model": "Logistic Regression",
        "model_scores": model_scores,
        "per_class": [
            {
                "category": cls,
                "precision": round(report[cls]["precision"] * 100, 1),
                "recall": round(report[cls]["recall"] * 100, 1),
                "f1": round(report[cls]["f1-score"] * 100, 1),
                "support": int(report[cls]["support"]),
            }
            for cls in class_names
        ],
    }
    with open(METRICS_PATH, "w", encoding="utf-8") as mf:
        json.dump(summary, mf, indent=2)

    print("Training complete:", model_scores)
    sample = clean_text("Wi-Fi not working in hostel block B since two days")
    print("Acceptance sample prediction:", primary_model.predict([sample])[0])


if __name__ == "__main__":
    run_training()
