"""
Seed script: generates 1000+ records across students, courses, transactions.
Run: python seed.py
"""

import os
import random
import string
from datetime import date, datetime, timedelta
from decimal import Decimal

from faker import Faker
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

fake = Faker()
random.seed(42)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY")  # Use service key for seeding

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# ------------------------------------------------------------------ helpers
def random_date(start_year=2020, end_year=2024) -> str:
    start = date(start_year, 1, 1)
    end   = date(end_year, 12, 31)
    delta = (end - start).days
    return (start + timedelta(days=random.randint(0, delta))).isoformat()

def random_gpa() -> float:
    return round(random.uniform(1.5, 4.0), 2)

# ------------------------------------------------------------------ courses (50)
DEPARTMENTS = ["Computer Science", "Mathematics", "Physics", "Business",
               "Engineering", "Arts", "Biology", "Chemistry", "Economics", "Psychology"]
SEMESTERS   = ["Fall", "Spring", "Summer"]
SCHEDULES   = ["Mon/Wed 9-10:30AM", "Tue/Thu 11AM-12:30PM", "Mon/Wed/Fri 2-3PM",
               "Tue/Thu 6-7:30PM", "Online Async", "Sat 9AM-12PM"]

COURSE_NAMES = {
    "Computer Science":  ["Intro to Programming","Data Structures","Algorithms","Web Development",
                          "Machine Learning","Database Systems","Operating Systems","Networking",
                          "Software Engineering","Cybersecurity"],
    "Mathematics":       ["Calculus I","Calculus II","Linear Algebra","Statistics","Discrete Math",
                          "Number Theory","Real Analysis","Differential Equations","Probability","Topology"],
    "Physics":           ["General Physics I","General Physics II","Quantum Mechanics","Thermodynamics",
                          "Electromagnetism","Optics","Nuclear Physics","Astrophysics","Mechanics","Modern Physics"],
    "Business":          ["Accounting I","Marketing Fundamentals","Business Ethics","Finance","Management",
                          "Entrepreneurship","Supply Chain","HR Management","Business Law","Strategy"],
    "Engineering":       ["Statics","Dynamics","Fluid Mechanics","Materials Science","Circuit Analysis",
                          "Control Systems","Thermodynamics Eng","CAD Design","Manufacturing","Robotics"],
    "Arts":              ["Drawing I","Painting","Sculpture","Art History","Digital Art",
                          "Photography","Graphic Design","Film Studies","Music Theory","Creative Writing"],
    "Biology":           ["Cell Biology","Genetics","Ecology","Microbiology","Anatomy",
                          "Physiology","Evolutionary Biology","Botany","Zoology","Biochemistry"],
    "Chemistry":         ["General Chemistry I","Organic Chemistry","Inorganic Chemistry","Physical Chemistry",
                          "Analytical Chemistry","Biochemistry","Lab Techniques","Environmental Chem","Polymer Chem","Spectroscopy"],
    "Economics":         ["Microeconomics","Macroeconomics","International Trade","Development Econ",
                          "Behavioral Econ","Public Finance","Econometrics","Labor Econ","Health Econ","Environmental Econ"],
    "Psychology":        ["Intro to Psychology","Social Psychology","Cognitive Psychology","Developmental Psych",
                          "Abnormal Psychology","Research Methods","Neuropsychology","Clinical Psych","Personality","Industrial Psych"],
}

def generate_courses():
    courses = []
    for dept, names in COURSE_NAMES.items():
        prefix = dept[:4].upper().replace(" ", "")[:3]
        for i, name in enumerate(names, 1):
            course_code = f"{prefix}{100 + i}"
            sem  = random.choice(SEMESTERS)
            year = random.randint(2022, 2024)
            courses.append({
                "course_code":        course_code,
                "course_name":        name,
                "description":        fake.paragraph(nb_sentences=2),
                "department":         dept,
                "credits":            random.choice([1, 2, 3, 3, 3, 4]),
                "max_enrollment":     random.randint(20, 60),
                "current_enrollment": 0,
                "instructor_name":    fake.name(),
                "schedule":           random.choice(SCHEDULES),
                "room":               f"Bldg {random.randint(1,10)} Rm {random.randint(100,400)}",
                "semester":           sem,
                "year":               year,
                "fee":                float(random.choice([299, 399, 499, 599, 699, 799, 999])),
                "status":             random.choice(["active","active","active","completed","inactive"]),
            })
    return courses

# ------------------------------------------------------------------ students (200)
STATUSES = ["active","active","active","active","inactive","graduated","suspended"]

def generate_students(n=200):
    students = []
    emails_used = set()
    for i in range(1, n + 1):
        while True:
            email = fake.email()
            if email not in emails_used:
                emails_used.add(email)
                break
        dob = random_date(1995, 2004)
        enroll = random_date(2020, 2023)
        students.append({
            "student_id":      f"STU{i:05d}",
            "first_name":      fake.first_name(),
            "last_name":       fake.last_name(),
            "email":           email,
            "phone":           fake.phone_number()[:20],
            "date_of_birth":   dob,
            "gender":          random.choice(["Male","Female","Non-binary","Prefer not to say"]),
            "address":         fake.street_address(),
            "city":            fake.city(),
            "country":         random.choice(["USA","USA","USA","Canada","UK","India","Australia","Germany"]),
            "enrollment_date": enroll,
            "status":          random.choice(STATUSES),
            "gpa":             random_gpa(),
        })
    return students

# ------------------------------------------------------------------ transactions (800+)
PAYMENT_METHODS = ["credit_card","debit_card","bank_transfer","cash","scholarship","financial_aid"]
TX_STATUSES     = ["completed","completed","completed","completed","pending","failed","refunded"]
GRADES          = ["A","A","A-","B+","B","B-","C+","C","C-","D","F",None,None]

def generate_transactions(students, courses, n=850):
    txns      = []
    tx_ids    = set()
    course_enrollment = {c["course_code"]: 0 for c in courses}

    for i in range(1, n + 1):
        student = random.choice(students)
        course  = random.choice(courses)

        while True:
            tx_id = "TX" + "".join(random.choices(string.digits, k=10))
            if tx_id not in tx_ids:
                tx_ids.add(tx_id)
                break

        tx_type = random.choice(["enrollment","enrollment","enrollment","payment","refund","withdrawal","transfer"])
        status  = random.choice(TX_STATUSES)

        # Fee logic
        base_fee = course["fee"]
        if tx_type == "refund":
            amount = -round(base_fee * random.uniform(0.25, 1.0), 2)
        elif tx_type in ("enrollment", "payment"):
            amount = base_fee
        else:
            amount = round(base_fee * random.uniform(0.1, 0.5), 2)

        grade = random.choice(GRADES) if (tx_type == "enrollment" and status == "completed") else None

        tx_date = random_date(2021, 2024)

        txns.append({
            "transaction_id":   tx_id,
            "transaction_type": tx_type,
            "amount":           float(amount),
            "payment_method":   random.choice(PAYMENT_METHODS) if tx_type != "enrollment" else None,
            "status":           status,
            "grade":            grade,
            "notes":            fake.sentence() if random.random() < 0.3 else None,
            "transaction_date": tx_date,
            # student_id & course_id filled after insert
            "_student_idx": students.index(student),
            "_course_idx":  courses.index(course),
        })
    return txns

# ------------------------------------------------------------------ insert helpers
def batch_insert(table: str, rows: list, batch=50):
    inserted = []
    for i in range(0, len(rows), batch):
        chunk = rows[i:i + batch]
        resp  = supabase.table(table).insert(chunk).execute()
        inserted.extend(resp.data)
        print(f"  [{table}] inserted {min(i+batch, len(rows))}/{len(rows)}")
    return inserted

# ------------------------------------------------------------------ main
def main():
    print("=== Generating data ===")
    raw_courses  = generate_courses()
    raw_students = generate_students(200)

    print(f"  Courses : {len(raw_courses)}")
    print(f"  Students: {len(raw_students)}")

    print("\n=== Inserting courses ===")
    inserted_courses = batch_insert("courses", raw_courses)

    print("\n=== Inserting students ===")
    inserted_students = batch_insert("students", raw_students)

    print("\n=== Building transactions ===")
    raw_txns = generate_transactions(raw_students, raw_courses, n=850)

    # Attach real UUIDs
    clean_txns = []
    for t in raw_txns:
        si = t.pop("_student_idx")
        ci = t.pop("_course_idx")
        if si < len(inserted_students) and ci < len(inserted_courses):
            t["student_id"] = inserted_students[si]["id"]
            t["course_id"]  = inserted_courses[ci]["id"]
            clean_txns.append(t)

    print(f"\n=== Inserting {len(clean_txns)} transactions ===")
    batch_insert("transactions", clean_txns)

    total = len(inserted_courses) + len(inserted_students) + len(clean_txns)
    print(f"\n✅ Done!  Total records inserted: {total}")
    print(f"   Courses     : {len(inserted_courses)}")
    print(f"   Students    : {len(inserted_students)}")
    print(f"   Transactions: {len(clean_txns)}")

if __name__ == "__main__":
    main()
