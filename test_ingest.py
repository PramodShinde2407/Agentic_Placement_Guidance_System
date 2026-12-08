import os
import glob
import zipfile
import requests

BASE_URL = "http://127.0.0.1:8000"
EMAIL = "test_student@pict.edu"
PASSWORD = "TestPassword@123"

# 1. Auto-extract the ZIP archive if PDFs are not extracted yet
pdf_files = glob.glob("**/01_Microsoft_Campus_Drive_2025.pdf", recursive=True)
if pdf_files:
    pdf_dir = os.path.dirname(pdf_files[0])
    pdf_files = sorted(glob.glob(os.path.join(pdf_dir, "*.pdf")))
elif os.path.exists("placement_dummy_pdfs_pack.zip"):
    with zipfile.ZipFile("placement_dummy_pdfs_pack.zip", "r") as zf:
        zf.extractall("dummy_placement_pdfs")
    pdf_files = sorted(glob.glob("dummy_placement_pdfs/*.pdf"))

print(f"Found {len(pdf_files)} PDFs to ingest.")
if not pdf_files:
    raise SystemExit("Place placement_dummy_pdfs_pack.zip or the extracted PDFs in the project folder first.")

# 2. Login with the already-registered user
login_resp = requests.post(
    f"{BASE_URL}/auth/login",
    json={"email": EMAIL, "password": PASSWORD}
)
print("Login status:", login_resp.status_code)
token = login_resp.json()["access_token"]
headers = {"Authorization": f"Bearer {token}"}

# 3. Open file handles cleanly and upload
opened_files = [open(pdf, "rb") for pdf in pdf_files]
try:
    files_payload = [
        ("files", (os.path.basename(pdf), fh, "application/pdf"))
        for pdf, fh in zip(pdf_files, opened_files)
    ]
    resp = requests.post(f"{BASE_URL}/guidance/ingest-docs", headers=headers, files=files_payload)
    print("Ingest status:", resp.status_code)
    print("Response:", resp.json())
finally:
    for fh in opened_files:
        fh.close()