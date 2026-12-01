import re
import time
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.metrics import accuracy_score, precision_recall_fscore_support

# Ajusta la ruta a tu CSV descargado por scripts/download_public_phishing.py
CSV_PATH = "Phishing_Email.csv"

df = pd.read_csv(CSV_PATH)
text_col = [c for c in df.columns if "text" in c.lower()][0]
label_col = [c for c in df.columns if "type" in c.lower() or "label" in c.lower()][0]

# Preprocesamiento idéntico al reportado en Materiales y métodos
df = df[[text_col, label_col]].dropna()
df = df[df[label_col].isin(["Safe Email", "Phishing Email"])].copy()
df["clean_text"] = (
    df[text_col]
    .astype(str)
    .apply(lambda s: re.sub(r"\s+", " ", s).strip()[:5000])
)
df = df[df["clean_text"].str.len() >= 40].copy()
df["dedup_key"] = df["clean_text"].str.lower()
df = df.drop_duplicates(subset=["dedup_key"]).reset_index(drop=True)
df["y"] = (df[label_col] == "Phishing Email").astype(int)

X_dev, X_test, y_dev, y_test = train_test_split(
    df["clean_text"].values,
    df["y"].values,
    test_size=0.20,
    stratify=df["y"].values,
    random_state=42,
)

vec_params = {
    "token_pattern": r"(?u)\b\w\w+\b",
    "min_df": 2,
    "max_features": 20000,
}

models = [
    ("Naive Bayes Multinomial (α=0,1)", CountVectorizer(**vec_params), MultinomialNB(alpha=0.1)),
    ("TF-IDF + Regresión Logística", TfidfVectorizer(**vec_params), LogisticRegression(max_iter=1000, random_state=42)),
    ("TF-IDF + LinearSVC", TfidfVectorizer(**vec_params), LinearSVC(random_state=42)),
]

print("| Modelo | Exactitud | Precisión macro | Sensibilidad macro | F1 macro | Ajuste (s) | Inferencia media (ms) |")
print("| :--- | :---: | :---: | :---: | :---: | :---: | :---: |")

for name, vectorizer, clf in models:
    t0 = time.perf_counter()
    X_dev_vec = vectorizer.fit_transform(X_dev)
    clf.fit(X_dev_vec, y_dev)
    fit_s = time.perf_counter() - t0

    X_test_vec = vectorizer.transform(X_test)
    t1 = time.perf_counter()
    y_pred = clf.predict(X_test_vec)
    inf_ms = ((time.perf_counter() - t1) / len(X_test)) * 1000

    acc = accuracy_score(y_test, y_pred)
    p, r, f1, _ = precision_recall_fscore_support(y_test, y_pred, average="macro", zero_division=0)
    print(f"| {name} | {acc:.4f} | {p:.4f} | {r:.4f} | {f1:.4f} | {fit_s:.3f} | {inf_ms:.4f} |")
