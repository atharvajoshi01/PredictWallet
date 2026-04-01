"""
Transaction categorizer using LightGBM.

Classifies bank transaction descriptions into 15 spending categories.
Uses TF-IDF text features + amount + temporal features.
"""

import os
import pickle
import numpy as np
from typing import Optional
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import LabelEncoder
import lightgbm as lgb

from ..core.schemas import Category
from ..core.config import settings


# All 15 categories
CATEGORIES = [c.value for c in Category]

# Keywords strongly associated with each category (for training data augmentation)
CATEGORY_KEYWORDS = {
    Category.RENT_MORTGAGE.value: ["rent", "mortgage", "apt", "lease", "landlord", "housing"],
    Category.FOOD_DINING.value: ["restaurant", "pizza", "burger", "chipotle", "mcdonald", "starbucks",
                                  "taco", "sushi", "uber eats", "doordash", "grubhub", "dining"],
    Category.GROCERIES.value: ["walmart", "trader joe", "whole foods", "kroger", "costco", "aldi",
                                "grocery", "safeway", "target grocery", "food mart"],
    Category.TRANSPORT.value: ["gas", "shell", "bp", "chevron", "uber", "lyft", "parking",
                                "toll", "mta", "subway", "auto repair"],
    Category.MEDICAL_HEALTH.value: ["pharmacy", "cvs", "walgreens", "doctor", "hospital", "medical",
                                     "dental", "urgent care", "health", "copay", "lab"],
    Category.UTILITIES.value: ["electric", "gas bill", "water", "internet", "spectrum", "comcast",
                                "t-mobile", "verizon", "att", "utility"],
    Category.ENTERTAINMENT.value: ["netflix", "hulu", "movie", "theatre", "concert", "spotify",
                                    "steam", "gaming", "amc", "airbnb", "hotel", "airline"],
    Category.SHOPPING.value: ["amazon", "target", "best buy", "nike", "walmart", "tj maxx",
                               "etsy", "h&m", "zara", "shopping"],
    Category.INSURANCE.value: ["insurance", "geico", "state farm", "allstate", "progressive",
                                "blue cross", "metlife", "premium"],
    Category.EDUCATION.value: ["tuition", "university", "college", "coursera", "udemy",
                                "student loan", "textbook", "school"],
    Category.INCOME_SALARY.value: ["deposit", "payroll", "salary", "direct dep", "ach credit",
                                    "income", "wage", "compensation"],
    Category.FREELANCE.value: ["freelance", "consulting", "contract pay", "1099", "side gig",
                                "fiverr", "upwork"],
    Category.SUBSCRIPTIONS.value: ["subscription", "monthly fee", "annual fee", "membership",
                                    "gym", "adobe", "github", "icloud", "chatgpt"],
    Category.TRANSFER.value: ["transfer", "xfer", "venmo", "zelle", "paypal", "wire",
                               "moved to", "moved from"],
    Category.OTHER.value: ["miscellaneous", "other", "fee", "charge", "atm"],
}


class TransactionCategorizer:
    """LightGBM-based transaction categorizer."""

    def __init__(self, model_path: Optional[str] = None):
        self.model: Optional[lgb.LGBMClassifier] = None
        self.vectorizer: Optional[TfidfVectorizer] = None
        self.label_encoder: Optional[LabelEncoder] = None
        self.model_path = model_path or os.path.join(settings.MODEL_DIR, "categorizer")
        self._is_trained = False

    @property
    def is_trained(self) -> bool:
        return self._is_trained

    def train(self, descriptions: list[str], categories: list[str]):
        """
        Train the categorizer on labeled transaction data.

        Args:
            descriptions: List of transaction description strings.
            categories: List of category labels corresponding to descriptions.
        """
        # Initialize components
        self.vectorizer = TfidfVectorizer(
            max_features=5000,
            ngram_range=(1, 2),
            lowercase=True,
            strip_accents="unicode",
        )
        self.label_encoder = LabelEncoder()

        # Fit TF-IDF
        X_text = self.vectorizer.fit_transform(descriptions)

        # Encode labels
        y = self.label_encoder.fit_transform(categories)

        # Train LightGBM
        self.model = lgb.LGBMClassifier(
            n_estimators=200,
            max_depth=6,
            learning_rate=0.1,
            num_leaves=31,
            min_child_samples=5,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            verbose=-1,
            force_col_wise=True,
        )
        self.model.fit(X_text.toarray(), y)
        self._is_trained = True

    def train_from_keywords(self):
        """
        Train using keyword-based synthetic training data.
        Useful for bootstrapping when no labeled transaction data exists.
        """
        descriptions = []
        categories = []

        for category, keywords in CATEGORY_KEYWORDS.items():
            for kw in keywords:
                # Generate variations
                descriptions.extend([
                    kw,
                    kw.upper(),
                    f"POS {kw}",
                    f"PURCHASE {kw}",
                    f"DEBIT {kw}",
                    f"{kw} #1234",
                    f"ONLINE {kw}",
                    f"{kw} store",
                    f"{kw} payment",
                ])
                categories.extend([category] * 9)

        self.train(descriptions, categories)

    def predict(self, descriptions: list[str]) -> list[tuple[str, float]]:
        """
        Predict categories for transaction descriptions.

        Args:
            descriptions: List of transaction description strings.

        Returns:
            List of (category_name, confidence_score) tuples.
        """
        if not self._is_trained:
            # Auto-train from keywords if no model loaded
            self.train_from_keywords()

        X_text = self.vectorizer.transform(descriptions)
        probas = self.model.predict_proba(X_text.toarray())
        predictions = self.model.predict(X_text.toarray())

        results = []
        for pred_idx, proba in zip(predictions, probas):
            category = self.label_encoder.inverse_transform([pred_idx])[0]
            confidence = float(np.max(proba))
            results.append((category, round(confidence, 4)))

        return results

    def save(self):
        """Save model, vectorizer, and label encoder to disk."""
        os.makedirs(self.model_path, exist_ok=True)
        with open(os.path.join(self.model_path, "model.pkl"), "wb") as f:
            pickle.dump(self.model, f)
        with open(os.path.join(self.model_path, "vectorizer.pkl"), "wb") as f:
            pickle.dump(self.vectorizer, f)
        with open(os.path.join(self.model_path, "label_encoder.pkl"), "wb") as f:
            pickle.dump(self.label_encoder, f)

    def load(self) -> bool:
        """Load model from disk. Returns True if successful."""
        model_file = os.path.join(self.model_path, "model.pkl")
        if not os.path.exists(model_file):
            return False
        try:
            with open(os.path.join(self.model_path, "model.pkl"), "rb") as f:
                self.model = pickle.load(f)
            with open(os.path.join(self.model_path, "vectorizer.pkl"), "rb") as f:
                self.vectorizer = pickle.load(f)
            with open(os.path.join(self.model_path, "label_encoder.pkl"), "rb") as f:
                self.label_encoder = pickle.load(f)
            self._is_trained = True
            return True
        except Exception:
            return False


# Singleton instance
_categorizer: Optional[TransactionCategorizer] = None


def get_categorizer() -> TransactionCategorizer:
    """Get or create the singleton categorizer instance."""
    global _categorizer
    if _categorizer is None:
        _categorizer = TransactionCategorizer()
        if not _categorizer.load():
            _categorizer.train_from_keywords()
            _categorizer.save()
    return _categorizer
