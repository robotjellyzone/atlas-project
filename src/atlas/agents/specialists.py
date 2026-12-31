from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, norm
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from atlas.analytics.kpis import aggregate_orders, compare_segments, period_windows
from atlas.config import MIN_SAMPLE_SIZE, RAG_BACKEND
from atlas.data.load import load_review_documents


class DataAnalystAgent:
    """Computes order, commercial, delivery and customer KPIs from Olist order facts."""
    name = "data_analyst"

    def run(self, df: pd.DataFrame, window_days: int = 30) -> dict:
        previous, current, start, end = period_windows(df, window_days)
        return {
            "agent": self.name,
            "current": aggregate_orders(current),
            "previous": aggregate_orders(previous),
            "period": {"current_start": start.date().isoformat(), "current_end": end.date().isoformat()},
            "segments_by_dimension": {
                dimension: compare_segments(df, window_days, dimension, limit=10)
                for dimension in ["customer_state", "primary_product_category", "primary_payment_type"]
            },
        }


class StatisticsAgent:
    """Exploratory tests on order-level operational outcomes; not causal inference."""
    name = "statistics_agent"

    @staticmethod
    def _two_proportion_test(success_a: int, total_a: int, success_b: int, total_b: int) -> dict:
        if total_a <= 0 or total_b <= 0:
            return {"z_score": None, "p_value": None, "ci_95_difference": [None, None], "significant": False,
                    "n_previous": total_a, "n_current": total_b}
        p_a, p_b = success_a / total_a, success_b / total_b
        pooled = (success_a + success_b) / (total_a + total_b)
        se0 = math.sqrt(max(pooled * (1 - pooled) * (1 / total_a + 1 / total_b), 1e-15))
        z = (p_b - p_a) / se0
        p_value = float(2 * norm.sf(abs(z)))
        se_ci = math.sqrt(max(p_a * (1 - p_a) / total_a + p_b * (1 - p_b) / total_b, 1e-15))
        diff = p_b - p_a
        return {"z_score": round(float(z), 4), "p_value": p_value,
                "ci_95_difference": [round(diff - 1.96 * se_ci, 6), round(diff + 1.96 * se_ci, 6)],
                "significant": p_value < 0.05, "n_previous": total_a, "n_current": total_b,
                "previous_rate": p_a, "current_rate": p_b}

    @staticmethod
    def _mann_whitney(previous: pd.Series, current: pd.Series) -> dict:
        a = pd.to_numeric(previous, errors="coerce").dropna()
        b = pd.to_numeric(current, errors="coerce").dropna()
        if len(a) < 2 or len(b) < 2:
            return {"u_statistic": None, "p_value": None, "significant": False,
                    "n_previous": len(a), "n_current": len(b)}
        result = mannwhitneyu(a, b, alternative="two-sided")
        return {"u_statistic": round(float(result.statistic), 3), "p_value": float(result.pvalue),
                "significant": bool(result.pvalue < 0.05), "n_previous": len(a),
                "n_current": len(b), "previous_median": float(a.median()),
                "current_median": float(b.median())}

    def run(self, df: pd.DataFrame, window_days: int = 30) -> dict:
        previous, current, _, _ = period_windows(df, window_days)
        old, new = aggregate_orders(previous), aggregate_orders(current)
        old_late = old["late_delivered_orders"]
        new_late = new["late_delivered_orders"]
        late_test = self._two_proportion_test(
            old_late, old["eligible_delivered_orders"],
            new_late, new["eligible_delivered_orders"],
        )
        cancel_test = self._two_proportion_test(
            old["cancelled_or_unavailable_orders"], old["orders"],
            new["cancelled_or_unavailable_orders"], new["orders"],
        )
        review_test = self._mann_whitney(previous["avg_review_score"], current["avg_review_score"])
        delivery_test = self._mann_whitney(previous["delivery_days"], current["delivery_days"])
        return {
            "agent": self.name,
            "late_delivery_test": late_test,
            "cancellation_test": cancel_test,
            "review_score_test": review_test,
            "delivery_time_test": delivery_test,
            "interpretation": (
                "Exploratory observational comparisons between historical time windows. "
                "Repeated customers and temporal dependence may violate independent-observation assumptions; "
                "these tests do not establish causal effects."
            ),
        }


class MLInvestigationAgent:
    """Fits IsolationForest on historical daily Olist operational metrics."""
    name = "ml_investigation_agent"

    def run(self, df: pd.DataFrame, window_days: int = 30) -> dict:
        _previous, current, _, _ = period_windows(df, window_days)
        work = df.copy()
        work["purchase_date"] = pd.to_datetime(work["purchase_date"], errors="coerce").dt.normalize()
        daily = work.groupby("purchase_date").agg(
            orders=("order_id", "nunique"),
            item_gmv=("item_gmv", "sum"),
            cancellation_rate=("is_cancelled_or_unavailable", "mean"),
            avg_review_score=("avg_review_score", "mean"),
            avg_delivery_days=("delivery_days", "mean"),
            late_delivery_rate=("is_late", "mean"),
        ).reset_index().sort_values("purchase_date")
        features = ["orders", "item_gmv", "cancellation_rate", "avg_review_score", "avg_delivery_days", "late_delivery_rate"]
        daily[features] = daily[features].replace([float("inf"), float("-inf")], np.nan)
        train_end = pd.Timestamp(current["purchase_date"].min()).normalize()
        train = daily[daily["purchase_date"] < train_end].copy()
        recent = daily[daily["purchase_date"] >= train_end].copy()
        anomalies: list[dict] = []
        method = "Insufficient historical daily observations for IsolationForest."
        if len(train) >= 30 and not recent.empty:
            medians = train[features].median().fillna(0)
            train_x = train[features].fillna(medians)
            recent_x = recent[features].fillna(medians)
            model = IsolationForest(n_estimators=200, contamination=0.03, random_state=42)
            model.fit(train_x)
            labels = model.predict(recent_x)
            scores = model.decision_function(recent_x)
            for (_, row), label, score in zip(recent.iterrows(), labels, scores):
                if int(label) == -1:
                    anomalies.append({
                        "date": pd.Timestamp(row["purchase_date"]).date().isoformat(),
                        "anomaly_score": round(float(score), 5),
                        **{feature: (None if pd.isna(row[feature]) else float(row[feature])) for feature in features},
                    })
            method = "IsolationForest trained on historical daily order, GMV, cancellation, review and delivery metrics."
        else:
            method = "Historical sample too small for IsolationForest; no model-based anomaly claims are made."
        return {
            "agent": self.name,
            "detected_anomalies": anomalies,
            "training_days": len(train),
            "evaluated_days": len(recent),
            "method": method,
            "warning": "An anomaly is an unusual observation, not an identified root cause.",
        }


class KnowledgeAgent:
    """Retrieves evidence from actual Olist customer review text, not fabricated incidents."""
    name = "knowledge_agent"

    def __init__(self):
        self._qdrant_agent = None

    def run(self, query: str, review_documents: pd.DataFrame | None = None, top_k: int = 5) -> dict:
        if not 1 <= int(top_k) <= 10:
            raise ValueError("top_k must be between 1 and 10")
        docs = review_documents if review_documents is not None else load_review_documents()
        if docs.empty:
            return {"agent": self.name, "matches": [], "retrieval_method": "No review text available."}
        if RAG_BACKEND == "qdrant":
            from atlas.agents.vector_knowledge import QdrantKnowledgeAgent
            if self._qdrant_agent is None:
                self._qdrant_agent = QdrantKnowledgeAgent()
            return self._qdrant_agent.run(query, docs, top_k)
        texts = (
            docs["review_text"].fillna("").astype(str)
            + " " + docs.get("primary_product_category", pd.Series("", index=docs.index)).fillna("").astype(str)
            + " " + docs.get("customer_state", pd.Series("", index=docs.index)).fillna("").astype(str)
        ).tolist()
        # Character n-grams are more tolerant of Portuguese morphology and accents
        # than an English-only stop-word/token configuration.
        vectorizer = TfidfVectorizer(
            analyzer="char_wb", ngram_range=(3, 5), min_df=1, max_features=250_000,
            strip_accents="unicode", sublinear_tf=True,
        )
        matrix = vectorizer.fit_transform(texts + [query])
        scores = cosine_similarity(matrix[-1], matrix[:-1]).ravel()
        order = scores.argsort()[::-1][:top_k]
        matches = []
        for idx in order:
            if scores[idx] <= 0:
                continue
            row = docs.iloc[int(idx)]
            matches.append({
                "review_id": str(row.get("review_id", "")),
                "order_id": str(row.get("order_id", "")),
                "review_text": str(row.get("review_text", ""))[:1200],
                "review_score": None if pd.isna(row.get("review_score")) else float(row.get("review_score")),
                "purchase_date": str(row.get("purchase_date", "")),
                "customer_state": str(row.get("customer_state", "")),
                "product_category": str(row.get("primary_product_category", "")),
                "delivery_delay_days": None if pd.isna(row.get("delivery_delay_days")) else float(row.get("delivery_delay_days")),
                "similarity": round(float(scores[idx]), 4),
            })
        return {
            "agent": self.name,
            "matches": matches,
            "retrieval_method": "TF-IDF character n-gram retrieval over actual Olist review text and order metadata.",
            "language_note": "Olist review comments are largely Portuguese. Multilingual embedding retrieval is recommended for English-language semantic queries.",
        }


class ValidationAgent:
    name = "validation_agent"

    def run(self, data_result: dict, stats_result: dict, ml_result: dict, knowledge_result: dict) -> dict:
        data_ok = isinstance(data_result, dict) and "error" not in data_result
        stats_ok = isinstance(stats_result, dict) and "error" not in stats_result
        ml_ok = isinstance(ml_result, dict) and "error" not in ml_result
        knowledge_ok = isinstance(knowledge_result, dict) and "error" not in knowledge_result
        current_orders = int(data_result.get("current", {}).get("orders", 0)) if data_ok else 0
        previous_orders = int(data_result.get("previous", {}).get("orders", 0)) if data_ok else 0
        late_test = stats_result.get("late_delivery_test", {}) if stats_ok else {}
        checks = {
            "data_agent_completed": data_ok,
            "minimum_order_count": current_orders >= MIN_SAMPLE_SIZE and previous_orders >= MIN_SAMPLE_SIZE,
            "periods_have_orders": current_orders > 0 and previous_orders > 0,
            "delivery_statistics_available": late_test.get("p_value") is not None,
            "ml_investigation_completed": ml_ok,
            "review_retrieval_completed": knowledge_ok and "matches" in knowledge_result,
        }
        passed = all(checks.values())
        return {
            "agent": self.name,
            "passed": passed,
            "checks": checks,
            "warnings": [] if passed else ["One or more validation checks failed; interpret the report cautiously."],
            "causality_warning": (
                "Olist is observational historical order data. Segment differences, review text and temporal patterns "
                "do not prove causes. There are no randomized experiment assignments or production incident logs in this dataset."
            ),
        }
