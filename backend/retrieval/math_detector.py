"""
Math Query Detector
-------------------
Classifies whether a query is math-related, identifies its topic,
and detects word problems. Used to gate and tune the HyDE pipeline.
"""

import re


MATH_TOPICS = {
    "calculus": [
        "derivative", "integral", "limit", "differentiation", "integration",
        "fundamental theorem of calculus", "ftc", "antiderivative",
        "riemann", "chain rule", "product rule", "quotient rule",
        "partial derivative", "continuity", "differentiable",
        "d/dx", "dy/dx", "∫", "lim", "taylor", "maclaurin",
    ],
    "algebra": [
        "equation", "polynomial", "quadratic", "linear equation",
        "system of equations", "factor", "expand", "simplify",
        "solve for", "roots", "zeros", "coefficient", "exponent",
        "binomial", "matrix", "determinant", "eigenvalue",
    ],
    "geometry": [
        "angle", "triangle", "circle", "perpendicular", "parallel",
        "congruent", "similar", "area", "perimeter", "volume",
        "pythagorean", "slope", "distance formula", "midpoint",
    ],
    "probability": [
        "probability", "random variable", "distribution", "expectation",
        "variance", "normal distribution", "binomial distribution",
        "bayes", "conditional probability", "sample space",
    ],
    "statistics": [
        "mean", "median", "mode", "average", "standard deviation",
        "regression", "correlation", "hypothesis test", "p-value",
        "confidence interval", "z-score", "t-test",
    ],
    "discrete_math": [
        "combinatorics", "permutation", "combination", "graph theory",
        "recursion", "induction", "set theory", "boolean", "bijection",
        "modular arithmetic",
    ],
    "number_theory": [
        "prime", "divisibility", "gcd", "lcm", "modulo",
        "congruence", "fermat", "euler", "chinese remainder",
        "integer", "natural number",
    ],
    "linear_algebra": [
        "matrix multiplication", "transpose", "inverse matrix",
        "rank", "null space", "linear transformation", "basis",
        "span", "orthogonal", "gram-schmidt", "singular value",
    ],
}

MATH_SIGNALS = [
    r"\b(prove|proof|theorem|lemma|corollary|proposition)\b",
    r"\b(solve|calculate|compute|evaluate|simplify|find)\b",
    r"\b(formula|equation|expression|function|graph)\b",
    r"[=<>≤≥≠±×÷√∞∈∉⊂⊃∪∩∀∃∑∏∫∂∇]",
    r"\b\d+\s*[\+\-\*\/\^]\s*\d+\b",
    r"\$[^\$]+\$",
    r"\\(frac|int|sum|lim|infty|sqrt|partial)",
    r"\b(dx|dy|dz|dt)\b",
    r"\bf\s*\(\s*x\s*\)",
]

WORD_PROBLEM_SIGNALS = [
    r"\$\d+",
    r"\d+\s*(dollars?|cents?|hours?|days?|weeks?|miles?|km|kg|pounds?|liters?|items?|apples?|flowers?|people|students?)",
    r"\b(how much|how many|total|altogether|in all|per hour|per day|per week)\b",
    r"\b(earns?|makes?|pays?|costs?|spends?|saves?|buys?|sells?|planted|has)\b",
    r"\b(more than|less than|twice|half|double|triple|%|percent|overtime|times as many)\b",
    r"\b(each|every|per|rate|wage|salary|price|discount|tax|tip)\b",
    r"\b(if she|if he|if they|he has|she has|they have|there are|there were)\b",
]


class MathQueryDetector:

    @staticmethod
    def is_math_query(query: str) -> bool:
        text = query.lower()
        for keywords in MATH_TOPICS.values():
            if any(kw in text for kw in keywords):
                return True
        for pattern in MATH_SIGNALS:
            if re.search(pattern, query, re.IGNORECASE):
                return True
        return False

    @staticmethod
    def is_word_problem(query: str) -> bool:
        matches = sum(
            1 for p in WORD_PROBLEM_SIGNALS
            if re.search(p, query, re.IGNORECASE)
        )
        return matches >= 2

    @staticmethod
    def detect_topic(query: str) -> str:
        text = query.lower()
        scores = {}
        for topic, keywords in MATH_TOPICS.items():
            score = sum(1 for kw in keywords if kw in text)
            if score > 0:
                scores[topic] = score
        return max(scores, key=scores.get) if scores else "general"

    @staticmethod
    def get_query_metadata(query: str) -> dict:
        is_word = MathQueryDetector.is_word_problem(query)
        is_math = MathQueryDetector.is_math_query(query) or is_word
        topic = MathQueryDetector.detect_topic(query) if is_math else "general"

        text = query.lower()
        if is_word:
            qtype = "word_problem"
        elif any(w in text for w in ["prove", "proof", "show that", "derive"]):
            qtype = "proof"
        elif any(w in text for w in ["solve", "calculate", "compute", "evaluate", "find"]):
            qtype = "computation"
        elif any(w in text for w in ["what is", "define", "explain", "describe"]):
            qtype = "concept"
        elif any(w in text for w in ["when", "why", "how"]):
            qtype = "explanation"
        else:
            qtype = "general"

        return {
            "is_math":        is_math,
            "is_word_problem": is_word,
            "topic":          topic,
            "query_type":     qtype,
        }
