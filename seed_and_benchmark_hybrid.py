# seed_and_benchmark_hybrid.py
import json
import re
import time
import requests
import numpy as np
from collections import Counter
from sqlalchemy import text
from backend.database.connection import engine

BASE_URL = "http://127.0.0.1:8000"
EMAIL = "test_student@pict.edu"
PASSWORD = "TestPassword@123"


def seed_database():
    """Dynamically inspects PostgreSQL columns and seeds structured placement records."""
    with engine.begin() as conn:
        cols_query = text("""
            SELECT table_name, column_name, is_nullable, data_type
            FROM information_schema.columns
            WHERE table_schema = 'public'
            ORDER BY table_name, ordinal_position
        """)
        schema_map = {}
        notnull_map = {}
        for tbl, col, nullable, dtype in conn.execute(cols_query):
            schema_map.setdefault(tbl, []).append(col)
            if nullable == "NO" and col != "id":
                notnull_map.setdefault(tbl, []).append((col, dtype))

        print("Detected PostgreSQL schema:")
        for t in ("students", "companies", "company_visits", "roles", "eligibility_rules"):
            if t in schema_map:
                print(f"  {t}: {schema_map[t]}")

        # Ensure user id=1 exists
        user_row = conn.execute(text("SELECT id FROM users WHERE email = :e"), {"e": EMAIL}).fetchone()
        user_id = user_row[0] if user_row else 1

        # Helper to pick the first matching column name from candidates
        def pick_col(tbl, candidates):
            cols = schema_map.get(tbl, [])
            for c in candidates:
                if c in cols:
                    return c
            return None

        # 1. Seed Student Profile
        if "students" in schema_map:
            s_cols = schema_map["students"]
            exists = conn.execute(text("SELECT id FROM students WHERE user_id = :u"), {"u": user_id}).fetchone()
            if not exists:
                data = {"user_id": user_id}
                name_col = pick_col("students", ["full_name", "student_name", "name"])
                if name_col: data[name_col] = "Shreyas Kulkarni"
                if "prn" in s_cols: data["prn"] = "72300669F"
                if "branch" in s_cols: data["branch"] = "E&TC"
                if "department" in s_cols: data["department"] = "E&TC"
                if "cgpa" in s_cols: data["cgpa"] = 8.35
                if "active_backlogs" in s_cols: data["active_backlogs"] = 0
                if "dead_backlogs" in s_cols: data["dead_backlogs"] = 0
                if "tenth_pct" in s_cols: data["tenth_pct"] = 91.2
                if "twelfth_pct" in s_cols: data["twelfth_pct"] = 88.4
                if "graduation_year" in s_cols: data["graduation_year"] = 2026
                if "passing_year" in s_cols: data["passing_year"] = 2026

                keys = ", ".join(data.keys())
                vals = ", ".join(f":{k}" for k in data.keys())
                conn.execute(text(f"INSERT INTO students ({keys}) VALUES ({vals})"), data)

        # 2. Seed Companies, Visits, Roles, and Eligibility Rules
        companies_seed = [
            ("Microsoft", "Product / Cloud", "Super Dream", "SDE-1", 51.03, 16.5, 8.0, 0, "CE,IT,E&TC"),
            ("NVIDIA", "AI / Semiconductors", "Super Dream", "Systems Software Engineer", 34.50, 22.0, 8.2, 0, "CE,IT,E&TC"),
            ("PhonePe", "FinTech", "Super Dream", "Software Engineer (Backend)", 33.00, 22.0, 7.5, 0, "CE,IT"),
            ("Oracle OCI", "Cloud Infrastructure", "Super Dream", "Member of Technical Staff", 19.80, 15.2, 7.5, 0, "CE,IT,E&TC"),
            ("Deutsche Bank", "Investment Banking", "Super Dream", "Technology Analyst", 19.63, 14.5, 7.5, 0, "CE,IT,E&TC"),
            ("Barclays", "FinTech / Banking", "Dream", "BA3 Graduate Analyst", 14.50, 12.0, 7.0, 0, "CE,IT,E&TC"),
            ("TCS Prime", "IT Services", "Dream", "Systems Engineer (Prime)", 9.09, 8.2, 6.5, 1, "CE,IT,E&TC"),
        ]

        cname_col = pick_col("companies", ["name", "company_name"])
        rtitle_col = pick_col("roles", ["title", "role_name", "name", "designation"])
        ctc_col = pick_col("roles", ["ctc_lpa", "ctc", "package_lpa", "package"])
        base_col = pick_col("roles", ["base_lpa", "base_salary", "fixed_lpa"])

        for cname, ind, tier, rtitle, ctc, base, min_cgpa, max_bl, branches in companies_seed:
            row = conn.execute(text(f"SELECT id FROM companies WHERE {cname_col} = :n"), {"n": cname}).fetchone()
            if not row:
                c_cols = schema_map["companies"]
                cdata = {cname_col: cname}
                if "industry" in c_cols: cdata["industry"] = ind
                if "sector" in c_cols: cdata["sector"] = ind
                if "tier" in c_cols: cdata["tier"] = tier
                if "category" in c_cols: cdata["category"] = tier
                keys = ", ".join(cdata.keys())
                vals = ", ".join(f":{k}" for k in cdata.keys())
                cid = conn.execute(text(f"INSERT INTO companies ({keys}) VALUES ({vals}) RETURNING id"), cdata).fetchone()[0]
            else:
                cid = row[0]

            # Company Visit
            visit_id = None
            if "company_visits" in schema_map:
                vcols = schema_map["company_visits"]
                vrow = conn.execute(text("SELECT id FROM company_visits WHERE company_id = :c"), {"c": cid}).fetchone()
                if not vrow:
                    vdata = {"company_id": cid}
                    if "visit_year" in vcols: vdata["visit_year"] = 2026
                    if "academic_year" in vcols: vdata["academic_year"] = "2025-26"
                    if "job_location" in vcols: vdata["job_location"] = "Pune / Bengaluru"
                    if "location" in vcols: vdata["location"] = "Pune / Bengaluru"
                    if "status" in vcols: vdata["status"] = "Active"
                    keys = ", ".join(vdata.keys())
                    vals = ", ".join(f":{k}" for k in vdata.keys())
                    visit_id = conn.execute(text(f"INSERT INTO company_visits ({keys}) VALUES ({vals}) RETURNING id"), vdata).fetchone()[0]
                else:
                    visit_id = vrow[0]

            # Roles
            if "roles" in schema_map and rtitle_col:
                rcols = schema_map["roles"]
                rcheck = conn.execute(text(f"SELECT id FROM roles WHERE {rtitle_col} = :t"), {"t": rtitle}).fetchone()
                if not rcheck:
                    rdata = {rtitle_col: rtitle}
                    if "company_visit_id" in rcols and visit_id: rdata["company_visit_id"] = visit_id
                    if "company_id" in rcols: rdata["company_id"] = cid
                    if ctc_col: rdata[ctc_col] = ctc
                    if base_col: rdata[base_col] = base
                    keys = ", ".join(rdata.keys())
                    vals = ", ".join(f":{k}" for k in rdata.keys())
                    conn.execute(text(f"INSERT INTO roles ({keys}) VALUES ({vals})"), rdata)

            # Eligibility Rules
            if "eligibility_rules" in schema_map:
                ecols = schema_map["eligibility_rules"]
                fk_col = "company_visit_id" if "company_visit_id" in ecols else ("company_id" if "company_id" in ecols else None)
                fk_val = visit_id if fk_col == "company_visit_id" else cid
                if fk_col and fk_val:
                    echeck = conn.execute(text(f"SELECT id FROM eligibility_rules WHERE {fk_col} = :v"), {"v": fk_val}).fetchone()
                    if not echeck:
                        edata = {fk_col: fk_val}
                        if "min_cgpa" in ecols: edata["min_cgpa"] = min_cgpa
                        if "max_active_backlogs" in ecols: edata["max_active_backlogs"] = max_bl
                        if "max_backlogs" in ecols: edata["max_backlogs"] = max_bl
                        if "allowed_branches" in ecols: edata["allowed_branches"] = branches
                        if "eligible_branches" in ecols: edata["eligible_branches"] = branches
                        keys = ", ".join(edata.keys())
                        vals = ", ".join(f":{k}" for k in edata.keys())
                        conn.execute(text(f"INSERT INTO eligibility_rules ({keys}) VALUES ({vals})"), edata)

            # Update boolean active_backlog if present in eligibility_rules
            if "eligibility_rules" in schema_map and "active_backlog" in schema_map["eligibility_rules"]:
                conn.execute(
                    text("UPDATE eligibility_rules SET active_backlog = :ab WHERE company_id = :cid"),
                    {"ab": (max_bl > 0), "cid": cid}
                )

            # Seed placements table (used by Text-to-SQL for package_lpa & placement_type)
            if "placements" in schema_map:
                pcols = schema_map["placements"]
                pcheck = conn.execute(text("SELECT id FROM placements WHERE company_id = :c"), {"c": cid}).fetchone()
                if not pcheck:
                    pdata = {"company_id": cid}
                    if "student_id" in pcols: pdata["student_id"] = 3
                    if "package_lpa" in pcols: pdata["package_lpa"] = ctc
                    if "placement_type" in pcols: pdata["placement_type"] = tier
                    if "placement_year" in pcols: pdata["placement_year"] = 2026
                    if "status" in pcols: pdata["status"] = "Offered"
                    keys = ", ".join(pdata.keys())
                    vals = ", ".join(f":{k}" for k in pdata.keys())
                    conn.execute(text(f"INSERT INTO placements ({keys}) VALUES ({vals})"), pdata)

    print("PostgreSQL seed completed successfully.")


HYBRID_TEST_SET = [
    # --- 6 SQL_TOOL QUERIES ---
    {"id": "S01", "expected_tool": "SQL_TOOL", "query": "How many companies are registered in the database?", "expected_substring": "7"},
    {"id": "S02", "expected_tool": "SQL_TOOL", "query": "List all Super Dream companies and their CTC packages from the database.", "expected_substring": "Microsoft"},
    {"id": "S03", "expected_tool": "SQL_TOOL", "query": "Which companies in the database have a minimum CGPA requirement of 7.5 or lower?", "expected_substring": "Oracle"},
    {"id": "S04", "expected_tool": "SQL_TOOL", "query": "What is my current CGPA, branch, and active backlog count in my student profile?", "expected_substring": "8.35"},
    {"id": "S05", "expected_tool": "SQL_TOOL", "query": "Which companies in the database allow E&TC students with zero active backlogs?", "expected_substring": "NVIDIA"},
    {"id": "S06", "expected_tool": "SQL_TOOL", "query": "What is the highest CTC LPA offered among all roles in the database?", "expected_substring": "51.03"},

    # --- 6 RAG_TOOL QUERIES ---
    {"id": "R01", "expected_tool": "RAG_TOOL", "query": "What is the 1.5x CTC upgrade rule in the TPO placement policy?", "expected_substring": "1.5x"},
    {"id": "R02", "expected_tool": "RAG_TOOL", "query": "What questions were asked to the E&TC alumni during the Oracle OCI interview?", "expected_substring": "RANK"},
    {"id": "R03", "expected_tool": "RAG_TOOL", "query": "What is the penalty for missing an online test after registering for a pre-placement talk?", "expected_substring": "3"},
    {"id": "R04", "expected_tool": "RAG_TOOL", "query": "What are the resume formatting rules in the TPO Career Mentorship Handbook?", "expected_substring": "1-page"},
    {"id": "R05", "expected_tool": "RAG_TOOL", "query": "What interview questions were asked to the 2024 Barclays alumni?", "expected_substring": "GraphQL"},
    {"id": "R06", "expected_tool": "RAG_TOOL", "query": "What topics does NVIDIA focus on during its technical interview rounds?", "expected_substring": "CUDA"},

    # --- 6 HYBRID_TOOL QUERIES ---
    {"id": "H01", "expected_tool": "HYBRID_TOOL", "query": "Check my CGPA and branch from the database to see if I am eligible for Microsoft, and summarize Microsoft's interview rounds.", "expected_substring": "8.0"},
    {"id": "H02", "expected_tool": "HYBRID_TOOL", "query": "Am I eligible for NVIDIA based on my student profile in the database, and what is NVIDIA's internship stipend?", "expected_substring": "85,000"},
    {"id": "H03", "expected_tool": "HYBRID_TOOL", "query": "Compare Barclays CTC from the database with the TPO Dream to Super Dream upgrade policy.", "expected_substring": "14.5"},
    {"id": "H04", "expected_tool": "HYBRID_TOOL", "query": "Based on my E&TC branch in the database, am I eligible for PhonePe, and what is PhonePe's Round 1 format?", "expected_substring": "CE"},
    {"id": "H05", "expected_tool": "HYBRID_TOOL", "query": "Fetch Oracle OCI's CTC from the database and list the system design topics from its hiring policy.", "expected_substring": "19.8"},
    {"id": "H06", "expected_tool": "HYBRID_TOOL", "query": "Check my student CGPA in the database and tell me if I meet Deutsche Bank's cutoff along with its HackerEarth test pattern.", "expected_substring": "19.63"},
]


def run_hybrid_benchmark():
    seed_database()

    login_resp = requests.post(f"{BASE_URL}/auth/login", json={"email": EMAIL, "password": PASSWORD})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    tsa_correct = 0
    sql_total, sql_exec_ok, sql_ans_ok = 0, 0, 0
    overall_ans_ok = 0
    latencies_by_tool = {"SQL_TOOL": [], "RAG_TOOL": [], "HYBRID_TOOL": []}
    logs = []

    print("\nRunning 18-Query Hybrid Agent Evaluation (SQL + RAG + Hybrid)...")
    for item in HYBRID_TEST_SET:
        resp = requests.post(
            f"{BASE_URL}/guidance/agent-ask",
            headers=headers,
            json={"query": item["query"], "top_k": 3, "use_cache": False}
        ).json()

        sel = resp["selected_tool"]
        exp = item["expected_tool"]
        is_tsa_ok = (sel == exp)
        if is_tsa_ok:
            tsa_correct += 1

        ans_match = item["expected_substring"].lower() in resp["answer"].lower()
        if ans_match:
            overall_ans_ok += 1

        if exp in ("SQL_TOOL", "HYBRID_TOOL"):
            sql_total += 1
            if resp.get("sql_success") is True:
                sql_exec_ok += 1
            if resp.get("sql_success") is True and ans_match:
                sql_ans_ok += 1

        latencies_by_tool.setdefault(sel, []).append(resp["latency_sec"])
        logs.append({
            "id": item["id"],
            "expected_tool": exp,
            "selected_tool": sel,
            "tsa_correct": is_tsa_ok,
            "sql_success": resp.get("sql_success"),
            "generated_sql": resp.get("generated_sql"),
            "answer_verified": ans_match,
            "latency_sec": resp["latency_sec"]
        })
        print(f"[{item['id']}] Expected: {exp:11s} | Selected: {sel:11s} | Verified: {str(ans_match):5s} | Latency: {resp['latency_sec']:.2f}s")
        time.sleep(3.5)  # Prevent free-tier RPM throttling spikes

    summary = {
        "Total_Queries": len(HYBRID_TEST_SET),
        "Tool_Selection_Accuracy_TSA (%)": round((tsa_correct / len(HYBRID_TEST_SET)) * 100, 2),
        "SQL_Syntactic_Execution_Rate (%)": round((sql_exec_ok / sql_total) * 100, 2) if sql_total else 0.0,
        "SQL_Execution_Accuracy_EX (%)": round((sql_ans_ok / sql_total) * 100, 2) if sql_total else 0.0,
        "End_to_End_Answer_Accuracy (%)": round((overall_ans_ok / len(HYBRID_TEST_SET)) * 100, 2),
        "Mean_Latency_SQL_Tool (s)": round(float(np.mean(latencies_by_tool["SQL_TOOL"])), 4) if latencies_by_tool["SQL_TOOL"] else 0.0,
        "Mean_Latency_RAG_Tool (s)": round(float(np.mean(latencies_by_tool["RAG_TOOL"])), 4) if latencies_by_tool["RAG_TOOL"] else 0.0,
        "Mean_Latency_Hybrid_Tool (s)": round(float(np.mean(latencies_by_tool["HYBRID_TOOL"])), 4) if latencies_by_tool["HYBRID_TOOL"] else 0.0,
    }

    with open("hybrid_benchmark_results.json", "w") as f:
        json.dump({"summary": summary, "logs": logs}, f, indent=2)

    print("\n=== HYBRID AGENTIC BENCHMARK SUMMARY ===")
    for k, v in summary.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    run_hybrid_benchmark()