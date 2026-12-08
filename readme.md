# Agentic Placement Guidance System (PlaceMentor AI)

An AI-powered institutional placement guidance platform that combines structured relational records in **PostgreSQL** with unstructured placement documents indexed in **FAISS**, orchestrated by a **Hybrid RAG + Text-to-SQL AI Agent** and delivered through a **Next.js (`shadcn/ui`)** student and TPO workspace.

---

## Project Overview

The platform provides a unified campus placement hub for both **Students** and **Training & Placement Officers (TPO Admins)**:

### Student Workspace
- **Hybrid AI Placement Copilot (`POST /guidance/agent-ask`):** Answers natural-language queries by dynamically routing across PostgreSQL (live CGPA/branch eligibility, company packages, placement counts) and FAISS placement PDFs (interview experiences, OA patterns, TPO rules), complete with source document citations and latency telemetry.
- **Personal Resume & 4-Week Roadmap Studio (`POST /guidance/career-roadmap`):** Generates personalized resume critiques and 4-week preparation roadmaps tailored to a student's branch, CGPA, skills, and target roles.
- **Live TPO Broadcast Ticker & Notice Drawer (`GET /announcements/`):** Displays pinned placement alerts, OA links, and policy circulars in real time.
- **Campus Placement Pulse (`GET /announcements/campus-stats`):** Real-time snapshot of highest CTC, average package, registered recruiters, and Super Dream drives.

### TPO Admin Console
- **Common Student Broadcasts (`POST /announcements/`):** Publish pinned drive alerts, shortlists, and policy notices across all student sessions simultaneously.
- **Knowledge Base Ingestion (`POST /guidance/ingest-docs`):** Upload recruitment brochures, job descriptions, and circulars directly into the 3-sentence sliding-window FAISS index.

---

## System Architecture

```text
          Next.js 15 + TypeScript + Tailwind + shadcn/ui
             (Student Workspace & TPO Admin Console)
                                |
                                v
               FastAPI Backend (JWT Auth + CORS)
                                |
                                v
            Hybrid Agent Orchestrator (Gemini 2.5 Flash)
               /                |                 \
              /                 |                  \
             v                  v                   v
       PostgreSQL          FAISS + Reranker    Semantic Cache
   (Live FK Schema)      (3-Sentence Window)   (Cosine Lookup)
          |                      |
   - Students & Profiles   - Company Brochures & JDs
   - Companies & Visits    - TPO Placement Policy
   - Roles & Eligibility   - Alumni Interview Logs
   - Placements & Offers   - Resume & Skill Guides