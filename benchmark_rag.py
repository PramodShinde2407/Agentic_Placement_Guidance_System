import json
import re
import time
import requests
import numpy as np
from collections import Counter

BASE_URL = "http://127.0.0.1:8000"
EMAIL = "test_student@pict.edu"
PASSWORD = "TestPassword@123"

# Gold-standard test set mapped to your 12 ingested placement PDFs
BENCHMARK_QUERIES = [
    {
        "id": "Q01",
        "query": "What is the CTC breakdown and minimum CGPA required for Microsoft SDE-1?",
        "paraphrase": "Tell me Microsoft's salary package details and minimum CGPA cutoff for SDE-1.",
        "gold_doc": "01_Microsoft_Campus_Drive_2025.pdf",
        "gold_answer": "Microsoft SDE-1 offers 51.03 LPA CTC (16.5 LPA base, 5 LPA joining bonus, 29.53 LPA stocks) and requires a minimum CGPA of 8.0 with zero active backlogs.",
        "expected_entities": ["51.03", "16.5", "8.0"]
    },
    {
        "id": "Q02",
        "query": "What technical topics and past questions are asked in Oracle Cloud Infrastructure interviews?",
        "paraphrase": "Which system design subjects and previous interview questions does Oracle OCI focus on?",
        "gold_doc": "02_Oracle_Cloud_Infrastructure_JD.pdf",
        "gold_answer": "Oracle OCI evaluates System Design (load balancers, consistent hashing, database sharding), Computer Networks, Linux internals, and asks candidates to design a rate limiter, explain B+ Tree indexing, and implement an O(1) LRU cache.",
        "expected_entities": ["19.8", "7.5", "LRU", "B+"]
    },
    {
        "id": "Q03",
        "query": "What is the 1.5x CTC upgrade rule in the TPO placement policy?",
        "paraphrase": "Explain the TPO rule for upgrading from a Dream company offer to a Super Dream company.",
        "gold_doc": "11_TPO_Campus_Placement_Policy_Manual.pdf",
        "gold_answer": "Once a student secures a Dream Company offer (6.0 to 14.99 LPA), they cannot sit for other Dream companies but remain eligible to upgrade to a Super Dream Company (>= 15.0 LPA) offering at least 1.5x of their current CTC.",
        "expected_entities": ["1.5x", "15.0", "6.0"]
    },
    {
        "id": "Q04",
        "query": "What internship stipend and CTC does NVIDIA offer, and what CGPA is needed?",
        "paraphrase": "Give me NVIDIA's monthly internship stipend, full-time CTC, and CGPA eligibility.",
        "gold_doc": "04_NVIDIA_Systems_Software_Intern_FTE.pdf",
        "gold_answer": "NVIDIA offers a 34.5 LPA CTC, an internship stipend of 85,000 INR/month, and requires a minimum CGPA of 8.2/10 for CE, IT, and E&TC branches.",
        "expected_entities": ["34.5", "85,000", "8.2"]
    },
    {
        "id": "Q05",
        "query": "Which branches are eligible for PhonePe and what happens in Round 1?",
        "paraphrase": "What is PhonePe's branch eligibility criteria and first-round machine coding format?",
        "gold_doc": "05_PhonePe_Backend_SDE_Drive.pdf",
        "gold_answer": "PhonePe is open only to CE and IT branches with a minimum CGPA of 7.5/10, and Round 1 is a 90-minute Machine Coding Round to build an in-memory splitwise or wallet service.",
        "expected_entities": ["33.0", "7.5", "90"]
    },
    {
        "id": "Q06",
        "query": "What are the compensation tiers for TCS Prime, Digital, and Ninja?",
        "paraphrase": "Compare the salary packages of TCS Prime, TCS Digital, and TCS Ninja roles.",
        "gold_doc": "07_TCS_Digital_Prime_Policy_2025.pdf",
        "gold_answer": "TCS Prime offers 9.09 LPA (UG) or 11.5 LPA (PG), TCS Digital offers 7.0 LPA, and TCS Ninja offers 3.36 LPA with a 6.5 minimum CGPA.",
        "expected_entities": ["9.09", "7.0", "3.36", "6.5"]
    },
    {
        "id": "Q07",
        "query": "What questions were asked to the E&TC alumni during the Oracle OCI interview?",
        "paraphrase": "Share the Oracle interview experience and SQL/networking questions faced by the 2024 E&TC alumni.",
        "gold_doc": "09_Alumni_Interview_Experience_Oracle_2024.pdf",
        "gold_answer": "The E&TC alumni (8.12 CGPA) was asked to write SQL queries using RANK and DENSE_RANK window functions and explain the TCP 3-way handshake and congestion control.",
        "expected_entities": ["8.12", "RANK", "DENSE_RANK", "TCP"]
    },
    {
        "id": "Q08",
        "query": "What is the penalty for missing an online test after registering for a pre-placement talk?",
        "paraphrase": "What happens if a student registers for a PPT and skips the company test without approval?",
        "gold_doc": "11_TPO_Campus_Placement_Policy_Manual.pdf",
        "gold_answer": "Students registering for a pre-placement talk (PPT) and failing to attend the online test without prior TPO approval are blacklisted for the next 3 consecutive company drives.",
        "expected_entities": ["3"]
    },
    {
        "id": "Q09",
        "query": "What are the core technical skill benchmarks recommended for product company roles?",
        "paraphrase": "List the essential DSA, backend, database, and cloud skills needed for product-based placements.",
        "gold_doc": "12_Resume_Building_and_Skill_Gap_Guidelines.pdf",
        "gold_answer": "Product roles require at least 250+ DSA problems solved, one production backend framework (FastAPI, Spring Boot, or Node.js), relational database indexing/transactions, and Docker, Git, and Linux basics.",
        "expected_entities": ["250+", "FastAPI", "PostgreSQL", "Docker"]
    },
    {
        "id": "Q10",
        "query": "What is Barclays BA3 CTC in Pune and how many dead backlogs are permitted?",
        "paraphrase": "Tell me the salary package and backlog rules for Barclays Graduate Technology Analyst.",
        "gold_doc": "03_Barclays_Graduate_Analyst_2025.pdf",
        "gold_answer": "Barclays BA3 in Pune offers 14.5 LPA CTC (12.0 LPA fixed), requires a 7.0 CGPA, and allows a maximum of 1 dead backlog with zero live backlogs.",
        "expected_entities": ["14.5", "12.0", "7.0", "1"]
    }
]

def normalize_tokens(text):
    return re.sub(r"[^\w\s.]", "", text.lower()).split()

def token_f1(pred, gold):
    p_toks, g_toks = normalize_tokens(pred), normalize_tokens(gold)
    if not p_toks or not g_toks:
        return 0.0
    common = Counter(p_toks) & Counter(g_toks)
    same = sum(common.values())
    if same == 0:
        return 0.0
    prec, rec = same / len(p_toks), same / len(g_toks)
    return (2 * prec * rec) / (prec + rec)

def run_benchmark():
    # Add right after getting `headers` in run_benchmark():
    # Warm-up call so lazy model loading is excluded from latency measurements
    login_resp = requests.post(f"{BASE_URL}/auth/login", json={"email": EMAIL, "password": PASSWORD})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    requests.post(
        f"{BASE_URL}/guidance/ask",
        headers=headers,
        json={"query": "Warmup query", "top_k": 1, "use_cache": False}
    )

    # --- PASS 1: Cold Cache (Uncached RAG Retrieval + Gemini Generation) ---
    miss_latencies, p_at_3, r_at_3, f1_scores, hall_rates, token_counts = [], [], [], [], [], []
    detailed_logs = []

    print("Running Pass 1 (Uncached RAG + Cross-Encoder Reranking)...")
    for item in BENCHMARK_QUERIES:
        resp = requests.post(
            f"{BASE_URL}/guidance/ask",
            headers=headers,
            json={"query": item["query"], "top_k": 3, "use_cache": True, "cache_threshold": 0.80}
        ).json()

        retrieved_docs = [c["source_doc"] for c in resp["retrieved_chunks"]]
        context_text = " ".join([c["snippet"] for c in resp["retrieved_chunks"]])
        answer = resp["answer"]

        # Precision@3 & Recall@3
        hits = sum(1 for d in retrieved_docs if d == item["gold_doc"])
        p_at_3.append(hits / 3.0)
        r_at_3.append(1.0 if hits > 0 else 0.0)

        # Token F1
        f1 = token_f1(answer, item["gold_answer"])
        f1_scores.append(f1)

        # Hallucination Rate: numbers/entities in answer not present in retrieved chunks
        stated_nums = re.findall(r"\b\d+(?:\.\d+)?\b", answer)
        if stated_nums:
            unsupported = sum(1 for num in stated_nums if num not in context_text)
            hr = (unsupported / len(stated_nums)) * 100.0
        else:
            hr = 0.0
        hall_rates.append(hr)

        miss_latencies.append(resp["latency_sec"])
        token_counts.append(resp["prompt_tokens"] + resp["completion_tokens"])
        detailed_logs.append({"pass": "uncached", "id": item["id"], **resp})

    # --- PASS 2: Semantic Cache Evaluation (Paraphrased Queries) ---
    hit_latencies = []
    cache_hits = 0
    print("Running Pass 2 (Semantic Cache Lookup on Paraphrased Queries)...")
    for item in BENCHMARK_QUERIES:
        resp = requests.post(
            f"{BASE_URL}/guidance/ask",
            headers=headers,
            json={"query": item["paraphrase"], "top_k": 3, "use_cache": True}
        ).json()

        if resp["cache_hit"]:
            cache_hits += 1
            hit_latencies.append(resp["latency_sec"])
        detailed_logs.append({"pass": "cached_paraphrase", "id": item["id"], **resp})

    t_miss = float(np.mean(miss_latencies))
    t_hit = float(np.mean(hit_latencies)) if hit_latencies else t_miss
    chr_val = cache_hits / len(BENCHMARK_QUERIES)
    t_mean = chr_val * t_hit + (1 - chr_val) * t_miss
    speedup = t_miss / t_mean if t_mean > 0 else 1.0

    summary = {
        "Precision@3": round(float(np.mean(p_at_3)), 4),
        "Recall@3": round(float(np.mean(r_at_3)) * 100, 2),
        "Answer_F1 (%)": round(float(np.mean(f1_scores)) * 100, 2),
        "Hallucination_Rate (%)": round(float(np.mean(hall_rates)), 2),
        "Avg_Tokens_Per_Query": round(float(np.mean(token_counts)), 1),
        "T_miss_Mean (s)": round(t_miss, 4),
        "T_miss_P99 (s)": round(float(np.percentile(miss_latencies, 99)), 4),
        "T_hit_Mean (s)": round(t_hit, 4),
        "Cache_Hit_Ratio (%)": round(chr_val * 100, 2),
        "Latency_Speedup_S": round(speedup, 2)
    }

    with open("rag_benchmark_results.json", "w") as f:
        json.dump({"summary": summary, "logs": detailed_logs}, f, indent=2)

    print("\n=== EXPERIMENTAL RESULTS FOR IEEE PAPER ===")
    for k, v in summary.items():
        print(f"{k}: {v}")

if __name__ == "__main__":
    run_benchmark()