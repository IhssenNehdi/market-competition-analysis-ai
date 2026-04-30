from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import pandas as pd


# ----------------------------
# Text normalization helpers
# ----------------------------
def _normalize_text(s: Any) -> str:
    """Normalize text for matching."""
    if s is None:
        return ""
    s = str(s)
    s = s.strip().lower()
    return s


# ----------------------------
# Fuzzy scoring backends
# ----------------------------
def _try_import_rapidfuzz():
    try:
        from rapidfuzz import fuzz, process 
        return fuzz, process
    except Exception:
        return None, None


def _fuzzy_search_rapidfuzz(
    query: str,
    choices: Sequence[str],
    top_n: int,
) -> List[Tuple[int, float]]:
    """
    Returns list of (index_in_choices, score 0..100).
    Uses token-based scoring to handle partial/out-of-order words better.
    """
    fuzz, process = _try_import_rapidfuzz()
    if fuzz is None or process is None:
        raise RuntimeError("RapidFuzz not available")

    scorer = fuzz.WRatio 
    results = process.extract(
        query,
        choices,
        scorer=scorer,
        limit=top_n,
    )
    return [(idx, float(score)) for (_, score, idx) in results]


def _fuzzy_search_difflib(
    query: str,
    choices: Sequence[str],
    top_n: int,
) -> List[Tuple[int, float]]:
    """
    Fallback if RapidFuzz isn't installed.
    Returns (index, score 0..100).
    """
    import difflib

    scored: List[Tuple[int, float]] = []
    for i, c in enumerate(choices):
        ratio = difflib.SequenceMatcher(a=query, b=c).ratio()
        scored.append((i, ratio * 100.0))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:top_n]


# ----------------------------
# Main tool-like class
# ----------------------------
@dataclass
class ExcelFuzzySearcher:
    """
    Loads an Excel sheet into a DataFrame and builds a normalized search index
    for fuzzy matching.

    Typical use:
        s = ExcelFuzzySearcher("file.xlsx", sheet_name="Sheet1", text_columns=["Name"])
        s.search("some keyword", top_n=5, min_score=70)
    """
    excel_path: str
    sheet_name: Union[str, int, None] = 0
    text_columns: Optional[List[str]] = None  
    include_columns: Optional[List[str]] = None  
    engine: str = "openpyxl"

    _df: Optional[pd.DataFrame] = None
    _choices: Optional[List[str]] = None  

    def load(self) -> None:
        df = pd.read_excel(self.excel_path, sheet_name=self.sheet_name, engine=self.engine)

        if self.text_columns is None:
            self.text_columns = [df.columns[0]]

        missing = [c for c in self.text_columns if c not in df.columns]
        if missing:
            raise ValueError(f"text_columns not found in Excel: {missing}. Available: {list(df.columns)}")

        joined = []
        for _, row in df.iterrows():
            parts = [_normalize_text(row.get(col, "")) for col in self.text_columns]
            joined.append(" ".join([p for p in parts if p]))

        self._df = df
        self._choices = joined

    @property
    def df(self) -> pd.DataFrame:
        if self._df is None:
            self.load()
        assert self._df is not None
        return self._df

    @property
    def choices(self) -> List[str]:
        if self._choices is None:
            self.load()
        assert self._choices is not None
        return self._choices

    def search(
        self,
        query: str,
        top_n: int = 10,
        min_score: float = 70.0,
        backend: str = "auto",  # "auto" | "rapidfuzz" | "difflib"
    ) -> Dict[str, Any]:
        """
        Returns a JSON-like dict:
          {
            "query": "...",
            "backend": "rapidfuzz"|"difflib",
            "top_n": ...,
            "min_score": ...,
            "matches": [
              {
                "rank": 1,
                "score": 92.5,
                "row_index": 123,
                "match_text": "normalized searchable text",
                "row": { ... selected columns ... }
              }, ...
            ]
          }
        """
        if not query or not str(query).strip():
            return {
                "query": query,
                "backend": None,
                "top_n": top_n,
                "min_score": min_score,
                "matches": [],
                "error": "Empty query",
            }

        q = _normalize_text(query)
        choices = self.choices

        used_backend = backend
        scored: List[Tuple[int, float]]

        if backend == "auto":
            fuzz, process = _try_import_rapidfuzz()
            used_backend = "rapidfuzz" if fuzz is not None else "difflib"

        if used_backend == "rapidfuzz":
            try:
                scored = _fuzzy_search_rapidfuzz(q, choices, top_n=top_n)
            except Exception:
                used_backend = "difflib"
                scored = _fuzzy_search_difflib(q, choices, top_n=top_n)
        elif used_backend == "difflib":
            scored = _fuzzy_search_difflib(q, choices, top_n=top_n)
        else:
            raise ValueError("backend must be one of: auto, rapidfuzz, difflib")

        df = self.df
        matches: List[Dict[str, Any]] = []

        for rank, (row_idx, score) in enumerate(scored, start=1):
            if score < min_score:
                continue

            row_series = df.iloc[row_idx]
            if self.include_columns:
                payload = {c: row_series.get(c) for c in self.include_columns if c in df.columns}
            else:
                payload = row_series.to_dict()

            matches.append(
                {
                    "rank": rank,
                    "score": round(float(score), 3),
                    "row_index": int(row_idx),
                    "match_text": choices[row_idx],
                    "row": payload,
                }
            )

        return {
            "query": query,
            "backend": used_backend,
            "top_n": top_n,
            "min_score": min_score,
            "matches": matches,
        }


# ----------------------------
# Convenience function (LLM tool-friendly)
# ----------------------------
def fuzzy_lookup_in_excel(
    excel_path: str,
    query: str,
    sheet_name: Union[str, int, None] = 0,
    text_columns: Optional[List[str]] = None,
    include_columns: Optional[List[str]] = None,
    top_n: int = 10,
    min_score: float = 70.0,
    backend: str = "auto",
) -> Dict[str, Any]:
    """
    One-shot helper: load file + search.
    This is usually the easiest shape to expose as an LLM "tool".
    """
    searcher = ExcelFuzzySearcher(
        excel_path=excel_path,
        sheet_name=sheet_name,
        text_columns=text_columns,
        include_columns=include_columns,
    )
    return searcher.search(query=query, top_n=top_n, min_score=min_score, backend=backend)



if __name__ == "__main__":
    result = fuzzy_lookup_in_excel(
        excel_path="your_file.xlsx",
        sheet_name=0,
        text_columns=["Name"],         
        include_columns=["Name", "ID"],  
        query="michael scott",
        top_n=5,
        min_score=70,
    )
    from pprint import pprint
    pprint(result)
