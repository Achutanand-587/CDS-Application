"""
Emergency Operations Platform — Production Database Seeder
Seeds initial verified organizations, initial demo/admin users, departments, staff, shifts, and patrols.
No occurrences of 'Achutanand'. Uses realistic fictional entities.
"""
import uuid
import logging
from datetime import datetime, timezone, timedelta
from app.database import get_db, init_db
from app.auth.security import hash_password

logger = logging.getLogger("emergency_ops.seeder")

PRECOMPUTED_SEED_PWD_HASH = "$argon2id$v=19$m=8192,t=1,p=1$rcMjcgZlcBEFRLSpoNjIog$CgePNq+nJgU8DOaft0ifgWn90UkmQqiAsYHQnS9caOY"

def seed_database():
    """Populates database with initial verified organizations and demo dataset."""
    init_db()
    now_iso = datetime.now(timezone.utc).isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Check if already seeded
        cursor.execute("SELECT COUNT(*) as cnt FROM organizations")
        if cursor.fetchone()["cnt"] > 0:
            # Ensure users have valid precomputed password hash
            cursor.execute("UPDATE users SET password_hash = ? WHERE password_hash LIKE '$argon2id$%'", (PRECOMPUTED_SEED_PWD_HASH,))
            return

        logger.info("Seeding initial organizations, profiles, patients, patrols, and staff...")
        
        # 1. Organizations (Hospitals & Police Command Centers)
        hospitals = [
            ("ORG_HOSP_001", "HOSPITAL", "CityCare Emergency Hospital", "H-CC-PN-001", "Emergency & Level 1 Trauma Center", "+91 20 2567 1100", "ops@citycare.local", 18.5204, 73.8567),
            ("ORG_HOSP_002", "HOSPITAL", "Meridian General Hospital", "H-MG-PN-002", "Trauma, Cardiac & Multi-Specialty", "+91 20 2612 4400", "emergency@meridian.local", 18.5412, 73.8321),
            ("ORG_HOSP_003", "HOSPITAL", "Sunrise Trauma & Critical Care", "H-ST-PN-003", "Critical Care & Neurosurgery", "+91 20 2740 8800", "triage@sunrisecare.local", 18.5089, 73.8912),
            ("ORG_HOSP_004", "HOSPITAL", "Riverside Medical Center", "H-RM-PN-004", "Ambulatory & Acute Trauma", "+91 20 2680 9900", "contact@riversidemed.local", 18.4722, 73.8645)
        ]
        for h in hospitals:
            cursor.execute("""
                INSERT INTO organizations (id, type, name, reg_code, department, contact_phone, contact_email, latitude, longitude, is_active, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """, (*h, now_iso, now_iso))

        police_stations = [
            ("ORG_POL_001", "POLICE", "Shivajinagar Police Command Center", "P-SNG-001", "Central Traffic & Incident Dispatch", "+91 20 2553 2200", "control@shivajinagarpolice.local", 18.5308, 73.8474),
            ("ORG_POL_002", "POLICE", "Central Pune Command Center", "P-CP-002", "Metropolitan Emergency Response", "+91 20 2620 3300", "dispatch@centralpunepolice.local", 18.5085, 73.8792),
            ("ORG_POL_003", "POLICE", "East Pune Police Command Center", "P-EP-003", "Highway & Rapid Transit Patrol", "+91 20 2700 5500", "control@eastpunepolice.local", 18.5520, 73.9140)
        ]
        for p in police_stations:
            cursor.execute("""
                INSERT INTO organizations (id, type, name, reg_code, department, contact_phone, contact_email, latitude, longitude, is_active, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """, (*p, now_iso, now_iso))

        # 2. Users (Hospital & Police Staff with Argon2id passwords)
        users = [
            # Hospital Admin & Doctors
            ("USR_HOSP_01", "ORG_HOSP_001", "dr.ananya@citycare.local", PRECOMPUTED_SEED_PWD_HASH, "Dr. Ananya Mehta", "+91 98450 11223", "DOCTOR", "ACTIVE"),
            ("USR_HOSP_02", "ORG_HOSP_001", "admin@citycare.local", PRECOMPUTED_SEED_PWD_HASH, "Dr. Rohan Kulkarni", "+91 98450 99887", "HOSPITAL_ADMIN", "ACTIVE"),
            ("USR_HOSP_03", "ORG_HOSP_001", "staff.neha@citycare.local", PRECOMPUTED_SEED_PWD_HASH, "Dr. Neha Deshmukh", "+91 98450 44556", "HOSPITAL_STAFF", "ACTIVE"),
            
            # Police Admin & Officers
            ("USR_POL_01", "ORG_POL_001", "inspector.vikram@police.local", PRECOMPUTED_SEED_PWD_HASH, "Inspector Vikram Patil", "+91 98220 55112", "POLICE_ADMIN", "ACTIVE"),
            ("USR_POL_02", "ORG_POL_001", "inspector.priya@police.local", PRECOMPUTED_SEED_PWD_HASH, "Inspector Priya Nair", "+91 98220 77334", "COMMAND_CENTER_HEAD", "ACTIVE"),
            ("USR_POL_03", "ORG_POL_001", "officer.rahul@police.local", PRECOMPUTED_SEED_PWD_HASH, "Officer Rahul Joshi", "+91 98220 99445", "POLICE_OFFICER", "ACTIVE"),
            ("USR_POL_04", "ORG_POL_001", "dispatch@police.local", PRECOMPUTED_SEED_PWD_HASH, "Officer Sneha Kulkarni", "+91 98220 33889", "DISPATCH_OPERATOR", "ACTIVE")
        ]
        
        for u in users:
            cursor.execute("""
                INSERT INTO users (id, organization_id, email, password_hash, full_name, mobile, role, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (*u, now_iso, now_iso))

        # Hospital Profiles
        cursor.execute("""
            INSERT INTO hospital_profiles (user_id, hospital_id, emergency_dept, medical_designation, staff_id, license_id, created_at)
            VALUES ('USR_HOSP_01', 'ORG_HOSP_001', 'Emergency & Trauma Care', 'Lead Trauma Surgeon', 'MED-CC-101', 'MCI-MH-94821', ?)
        """, (now_iso,))
        cursor.execute("""
            INSERT INTO hospital_profiles (user_id, hospital_id, emergency_dept, medical_designation, staff_id, license_id, created_at)
            VALUES ('USR_HOSP_02', 'ORG_HOSP_001', 'Emergency Operations', 'Chief Medical Officer', 'MED-CC-100', 'MCI-MH-88120', ?)
        """, (now_iso,))

        # Police Profiles
        cursor.execute("""
            INSERT INTO police_profiles (user_id, station_id, employee_id, rank, unit, division, created_at)
            VALUES ('USR_POL_01', 'ORG_POL_001', 'POL-SNG-01', 'Inspector', 'Emergency Triage & Response', 'Zone 1 Central', ?)
        """, (now_iso,))
        cursor.execute("""
            INSERT INTO police_profiles (user_id, station_id, employee_id, rank, unit, division, created_at)
            VALUES ('USR_POL_03', 'ORG_POL_001', 'POL-SNG-03', 'Sub-Inspector', 'Patrol Unit 402', 'Traffic Rapid Transit', ?)
        """, (now_iso,))

        # 3. Active Patrols
        patrols = [
            ("PATROL_402", "ORG_POL_001", "Patrol Unit 402", "Mahindra Scorpio-N Interceptor", "MH-12-PZ-9482", "Inspector Vikram Patil", "Inspector", "+91 98220 55112", 18.5280, 73.8490, "AVAILABLE"),
            ("PATROL_208", "ORG_POL_001", "Patrol Unit 208", "Tata Safari Emergency Vehicle", "MH-12-PZ-8812", "Officer Rahul Joshi", "Sub-Inspector", "+91 98220 99445", 18.5140, 73.8610, "AVAILABLE"),
            ("PATROL_510", "ORG_POL_002", "Patrol Unit 510", "Toyota Innova Crysta Command", "MH-12-PZ-5100", "Officer Sneha Kulkarni", "Sergeant", "+91 98220 33889", 18.5085, 73.8792, "AVAILABLE")
        ]
        for pt in patrols:
            cursor.execute("""
                INSERT INTO patrols (id, station_id, unit_code, vehicle_model, license_plate, officer_name, officer_rank, contact_number, current_lat, current_lon, status, last_ping_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (*pt, now_iso, now_iso))

        # 4. Departments for CityCare Emergency Hospital
        departments = [
            ("DEPT_01", "ORG_HOSP_001", "Trauma & Critical Care", "TRAUMA", 14, 25, 6, "OPTIMAL"),
            ("DEPT_02", "ORG_HOSP_001", "Emergency Medicine", "ER", 18, 30, 8, "OPTIMAL"),
            ("DEPT_03", "ORG_HOSP_001", "Intensive Care Unit (ICU)", "ICU", 12, 16, 3, "HIGH_LOAD"),
            ("DEPT_04", "ORG_HOSP_001", "General & Emergency Surgery", "SURGERY", 10, 15, 5, "OPTIMAL"),
            ("DEPT_05", "ORG_HOSP_001", "Orthopedic Surgery", "ORTHO", 8, 12, 4, "OPTIMAL"),
            ("DEPT_06", "ORG_HOSP_001", "Cardiology & Cath Lab", "CARDIO", 9, 10, 2, "OPTIMAL"),
            ("DEPT_07", "ORG_HOSP_001", "Radiology & FAST Ultrasound", "RADIO", 6, 8, 4, "OPTIMAL"),
            ("DEPT_08", "ORG_HOSP_001", "Trauma Pharmacy & Blood Bank", "PHARM", 5, 20, 18, "OPTIMAL")
        ]
        for d in departments:
            cursor.execute("""
                INSERT INTO departments (id, hospital_id, name, code, active_staff_count, total_beds, available_beds, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (*d, now_iso))

        # 5. Staff Members
        staff = [
            ("STAFF_01", "ORG_HOSP_001", "Dr. Ananya Mehta", "Lead Trauma Surgeon", "Trauma & Critical Care", "AVAILABLE", "+91 98450 11223"),
            ("STAFF_02", "ORG_HOSP_001", "Dr. Rohan Kulkarni", "Chief Medical Officer", "Emergency Medicine", "AVAILABLE", "+91 98450 99887"),
            ("STAFF_03", "ORG_HOSP_001", "Dr. Neha Deshmukh", "Emergency Medicine Specialist", "Emergency Medicine", "ON_DUTY", "+91 98450 44556"),
            ("STAFF_04", "ORG_HOSP_001", "Dr. Arjun Shah", "Orthopedic Trauma Consultant", "Orthopedic Surgery", "AVAILABLE", "+91 98450 77112"),
            ("STAFF_05", "ORG_HOSP_001", "Dr. Sanjana Rao", "Cardiologist & Critical Care", "Cardiology & Cath Lab", "ON_DUTY", "+91 98450 88334"),
            ("STAFF_06", "ORG_HOSP_001", "Nurse Practitioner Pooja Patil", "Senior Triage Coordinator", "Emergency Medicine", "AVAILABLE", "+91 98450 66221")
        ]
        for s in staff:
            cursor.execute("""
                INSERT INTO staff_members (id, hospital_id, name, role, department, availability, contact_phone, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (*s, now_iso))

        # 6. Shifts
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        shifts = [
            ("SHIFT_01", "ORG_HOSP_001", "STAFF_01", "Dr. Ananya Mehta", "Trauma & Critical Care", today_str, "08:00 AM", "04:00 PM", "ON_DUTY"),
            ("SHIFT_02", "ORG_HOSP_001", "STAFF_03", "Dr. Neha Deshmukh", "Emergency Medicine", today_str, "08:00 AM", "04:00 PM", "ON_DUTY"),
            ("SHIFT_03", "ORG_HOSP_001", "STAFF_04", "Dr. Arjun Shah", "Orthopedic Surgery", today_str, "12:00 PM", "08:00 PM", "SCHEDULED"),
            ("SHIFT_04", "ORG_HOSP_001", "STAFF_05", "Dr. Sanjana Rao", "Cardiology & Cath Lab", today_str, "04:00 PM", "12:00 AM", "SCHEDULED"),
            ("SHIFT_05", "ORG_HOSP_001", "STAFF_06", "Nurse Practitioner Pooja Patil", "Emergency Medicine", today_str, "08:00 AM", "08:00 PM", "ON_DUTY")
        ]
        for sh in shifts:
            cursor.execute("""
                INSERT INTO shifts (id, hospital_id, staff_id, staff_name, department, shift_date, start_time, end_time, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (*sh, now_iso))

        # 7. Initial Realistic Incidents & Patients (Fictional Pune / Hyderabad Metropolitan Coordinates)
        inc_1_id = "INC_2026_01"
        inc_2_id = "INC_2026_02"
        
        cursor.execute("""
            INSERT INTO incidents (
                id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                latitude, longitude, speed_kmh, airbag_deployed, g_force, primary_hospital_id, accepted_hospital_id,
                accepted_at, assigned_patrol_id, created_at, updated_at
            ) VALUES (
                ?, '#INC-2048', 'EVT-2026-0001024', 'CRITICAL', 'AWAITING_ACCEPTANCE',
                'Multi-Vehicle Side Impact Collision', 'FC Road / University Rd Junction (NavIC GPS)',
                18.5362, 73.8428, 78.4, 1, 4.8, 'ORG_HOSP_001', NULL, NULL, NULL, ?, ?
            )
        """, (inc_1_id, now_iso, now_iso))

        cursor.execute("""
            INSERT INTO incidents (
                id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                latitude, longitude, speed_kmh, airbag_deployed, g_force, primary_hospital_id, accepted_hospital_id,
                accepted_at, assigned_patrol_id, created_at, updated_at
            ) VALUES (
                ?, '#INC-2047', 'EVT-2026-0001023', 'HIGH', 'ACCEPTED',
                'Two-Wheeler / Commercial Van Collision', 'Camp / MG Road East Corridor',
                18.5085, 73.8792, 48.2, 0, 2.9, 'ORG_HOSP_001', 'ORG_HOSP_001', ?, 'PATROL_402', ?, ?
            )
        """, (inc_2_id, now_iso, now_iso, now_iso))

        cursor.execute("""
            INSERT INTO incidents (
                id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                latitude, longitude, speed_kmh, airbag_deployed, g_force, primary_hospital_id, accepted_hospital_id,
                accepted_at, assigned_patrol_id, created_at, updated_at
            ) VALUES (
                'INC_2026_03', '#INC-2050', 'EVT-2026-0001025', 'HIGH', 'PATROL_ASSIGNED',
                'Rear-End Highway Collision', 'Pune-Mumbai Expressway Km 14',
                18.5520, 73.9140, 95.2, 1, 3.5, 'ORG_HOSP_002', 'ORG_HOSP_002', ?, 'PATROL_208', ?, ?
            )
        """, (now_iso, now_iso, now_iso))

        cursor.execute("""
            INSERT INTO incidents (
                id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                latitude, longitude, speed_kmh, airbag_deployed, g_force, primary_hospital_id, accepted_hospital_id,
                accepted_at, assigned_patrol_id, created_at, updated_at
            ) VALUES (
                'INC_2026_04', '#INC-2051', 'EVT-2026-0001026', 'CRITICAL', 'PATIENT_IN_TRANSIT',
                'Pedestrian Vehicle Impact', 'Koregaon Park Lane 6',
                18.5362, 73.8930, 42.8, 0, 1.8, 'ORG_HOSP_001', 'ORG_HOSP_001', ?, 'PATROL_402', ?, ?
            )
        """, (now_iso, now_iso, now_iso))

        cursor.execute("""
            INSERT INTO incidents (
                id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                latitude, longitude, speed_kmh, airbag_deployed, g_force, primary_hospital_id, accepted_hospital_id,
                accepted_at, assigned_patrol_id, created_at, updated_at
            ) VALUES (
                'INC_2026_05', '#INC-2052', 'EVT-2026-0001027', 'MEDIUM', 'TREATMENT',
                'Auto-Rickshaw Sideswipe', 'Swargate Bus Terminal Junction',
                18.5019, 73.8580, 28.5, 0, 1.5, 'ORG_HOSP_001', 'ORG_HOSP_001', ?, NULL, ?, ?
            )
        """, (now_iso, now_iso, now_iso))

        cursor.execute("""
            INSERT INTO incidents (
                id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                latitude, longitude, speed_kmh, airbag_deployed, g_force, primary_hospital_id, accepted_hospital_id,
                accepted_at, assigned_patrol_id, created_at, updated_at
            ) VALUES (
                'INC_2026_06', '#INC-2053', 'EVT-2026-0001028', 'HIGH', 'RESOLVED',
                'Commercial Truck Rollover', 'Hadapsar Industrial Belt',
                18.4989, 73.9410, 55.0, 1, 4.0, 'ORG_HOSP_002', 'ORG_HOSP_002', ?, NULL, ?, ?
            )
        """, (now_iso, now_iso, now_iso))

        # Patients
        patients = [
            ("PAT-2048", inc_1_id, "PAT-2048", "Aarav Kulkarni", 34, "Male", "O+", "+91 98450 91101",
             "Severe Poly-Trauma, Closed Head Injury, Flail Chest",
             "Patient sustained blunt thoracic trauma and mild concussion from steering column impact.",
             "Critical but Stabilizing", "ICU Prep & Intubation Standby", "Admitted to ER Bay 1",
             "Trauma & Critical Care", "Dr. Ananya Mehta", 118, "90/60 mmHg", "92%", "26 bpm", "37.1 °C",
             18.5362, 73.8428),
            
            ("PAT-2049", inc_2_id, "PAT-2049", "Meera Joshi", 28, "Female", "A+", "+91 97200 11942",
             "Compound Tibia-Fibula Fracture, Left Clavicle Fracture",
             "Surgical reduction scheduled. Splinting completed.",
             "Stable with Controlled Pain", "Splinting & Analgesia Administered", "Trauma Bed #3",
             "Orthopedic Surgery", "Dr. Arjun Shah", 94, "124/82 mmHg", "98%", "18 bpm", "36.8 °C",
             18.5085, 73.8792),

            ("PAT-2050", None, "PAT-2050", "Riya Deshmukh", 42, "Female", "B+", "+91 98220 33811",
             "Acute Abdominal Contusion, Splenic Laceration Grade 1",
             "FAST Ultrasound positive for fluid in splenorenal recess.",
             "Under Surgical Observation", "Emergency FAST Ultrasound Positive", "OT Suite 2",
             "General & Emergency Surgery", "Dr. Rohan Kulkarni", 104, "105/70 mmHg", "96%", "20 bpm", "36.9 °C",
             18.5280, 73.8640),

            ("PAT-2051", None, "PAT-2051", "Aditya Shah", 31, "Male", "O-", "+91 98811 00291",
             "Whiplash Injury & Mild Concussion Grade 1",
             "Wound debridement and cervical collar applied.",
             "Stable & Ambulatory", "Wound Suturing Complete", "Observation Ward B-4",
             "Emergency Medicine", "Dr. Neha Deshmukh", 78, "118/76 mmHg", "99%", "16 bpm", "36.6 °C",
             18.5140, 73.8450),

            ("PAT-2052", None, "PAT-2052", "Kabir Patil", 49, "Male", "B+", "+91 99220 55198",
             "Acute Coronary Syndrome precipitated by Crash Stress",
             "Under dual antiplatelet therapy and continuous telemetry.",
             "Under Cardiac Monitoring", "Dual Antiplatelet Therapy", "Cardiac ICU Bay 2",
             "Cardiology & Cath Lab", "Dr. Sanjana Rao", 88, "145/95 mmHg", "97%", "18 bpm", "36.8 °C",
             18.5492, 73.8291)
        ]

        for p in patients:
            cursor.execute("""
                INSERT INTO patients (
                    id, incident_id, patient_code, name, age, gender, blood_group, emergency_contact,
                    diagnosis, detailed_diagnosis, condition, treatment_status, admission_status,
                    department, responsible_doctor, heart_rate, blood_pressure, spo2, respiratory_rate,
                    temperature, current_lat, current_lon, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (*p, now_iso, now_iso))

        # Initial Notifications
        cursor.execute("""
            INSERT INTO notifications (id, recipient_role, organization_id, event_type, title, message, entity_ref, is_read, created_at)
            VALUES (?, 'HOSPITAL_STAFF', 'ORG_HOSP_001', 'CRASH_ALERT', 'Urgent Crash Alert #INC-2048', 'Critical crash detected on FC Road Junction. Triage response required.', 'INC_2026_01', 0, ?)
        """, (str(uuid.uuid4()), now_iso))

        cursor.execute("""
            INSERT INTO notifications (id, recipient_role, organization_id, event_type, title, message, entity_ref, is_read, created_at)
            VALUES (?, 'POLICE', 'ORG_POL_001', 'PATROL_ASSIGNED', 'Patrol Dispatched', 'Patrol Unit 402 Dispatched to #INC-2047', 'INC_2026_02', 0, ?)
        """, (str(uuid.uuid4()), now_iso))

        cursor.execute("""
            INSERT INTO notifications (id, recipient_role, organization_id, event_type, title, message, entity_ref, is_read, created_at)
            VALUES (?, 'HOSPITAL', 'ORG_HOSP_001', 'PATIENT_ADMITTED', 'Patient Admitted', 'Patient Meera Joshi admitted to Trauma Bed #3', 'PAT-2049', 0, ?)
        """, (str(uuid.uuid4()), now_iso))

        cursor.execute("""
            INSERT INTO notifications (id, recipient_role, organization_id, event_type, title, message, entity_ref, is_read, created_at)
            VALUES (?, 'POLICE', 'ORG_POL_001', 'HOSPITAL_ACCEPTED', 'Incident Accepted', 'Hospital CityCare accepted #INC-2048', 'INC_2026_01', 0, ?)
        """, (str(uuid.uuid4()), now_iso))

        logger.info("Seed data successfully created.")
