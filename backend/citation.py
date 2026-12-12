from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
from typing import List, Dict
import random
import re
import google.generativeai as genai

class CitationEngine:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        print("Loading embedding model... (first time may take a minute)")
        self.model = SentenceTransformer(model_name)
        self.index = None
        self.chunks = []

    def build_index(self, chunks: List[Dict]):
        self.chunks = chunks
        texts = [c["text"] for c in chunks]
        embeddings = self.model.encode(texts, show_progress_bar=True)
        embeddings = np.array(embeddings).astype("float32")
        dimension = embeddings.shape[1]
        self.index = faiss.IndexFlatIP(dimension)
        faiss.normalize_L2(embeddings)
        self.index.add(embeddings)
        print(f"Index built with {len(chunks)} chunks")

    def retrieve(self, query: str, top_k: int = 5) -> List[Dict]:
        if self.index is None: return []
        query_vec = self.model.encode([query]).astype("float32")
        faiss.normalize_L2(query_vec)
        scores, indices = self.index.search(query_vec, top_k)
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < len(self.chunks):
                chunk = self.chunks[idx].copy()
                chunk["score"] = float(score)
                results.append(chunk)
        return results

    def answer_with_citations(self, query: str, language: str = "English", api_key: str = "", top_k: int = 4, history: list = None) -> str:
        results = self.retrieve(query, top_k=top_k)
        if not results: return "No relevant information found in the uploaded document."
        if not api_key: return "⚠️ Please provide a Gemini API key in the sidebar."

        context = "\n".join([f"--- Page {r['page']} ---\n{r['text']}\n" for r in results])

        # Build history context for conversational memory
        chat_history_text = ""
        if history:
            for msg in history[-6:]: # Remember last 6 messages
                chat_history_text += f"{msg['role'].capitalize()}: {msg['content']}\n"

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-1.5-flash')
        
        prompt = f"""
        You are a helpful financial and academic assistant. 
        Answer the user's question using ONLY the context provided below. 
        If the answer is not in the context, say "I cannot find the answer in the document."
        Always include the page number where you found the information in your answer.
        
        Previous Conversation:
        {chat_history_text}
        
        Context from Document:
        {context}
        
        User: {query}
        """
        
        try:
            response = model.generate_content(prompt)
            ai_answer = response.text
            if language == "Pidgin":
                ai_answer = "**Oga, this na wetin the document talk:**\n\n" + ai_answer
            disclaimer = "\n\n---\n*Educational tool only. Always verify numbers with the original PDF.*"
            return ai_answer + disclaimer
        except Exception as e:
            return f"An error occurred with the AI: {str(e)}"

    def generate_dynamic_mermaid(self, query: str, api_key: str) -> str:
        """Uses AI to generate a custom Mermaid flowchart based on the document."""
        if not api_key: return "flowchart TD\nA[API Key Missing]"
        
        results = self.retrieve(query, top_k=3)
        context = "\n".join([r["text"] for r in results])
        
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-1.5-flash')
        
        prompt = f"""
        Create a Mermaid.js flowchart based on the following text.
        Use `flowchart TD` or `flowchart LR`.
        ONLY return the raw mermaid code. Do not include markdown formatting or backticks (```).
        Keep it simple and clear.
        
        Text: {context}
        Focus Topic: {query}
        """
        try:
            response = model.generate_content(prompt)
            # Clean up any accidental markdown the AI might add
            clean_code = response.text.replace("```mermaid", "").replace("```", "").strip()
            return clean_code
        except Exception:
            return "flowchart TD\nA[Error generating diagram]"

    def extract_financial_metrics(self) -> dict:
        metrics = {"revenue": {"value": "N/A", "page": "N/A"}, "profit": {"value": "N/A", "page": "N/A"}, "risk": {"value": "N/A", "page": "N/A"}}
        money_pattern = r"(?:₦|N|NGN|Naira)?\s?([\d,]+(?:\.\d+)?)\s?(?:Billion|Million|B|M|bn|mn)?"
        for chunk in self.chunks:
            text_lower = chunk["text"].lower()
            if "revenue" in text_lower and metrics["revenue"]["value"] == "N/A":
                match = re.search(r"revenue\D{0,50}?" + money_pattern, text_lower, re.IGNORECASE)
                if match: metrics["revenue"] = {"value": match.group(0).strip().upper(), "page": chunk["page"]}
            if "profit" in text_lower and metrics["profit"]["value"] == "N/A":
                match = re.search(r"profit\D{0,50}?" + money_pattern, text_lower, re.IGNORECASE)
                if match: metrics["profit"] = {"value": match.group(0).strip().upper(), "page": chunk["page"]}
            if any(word in text_lower for word in ["debt", "liabilit", "risk"]) and metrics["risk"]["value"] == "N/A":
                match = re.search(r"(debt|liabilit|risk)\D{0,50}?" + money_pattern, text_lower, re.IGNORECASE)
                if match:
                    val = match.group(0).strip().upper()
                    if len(val) > 20: val = val[:17] + "..."
                    metrics["risk"] = {"value": val, "page": chunk["page"]}
        return metrics

    def generate_explanation(self, query: str, api_key: str) -> str:
        if not api_key: return "⚠️ Please provide an API key."
        results = self.retrieve(query, top_k=3)
        if not results: return "No relevant information found."
        context = "\n".join([r["text"] for r in results])
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-1.5-flash')
        prompt = f"You are a friendly teacher. Explain this concept simply to a student:\n\n{context}\n\nConcept: {query}"
        try: return model.generate_content(prompt).text
        except Exception as e: return f"Error: {str(e)}"

    def generate_exam_summary(self, api_key: str) -> str:
        if not api_key: return "⚠️ Please provide an API key."
        if not self.chunks: return "No document loaded."
        sample_text = "\n".join([c["text"] for c in self.chunks[:5]])
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-1.5-flash')
        prompt = f"Summarize this text for an exam. Highlight the 5 most important bullet points:\n\n{sample_text}"
        try: return model.generate_content(prompt).text
        except Exception as e: return f"Error: {str(e)}"