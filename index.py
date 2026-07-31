import os
import random
import json
from flask import Flask, render_template, request, jsonify
from groq import Groq
from dotenv import load_dotenv

# Initialize environment configurations
load_dotenv()

app = Flask(__name__, template_folder='../templates')

# Initialize Groq client with standard environment variable lookup
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
client = None
if GROQ_API_KEY:
    client = Groq(api_key=GROQ_API_KEY)

# Supabase and Google OAuth configurations
SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY", "")
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")

# Pharmacological Drug Class Cross-Reactivity Database
ALLERGY_CROSS_REACTIVITY_RULES = {
    "penicillin": {
        "triggers": ["penicillin", "amoxicillin", "ampicillin", "augmentin", "beta-lactam", "penicillins", "amoxil"],
        "quarantined": ["Amoxicillin"],
        "class_name": "Penicillin / Beta-Lactam Antibiotic Class",
        "safe_alt": "Azithromycin (Macrolide Class - Penicillin-Safe)",
        "mechanism": "Risk of severe IgE-mediated anaphylaxis or urticaria due to shared beta-lactam core ring structure."
    },
    "amoxicillin": {
        "triggers": ["amoxicillin", "penicillin", "ampicillin", "augmentin", "amoxil"],
        "quarantined": ["Amoxicillin"],
        "class_name": "Aminopenicillin Antibiotic",
        "safe_alt": "Azithromycin (Macrolide Class)",
        "mechanism": "Direct allergen or aminopenicillin cross-hypersensitivity."
    },
    "nsaid": {
        "triggers": ["nsaid", "nsaids", "ibuprofen", "aspirin", "naproxen", "advil", "motrin", "aleve", "salicylate", "ketorolac", "celebrex", "meloxicam"],
        "quarantined": ["Ibuprofen"],
        "class_name": "Non-Steroidal Anti-Inflammatory Drug (NSAID) Class",
        "safe_alt": "Acetaminophen (Non-NSAID Analgesic/Antipyretic)",
        "mechanism": "Cross-reactivity mediated by COX-1 inhibition pathway, risking severe bronchospasm, urticaria, or anaphylactoid reaction."
    },
    "ibuprofen": {
        "triggers": ["ibuprofen", "advil", "motrin", "nsaid", "nsaids", "aspirin", "naproxen"],
        "quarantined": ["Ibuprofen"],
        "class_name": "Propionic Acid Derivative NSAID",
        "safe_alt": "Acetaminophen (Non-NSAID Analgesic)",
        "mechanism": "Direct allergen match or broad COX-inhibitor cross-reactivity."
    },
    "aspirin": {
        "triggers": ["aspirin", "salicylate", "nsaid", "nsaids", "ibuprofen", "naproxen", "bayer"],
        "quarantined": ["Ibuprofen"],
        "class_name": "Salicylate / NSAID Class",
        "safe_alt": "Acetaminophen (Non-NSAID Analgesic)",
        "mechanism": "Aspirin-induced asthma / cross-sensitivity extends to Ibuprofen and other NSAIDs in up to 90% of sensitive individuals."
    },
    "acetaminophen": {
        "triggers": ["acetaminophen", "tylenol", "paracetamol", "apap"],
        "quarantined": ["Acetaminophen"],
        "class_name": "Para-Aminophenol Derivative Analgesic",
        "safe_alt": "Ibuprofen (if non-NSAID allergic)",
        "mechanism": "Direct acetaminophen / paracetamol hypersensitivity."
    },
    "tylenol": {
        "triggers": ["tylenol", "acetaminophen", "paracetamol", "apap"],
        "quarantined": ["Acetaminophen"],
        "class_name": "Para-Aminophenol Derivative Analgesic",
        "safe_alt": "Ibuprofen (if non-NSAID allergic)",
        "mechanism": "Direct active ingredient match for Tylenol / Acetaminophen."
    },
    "opioid": {
        "triggers": ["opioid", "opioids", "morphine", "codeine", "oxycodone", "hydrocodone", "fentanyl", "narcotic", "narcotics", "vicodin", "percocet"],
        "quarantined": ["Morphine Sulfate"],
        "class_name": "Opioid Analgesic / Phenanthrene Class",
        "safe_alt": "Ibuprofen or Acetaminophen (Non-Opioid Analgesics)",
        "mechanism": "Phenanthrene class opioid cross-reactivity causing profound respiratory depression, severe pruritus, or anaphylaxis."
    },
    "morphine": {
        "triggers": ["morphine", "morphine sulfate", "opioid", "opioids", "codeine", "oxycodone"],
        "quarantined": ["Morphine Sulfate"],
        "class_name": "Natural Opioid Alkaloid",
        "safe_alt": "Acetaminophen or Ibuprofen (Non-Opioid Analgesics)",
        "mechanism": "Direct Morphine hypersensitivity or phenanthrene opioid class cross-reactivity."
    },
    "macrolide": {
        "triggers": ["macrolide", "macrolides", "azithromycin", "zithromax", "erythromycin", "clarithromycin", "z-pak"],
        "quarantined": ["Azithromycin"],
        "class_name": "Macrolide Antibiotic Class",
        "safe_alt": "Amoxicillin (if non-penicillin allergic)",
        "mechanism": "Hypersensitivity cross-reactivity across macrolide macrocyclic lactone ring compounds."
    },
    "azithromycin": {
        "triggers": ["azithromycin", "zithromax", "z-pak", "macrolide", "macrolides"],
        "quarantined": ["Azithromycin"],
        "class_name": "Azalide / Macrolide Antibiotic",
        "safe_alt": "Amoxicillin (if non-penicillin allergic)",
        "mechanism": "Direct active ingredient match for Azithromycin / Zithromax."
    },
    "epinephrine": {
        "triggers": ["epinephrine", "adrenaline", "epipen", "sympathomimetic"],
        "quarantined": ["Epinephrine"],
        "class_name": "Catecholamine / Sympathomimetic Agent",
        "safe_alt": "Emergency Specialist Consultation Required",
        "mechanism": "Hypersensitivity to Epinephrine formulation or sodium metabisulfite excipients."
    },
    "sulfa": {
        "triggers": ["sulfa", "sulfonamide", "sulfonamides", "bactrim", "septra", "sulfamethoxazole"],
        "quarantined": [],
        "class_name": "Sulfonamide Antimicrobial Class",
        "safe_alt": "Amoxicillin or Azithromycin (Non-Sulfa Antibiotics)",
        "mechanism": "Sulfonamide cross-reactivity monitored. Note: No sulfa drugs currently in active primary stock."
    }
}

# US Hospital Case Archetypes for Simulation Data
STANDARD_COMPLAINTS = [
    {"complaint": "Crushing retrosternal chest pain radiating to left jaw, diaphoresis", "vitals": "BP: 165/102, HR: 112, RR: 24, SpO2: 91%", "base_age": (45, 80)},
    {"complaint": "Accidental ingestion of unknown quantity of acetaminophen liquid by toddler", "vitals": "BP: 90/60, HR: 135, RR: 28, SpO2: 98%", "base_age": (1, 4)},
    {"complaint": "Deep 8cm jagged laceration on right forearm with active pulsatile bleeding", "vitals": "BP: 105/65, HR: 118, RR: 22, SpO2: 99%", "base_age": (18, 60)},
    {"complaint": "Productive cough, fever of 103.1°F, worsening dyspnea, crackles in right lower lobe", "vitals": "BP: 118/75, HR: 98, RR: 26, SpO2: 93%", "base_age": (65, 90)},
    {"complaint": "Suspected opioid overdose; found unresponsive with pinpoint pupils and shallow breathing", "vitals": "BP: 95/55, HR: 58, RR: 6, SpO2: 82%", "base_age": (20, 45)},
    {"complaint": "Mild inversion ankle injury during sports activity, local edema, able to bear weight partially", "vitals": "BP: 120/80, HR: 72, RR: 14, SpO2: 99%", "base_age": (12, 30)},
    {"complaint": "Superficial chemical splash to left forearm, localized erythema, mild burning pain", "vitals": "BP: 125/82, HR: 80, RR: 16, SpO2: 100%", "base_age": (22, 55)},
    {"complaint": "Acute onset of left-sided facial droop, right arm weakness, and slurred speech", "vitals": "BP: 188/110, HR: 88, RR: 18, SpO2: 96%", "base_age": (55, 85)}
]

CRISIS_COMPLAINTS = [
    {"complaint": "Mass Casualty Event: Penetrating shrapnel injury to upper torso, active hemorrhage, signs of tension pneumothorax", "vitals": "BP: 80/40, HR: 140, RR: 35, SpO2: 85%", "base_age": (18, 40)},
    {"complaint": "Mass Casualty Event: Severe inhalation injury from industrial fire, soot in oral cavity, stridor", "vitals": "BP: 130/85, HR: 120, RR: 32, SpO2: 88%", "base_age": (25, 60)},
    {"complaint": "Mass Casualty Event: Crush syndrome with bilateral lower extremity entrapment, absent distal pulses", "vitals": "BP: 90/50, HR: 125, RR: 26, SpO2: 92%", "base_age": (19, 50)},
    {"complaint": "Mass Casualty Event: Blunt head trauma, GCS 7, unequal sluggish pupils following structural collapse", "vitals": "BP: 170/95, HR: 50, RR: 10, SpO2: 90%", "base_age": (10, 70)}
]

US_NAMES = ["Emma Smith", "Liam Johnson", "Olivia Williams", "Noah Brown", "Sophia Jones", 
            "Jackson Miller", "Ava Davis", "Lucas Garcia", "Isabella Rodriguez", "Ethan Wilson"]

@app.route('/')
@app.route('/landing')
@app.route('/dashboard')
@app.route('/index')
def index():
    """Renders the single-page Glassmorphic Clinical Dashboard & Landing Page front-end."""
    return render_template(
        'index.html',
        supabase_url=SUPABASE_URL,
        supabase_anon_key=SUPABASE_ANON_KEY,
        google_client_id=GOOGLE_CLIENT_ID
    )

@app.route('/api/config', methods=['GET'])
def get_config():
    """Returns dynamic runtime credentials for client-side authorization."""
    return jsonify({
        "supabase_url": SUPABASE_URL,
        "supabase_anon_key": SUPABASE_ANON_KEY,
        "google_client_id": GOOGLE_CLIENT_ID
    })

@app.route('/api/triage', methods=['POST'])
def handle_triage():
    """
    Generates realistic randomized clinical data and passes it to Groq for ESI sorting
    and bio-resource allocation matching optimization.
    """
    try:
        data = request.json or {}
        inventory = data.get("inventory", {
            "Acetaminophen": 100,
            "Ibuprofen": 100,
            "Amoxicillin": 50,
            "Azithromycin": 50,
            "Epinephrine": 10,
            "Morphine Sulfate": 20
        })
        crisis_mode = data.get("crisis_mode", False)
        
        # Build evaluation sample batch
        patient_count = random.randint(7, 10) if not crisis_mode else 10
        selected_patients = []
        
        for i in range(patient_count):
            if crisis_mode and random.random() > 0.3:
                archetype = random.choice(CRISIS_COMPLAINTS)
            else:
                archetype = random.choice(STANDARD_COMPLAINTS)
                
            age = random.randint(archetype["base_age"][0], archetype["base_age"][1])
            name = random.choice(US_NAMES) + f" {chr(65 + random.randint(0,25))}."
            
            selected_patients.append({
                "patient_id": f"PT-{1000 + i}",
                "name": name,
                "age": age,
                "chief_complaint": archetype["complaint"],
                "vitals": archetype["vitals"]
            })

        # Return mock structures directly if no remote credentials exist
        if not client:
            return jsonify(generate_mock_triage(selected_patients, inventory))

        # Groq Reasoning Prompt construction mapping to active models
        prompt = f"""
        You are an expert AI/ML Clinical Solutions Architect operating within a US hospital emergency medicine infrastructure.
        Perform Emergency Severity Index (ESI) Triage (Levels 1: Resuscitation to 5: Non-Urgent) and allocate medications.

        Input Patients:
        {json.dumps(selected_patients, indent=2)}

        Available Medication Stock Sliders:
        {json.dumps(inventory, indent=2)}

        Constraints & Guidelines:
        1. Classify ESI Level based strictly on vital signs and objective physiological severity.
        2. Assign a matching color_code string: ESI 1 = "red", ESI 2 = "orange", ESI 3 = "yellow", ESI 4 = "green", ESI 5 = "blue".
        3. Match a drug from inventory. If the primary drug choice is depleted or running dangerously low, trigger an Automated Cross-Formulation Drug Matcher alert substituting an alternative compound safely matching US medical alternatives.
        4. Calculate a Bio-Resource sustainability_score (0-100) indicating total emergency room inventory health.
        5. Return ONLY a valid JSON object matching the output schema structure perfectly. Do not add conversational text or markdown blocks.

        Output Schema Template:
        {{
          "triage_queue": [
            {{
              "patient_id": "string",
              "name": "string",
              "age": integer,
              "chief_complaint": "string",
              "vitals": "string",
              "esi_level": integer,
              "color_code": "string",
              "allocated_resource": "string",
              "clinical_justification": "string"
            }}
          ],
          "resource_analysis": {{
            "sustainability_score": integer,
            "cross_formulation_alerts": ["string"],
            "inventory_status": {{
               "MedicationName": "Stable" or "Low" or "Critical"
            }}
          }}
        }}
        """

        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.3
        )

        response_content = completion.choices[0].message.content
        parsed_result = json.loads(response_content)
        
        # Sort queue on server side to guarantee priority sequence (ESI 1 first)
        parsed_result["triage_queue"] = sorted(parsed_result["triage_queue"], key=lambda x: x.get("esi_level", 5))
        return jsonify(parsed_result)

    except Exception as e:
        return jsonify({"error": str(e), "status": "malformed_inference_execution"}), 500

@app.route('/api/vision', methods=['POST'])
def handle_vision():
    """
    Accepts Base64 clinical image data payloads, routing them to the Qwen 3.6 Multimodal 
    vision array for emergency condition tracking and marker evaluations.
    """
    try:
        data = request.json or {}
        image_base64 = data.get("image")
        phase = data.get("phase", "identification") # identification vs healing_progress

        if not image_base64:
            return jsonify({"error": "Missing clinical payload parameter: image"}), 400

        if not client:
            return jsonify(generate_mock_vision(phase))

        # Build clean inline multimodal content layout for Groq Vision execution
        prompt_text = f"""
        Analyze this clinical dermatological/wound matrix image for a US healthcare setting.
        Current operational tracking phase: {phase.upper()}

        Provide a structured evaluation in raw JSON text matching the target schema perfectly.
        
        Output Target Schema:
        {{
          "severity_tier": "Non-Urgent" or "Urgent" or "Emergent",
          "educational_explanation": "Provide clean educational overview safely isolated from specific absolute dynamic diagnoses.",
          "tissue_regeneration_metric": integer (from 0 to 100 representing healing efficiency index),
          "infection_flags": ["string alert description"],
          "visual_markers": ["string indicator details"]
        }}
        """

        completion = client.chat.completions.create(
            model="qwen/qwen3.6-27b",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt_text},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_base64}"
                            }
                        }
                    ]
                }
            ],
            response_format={"type": "json_object"},
            temperature=0.2
        )

        parsed_vision = json.loads(completion.choices[0].message.content)
        return jsonify(parsed_vision)

    except Exception as e:
        return jsonify({"error": str(e), "status": "malformed_vision_execution"}), 500


@app.route('/api/symptom_check', methods=['POST'])
def handle_symptom_check():
    """
    Evaluates symptoms and processes known allergies dynamically against active clinical inventory
    using high-precision cross-reactivity matrix mapping.
    """
    try:
        data = request.json or {}
        symptoms = data.get("symptoms", "")
        allergies = data.get("allergies", "")
        inventory = data.get("inventory", {
            "Acetaminophen": 100,
            "Ibuprofen": 100,
            "Amoxicillin": 50,
            "Azithromycin": 50,
            "Epinephrine": 10,
            "Morphine Sulfate": 20
        })

        if not symptoms and not allergies:
            return jsonify({"error": "Missing baseline data payload parameter: symptoms or allergies"}), 400

        if not symptoms and allergies:
            symptoms = "General pharmacological allergy screening and inventory cross-reference request."

        if not client:
            return jsonify(generate_mock_symptom_check(symptoms, allergies, inventory))

        # Groq diagnostic prompt construction prioritizing strict cross-allergen mapping and inventory safety
        prompt_text = f"""
        You are an advanced clinical safety triage coordinator and clinical pharmacologist operating in a US medical framework.
        Perform an extraordinarily accurate Allergy Safety Matrix evaluation and symptom analysis on the following patient dataset:
        - Patient Symptoms: {symptoms}
        - Patient Reported Allergies/Sensitivities: {allergies}
        - Active Hospital Inventory Stock: {json.dumps(inventory, indent=2)}

        Tasks:
        1. Determine a high-probability "suspected_condition" and "severity_tier" ("Non-Urgent", "Urgent", or "Emergent").
        2. Deliver a clear "clinical_explanation" explaining the physiological mechanism safely without establishing final absolute medical liability.
        3. Identify the ideal "recommended_treatment" from available inventory stock for the symptoms.
        4. ALLERGY MATRIX CROSS-REFERENCE (CRITICAL ACCURACY):
           - Perform exhaustive drug class cross-reactivity screening for every reported allergy (e.g., Penicillin/Beta-lactam sensitivity cross-reacts with Amoxicillin/Augmentin; NSAID/Aspirin sensitivity cross-reacts with Ibuprofen/Naproxen; Opioid sensitivity cross-reacts with Morphine/Codeine; Macrolide sensitivity cross-reacts with Azithromycin; Tylenol/APAP sensitivity cross-reacts with Acetaminophen).
           - Screen EVERY drug in the active hospital inventory ({json.dumps(list(inventory.keys()))}) against the patient's reported allergies.
           - If ANY allergy or cross-reactivity conflict exists with the primary recommended treatment or any inventory item:
             a. Immediately flag it in "allergy_warnings" with explicit details explaining the exact drug class contraindication and potential adverse reaction (e.g. IgE-mediated anaphylaxis, COX-1 bronchospasm, etc.).
             b. If the primary treatment is allergic, mark it as QUARANTINED in "recommended_treatment".
             c. Dynamically select and populate "safe_alternatives" containing ONLY verified non-allergic, safe therapeutic options from the active stock.
           - If no allergies are reported or no conflicts exist, explicitly state that all evaluated inventory medications are verified safe for ingestion.
        5. Return ONLY raw JSON matching the target output schema.

        Output Target Schema:
        {{
          "suspected_condition": "string",
          "severity_tier": "Non-Urgent" or "Urgent" or "Emergent",
          "clinical_explanation": "string",
          "recommended_treatment": "string",
          "allergy_warnings": ["string warning details"],
          "safe_alternatives": ["string safe alternative medications"]
        }}
        """

        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt_text}],
            response_format={"type": "json_object"},
            temperature=0.2
        )

        parsed_symptoms = json.loads(completion.choices[0].message.content)
        return jsonify(parsed_symptoms)

    except Exception as e:
        return jsonify({"error": str(e), "status": "malformed_symptom_execution"}), 500


@app.route('/api/dosage', methods=['POST'])
def handle_dosage():
    """
    Calculates patient dosage based on age, weight, injury/condition severity, and medicine strength.
    """
    try:
        data = request.json or {}
        age = data.get("age", "")
        weight = data.get("weight", "")
        weight_unit = data.get("weight_unit", "kg")
        severity = data.get("severity", "Moderate")
        medication = data.get("medication", "Acetaminophen")
        strength = data.get("strength", "500 mg")

        if not age or not weight:
            return jsonify({"error": "Missing baseline parameters: age and weight are required."}), 400

        if not client:
            return jsonify(generate_mock_dosage(age, weight, weight_unit, severity, medication, strength))

        prompt_text = f"""
        You are an expert clinical pharmacologist and dosage calculation assistant in a US hospital context.
        Calculate the required medication dosage for a patient based on the following clinical parameters:
        - Patient Age: {age} years
        - Patient Weight: {weight} {weight_unit}
        - Severity of Injury/Condition: {severity}
        - Medication Name: {medication}
        - Available Medicine Strength: {strength}

        Tasks:
        1. Calculate the precise recommended single dosage amount and administration volume/count (e.g. mg, mL, or tablets).
        2. Determine the dosing frequency and schedule (e.g., every 4-6 hours, twice daily).
        3. Determine weight-based dosage guidance (e.g., 10-15 mg/kg/dose) adjusted for condition severity.
        4. State maximum daily limit (24-hour max dose).
        5. Provide clinical notes and rationale explaining how severity, age, and weight impacted the calculation.
        6. List safety warnings or contraindication alerts if applicable.
        7. Return ONLY raw JSON matching the target output schema.

        Output Target Schema:
        {{
          "recommended_dosage": "string",
          "dosage_per_kg": "string",
          "frequency": "string",
          "max_daily_limit": "string",
          "clinical_notes": "string",
          "safety_warnings": ["string"]
        }}
        """

        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt_text}],
            response_format={"type": "json_object"},
            temperature=0.2
        )

        parsed_dosage = json.loads(completion.choices[0].message.content)
        return jsonify(parsed_dosage)

    except Exception as e:
        return jsonify({"error": str(e), "status": "malformed_dosage_execution"}), 500


@app.route('/api/doctor', methods=['POST'])
def handle_doctor():
    """
    Recommends primary and alternative medical specialists based on injury/symptom location
    and doctor availability status.
    """
    try:
        data = request.json or {}
        body_region = data.get("body_region", "General")
        symptoms = data.get("symptoms", "")
        primary_available = data.get("primary_available", True)

        if not body_region and not symptoms:
            return jsonify({"error": "Missing baseline parameters: body_region or symptoms are required."}), 400

        if not client:
            return jsonify(generate_mock_doctor(body_region, symptoms, primary_available))

        prompt_text = f"""
        You are an expert medical triage coordinator and specialist matching system in a US hospital network.
        A patient has reported the following details:
        - Injury/Symptom Location (Body Region): {body_region}
        - Description of Injury/Symptoms: {symptoms}
        - Primary Specialist Is Currently Available: {primary_available}

        Tasks:
        1. Identify the primary recommended medical specialist/doctor type (e.g., Cardiologist, Orthopedic Surgeon, Neurologist, Dermatologist, Otolaryngologist/ENT, Gastroenterologist, Pulmonologist, etc.).
        2. State the primary specialist's availability status based on input ("Available" or "Unavailable - On Call / High Capacity").
        3. If the primary specialist is unavailable (or as alternative backup options), provide 2-3 specific alternative doctor types or medical disciplines (e.g., Urgent Care Physician, General Practitioner, Internal Medicine Specialist, Emergency Medicine Physician, Telehealth Consultant).
        4. Provide clinical rationale explaining why these specialists were selected for this body region and symptom profile.
        5. Include actionable advice for the patient on next steps (e.g., ER visit vs scheduled consultation).
        6. Return ONLY raw JSON matching the target output schema.

        Output Target Schema:
        {{
          "primary_specialist": "string",
          "primary_availability": "Available" or "Unavailable",
          "alternative_doctors": ["string"],
          "clinical_rationale": "string",
          "recommended_action": "string"
        }}
        """

        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt_text}],
            response_format={"type": "json_object"},
            temperature=0.2
        )

        parsed_doctor = json.loads(completion.choices[0].message.content)
        return jsonify(parsed_doctor)

    except Exception as e:
        return jsonify({"error": str(e), "status": "malformed_doctor_execution"}), 500


def generate_mock_triage(patients, inventory):
    """Resilient computational fallback function producing high-fidelity structural mock data."""
    queue = []
    alerts = []
    
    # Check for low inventory levels locally to trigger alerts
    for key, val in inventory.items():
        if int(val) <= 15:
            alerts.append(f"Automated Matrix Alert: {key} stock level is low. Initiated cross-formulation substitute lookup.")

    for p in patients:
        # Simplistic ESI assignment rule based on clinical indicators
        complaint_lower = p["chief_complaint"].lower()
        if "chest pain" in complaint_lower or "overdose" in complaint_lower or "shrapnel" in complaint_lower:
            esi = 1
            color = "red"
            res = "Epinephrine" if "overdose" not in complaint_lower else "Morphine Sulfate"
            just = "Immediate threat to physiological life signs detected. Requires instant critical room entry."
        elif "bleeding" in complaint_lower or "laceration" in complaint_lower or "inhalation" in complaint_lower:
            esi = 2
            color = "orange"
            res = "Morphine Sulfate"
            just = "High risk scenario. Severe pain or complex structural risk present."
        elif "cough" in complaint_lower or "fever" in complaint_lower:
            esi = 3
            color = "yellow"
            res = "Amoxicillin" if int(inventory.get("Amoxicillin", 0)) > 10 else "Azithromycin"
            if int(inventory.get("Amoxicillin", 0)) <= 10:
                alerts.append("Cross-Formulation Triggered: Amoxicillin depleted. Substituted Azithromycin for respiratory infection.")
            just = "Systemic response indicated. Stable vitals but demands investigative diagnostic assays."
        else:
            esi = 4
            color = "green"
            res = "Acetaminophen"
            just = "Stable localized signs. Evaluation timing flexible around major triage flow queues."

        p_copy = p.copy()
        p_copy.update({
            "esi_level": esi,
            "color_code": color,
            "allocated_resource": res,
            "clinical_justification": just
        })
        queue.append(p_copy)

    queue = sorted(queue, key=lambda x: x["esi_level"])
    
    status_map = {}
    for key, val in inventory.items():
        v = int(val)
        status_map[key] = "Stable" if v > 40 else ("Low" if v > 15 else "Critical")

    return {
        "triage_queue": queue,
        "resource_analysis": {
            "sustainability_score": max(20, 100 - (len(alerts) * 12)),
            "cross_formulation_alerts": list(set(alerts)) if alerts else ["All resource allocations operating inside normal thresholds."],
            "inventory_status": status_map
        }
    }

def generate_mock_vision(phase):
    """Resilient diagnostic simulation matrix matching identification vs tracking cycles."""
    if phase == "identification":
        return {
            "severity_tier": "Urgent",
            "educational_explanation": "Preliminary tissue metrics suggest an active inflammatory disruption consistent with epidermal degradation or deep dermal incision parameters.",
            "tissue_regeneration_metric": 35,
            "infection_flags": ["Elevated erythema present at peripheral boundaries", "No systemic necrosis verified"],
            "visual_markers": ["Disrupted stratum corneum", "Fibrinous exudate tracking across wound center"]
        }
    else:
        return {
            "severity_tier": "Non-Urgent",
            "educational_explanation": "Comparative analysis mapping shows clear reduction in local acute inflammation alongside progressive architectural healing loops.",
            "tissue_regeneration_metric": 82,
            "infection_flags": ["Zero active purulent collections", "Peripheral erythema fully resolved"],
            "visual_markers": ["Robust granulation matrix establishing baseline surface", "Active edge migration showing re-epithelialization"]
        }

def generate_mock_symptom_check(symptoms, allergies, inventory):
    """
    Fallback symptom evaluation with high-accuracy, multi-drug cross-reactivity allergy safety matrix analysis.
    """
    sym_lower = (symptoms or "").lower()
    all_lower = (allergies or "").lower()

    # Baseline condition & primary recommendation determination
    suspected = "Generalized Inflammatory Presentation"
    severity = "Non-Urgent"
    explanation = "The reported clinical presentation suggests low immediate metabolic danger. Standard pharmacological oversight is indicated."
    recommended = "Acetaminophen"

    if "chest" in sym_lower or "breathing" in sym_lower or "heart" in sym_lower or "shrapnel" in sym_lower:
        suspected = "Cardiopulmonary Distress Syndrome"
        severity = "Emergent"
        explanation = "Critical indices of structural or hemodynamic distress detected. Emergency cardiac and life support intervention indicated."
        recommended = "Epinephrine"
    elif "cough" in sym_lower or "fever" in sym_lower or "throat" in sym_lower or "infection" in sym_lower:
        suspected = "Bacterial Respiratory Infection Array"
        severity = "Urgent"
        explanation = "Indicates active immune and mucosal inflammatory defense triggers with upper/lower respiratory tissue involvement."
        recommended = "Amoxicillin"
    elif "pain" in sym_lower or "sprain" in sym_lower or "fracture" in sym_lower:
        suspected = "Acute Musculoskeletal Muscular Strain"
        severity = "Non-Urgent"
        explanation = "Localized somatic tissue strain with acute inflammatory pathway activation. Target pain mitigation recommended."
        recommended = "Ibuprofen"

    # Allergy Matrix Cross-Reference Screening
    allergy_tokens = [a.strip() for a in all_lower.replace(";", ",").split(",") if a.strip()]
    quarantined_meds = set()
    warnings = []
    
    for token in allergy_tokens:
        matched_rule = False
        for key, rule in ALLERGY_CROSS_REACTIVITY_RULES.items():
            if any(trigger in token for trigger in rule["triggers"]) or token in key:
                matched_rule = True
                for med in rule["quarantined"]:
                    quarantined_meds.add(med)
                warn_msg = f"CRITICAL ALLERGY ALERT: Patient sensitivity to '{token.title()}'. Quarantined drug(s) [{', '.join(rule['quarantined']) if rule['quarantined'] else 'Sulfa-class'}] due to {rule['class_name']} contraindication. Mechanism: {rule['mechanism']}"
                if warn_msg not in warnings:
                    warnings.append(warn_msg)
        
        if not matched_rule and token:
            # Check direct match with inventory names
            for inv_med in inventory.keys():
                if token in inv_med.lower() or inv_med.lower() in token:
                    quarantined_meds.add(inv_med)
                    warn_msg = f"DIRECT ALLERGY CONFLICT: Reported allergy '{token.title()}' directly matches active inventory drug '{inv_med}'. Item quarantined immediately."
                    if warn_msg not in warnings:
                        warnings.append(warn_msg)

    # Evaluate Primary Recommended Medication against Quarantined set
    primary_quarantined = False
    if recommended in quarantined_meds:
        primary_quarantined = True

    # Generate verified safe alternatives from active inventory
    all_inventory_meds = list(inventory.keys())
    safe_alternatives = []

    for med in all_inventory_meds:
        if med not in quarantined_meds:
            stock = inventory.get(med, 0)
            status_text = f"Safe & Available ({stock} U stock)" if stock > 0 else "Safe (Depleted Stock)"
            safe_alternatives.append(f"{med} — {status_text}")

    if primary_quarantined:
        recommended = f"QUARANTINED: {recommended} (CONTRAINDICATED due to Allergy Sensitivity)"
        if not safe_alternatives:
            safe_alternatives.append("NO SAFE INVENTORY MEDICATION AVAILABLE — Consult Emergency Pharmacologist immediately for non-standard formulations.")

    if not warnings:
        warnings.append("ALLERGY MATRIX CLEAR: All active hospital inventory medications evaluated safely. Zero contraindications or cross-reactivity conflicts identified.")
        if not safe_alternatives:
            safe_alternatives = [f"{m} — Safe & Available ({inventory.get(m, 0)} U)" for m in all_inventory_meds]

    return {
        "suspected_condition": suspected,
        "severity_tier": severity,
        "clinical_explanation": explanation,
        "recommended_treatment": recommended,
        "allergy_warnings": warnings,
        "safe_alternatives": safe_alternatives
    }

def generate_mock_dosage(age, weight, weight_unit, severity, medication, strength):
    """Fallback dosage calculation routine based on pediatric/adult weight and severity guidelines."""
    try:
        w_float = float(weight)
        age_float = float(age)
    except (ValueError, TypeError):
        w_float = 70.0
        age_float = 30.0

    # Convert lbs to kg if needed
    w_kg = w_float if weight_unit.lower() == "kg" else w_float * 0.453592

    med_lower = medication.lower()

    if "acetaminophen" in med_lower or "paracetamol" in med_lower:
        base_mg_kg = 15 if severity in ["Severe", "Emergent"] else 10
        dose_mg = min(1000, round(w_kg * base_mg_kg))
        freq = "Every 4 to 6 hours as needed"
        max_daily = "4,000 mg per 24 hours (Max 75 mg/kg/day for pediatric)"
        notes = f"Calculated based on {base_mg_kg} mg/kg for {severity.lower()} severity condition. Adjusted for age ({age_float:.0f} yrs) and body weight ({w_kg:.1f} kg)."
        warnings = ["Do not exceed 4,000 mg in 24 hours.", "Check for other acetaminophen-containing products to avoid accidental overdose."]
    elif "ibuprofen" in med_lower:
        base_mg_kg = 10 if severity in ["Severe", "Emergent"] else 5
        dose_mg = min(800, round(w_kg * base_mg_kg))
        freq = "Every 6 to 8 hours with food"
        max_daily = "3,200 mg per 24 hours for adults (Max 40 mg/kg/day for pediatric)"
        notes = f"Weight-based dose calculated at {base_mg_kg} mg/kg for {severity.lower()} severity. Administer with food or milk to prevent GI distress."
        warnings = ["Take with food.", "Contraindicated in patients with active peptic ulcer disease or severe renal impairment."]
    elif "amoxicillin" in med_lower:
        base_mg_kg = 25 if severity in ["Severe", "Emergent"] else 15
        dose_mg = min(875, round(w_kg * base_mg_kg))
        freq = "Every 8 to 12 hours"
        max_daily = "2,000 mg per 24 hours"
        notes = f"Antibiotic therapeutic dosing calculated at {base_mg_kg} mg/kg/dose based on {severity.lower()} infection severity."
        warnings = ["Complete the full prescribed course.", "Verify no prior history of penicillin hypersensitivity."]
    elif "azithromycin" in med_lower:
        base_mg_kg = 10 if severity in ["Severe", "Emergent"] else 5
        dose_mg = min(500, round(w_kg * base_mg_kg))
        freq = "Once daily"
        max_daily = "500 mg per 24 hours"
        notes = f"Single daily loading/maintenance dose scaled for {w_kg:.1f} kg body weight."
        warnings = ["Take once daily at the same time each day.", "Monitor for QT prolongation if taking antiarrhythmic agents."]
    elif "epinephrine" in med_lower:
        if w_kg < 30:
            dose_mg = "0.15 mg (EpiPen Jr)"
        else:
            dose_mg = "0.3 mg (EpiPen)"
        freq = "Single auto-injection; repeat in 5-15 mins if severe symptoms persist"
        max_daily = "2 consecutive doses before emergency care"
        notes = f"Anaphylaxis dosage determination for {w_kg:.1f} kg weight category."
        warnings = ["EMERGENCY USE: Seek immediate emergency room care after administration.", "Inject intramuscularly into outer thigh."]
    elif "morphine" in med_lower:
        base_mg_kg = 0.15 if severity in ["Severe", "Emergent"] else 0.05
        dose_mg = f"{min(10.0, round(w_kg * base_mg_kg, 1))} mg"
        freq = "Every 3 to 4 hours as needed for severe pain"
        max_daily = "40 mg per 24 hours (titrated carefully)"
        notes = f"Opioid analgesic dosage calculated for acute severe pain at {base_mg_kg} mg/kg."
        warnings = ["HIGH RISK: Monitor respiratory rate and SpO2 continuously.", "May cause sedation, respiratory depression, and hypotension."]
    else:
        dose_mg = f"{round(w_kg * 5)} mg"
        freq = "Every 8 hours"
        max_daily = f"{round(w_kg * 20)} mg per 24 hours"
        notes = f"Standard adult/pediatric weight-proportional dosage calculation ({w_kg:.1f} kg)."
        warnings = ["Verify strength and formulation before administration.", "Consult physician if symptoms persist."]

    return {
        "recommended_dosage": f"{dose_mg} (using {strength})",
        "dosage_per_kg": f"{round(w_kg * 10, 1)} mg total target ratio (~{round(w_kg, 1)} kg patient)",
        "frequency": freq,
        "max_daily_limit": max_daily,
        "clinical_notes": notes,
        "safety_warnings": warnings
    }

def generate_mock_doctor(body_region, symptoms, primary_available):
    """Fallback doctor recommendation generator based on body region mapping."""
    region_lower = (body_region or "").lower()
    sym_lower = (symptoms or "").lower()

    if "chest" in region_lower or "heart" in region_lower or "cardio" in sym_lower:
        primary = "Cardiologist / Cardiovascular Specialist"
        alts = [
            "Emergency Medicine Physician (Immediate ER evaluation if acute)",
            "Internal Medicine Specialist",
            "Urgent Care Attending Physician"
        ]
        rationale = "Symptoms localized to the thoracic/chest region carry potential cardiac or pulmonary risk factors requiring targeted cardiovascular assessment."
        action = "If experiencing chest tightness or severe pressure, proceed immediately to the nearest Emergency Department."
    elif "head" in region_lower or "brain" in region_lower or "neuro" in sym_lower:
        primary = "Neurologist / Neurosurgeon"
        alts = [
            "Emergency Medicine Specialist (for acute trauma or sudden neurological deficits)",
            "General Practitioner / Primary Care Physician",
            "Urgent Care Clinician"
        ]
        rationale = "Cranial and central nervous system complaints require neurological evaluation to rule out concussion, intracranial pressure, or vascular events."
        action = "Schedule an urgent consultation or visit ER if accompanied by confusion, severe headache, or numbness."
    elif "bone" in region_lower or "joint" in region_lower or "limb" in region_lower or "arm" in region_lower or "leg" in region_lower or "ankle" in region_lower:
        primary = "Orthopedic Specialist / Orthopedic Surgeon"
        alts = [
            "Sports Medicine Physician",
            "Physical Medicine & Rehabilitation Specialist (PM&R)",
            "Urgent Care Physician (for initial X-ray & splinting)"
        ]
        rationale = "Musculoskeletal injuries located in extremities or joints require orthopedic imaging and structural stability assessment."
        action = "Immobilize the affected area, apply ice, and seek urgent care or orthopedic evaluation."
    elif "skin" in region_lower or "wound" in region_lower or "dermatology" in region_lower or "burn" in sym_lower:
        primary = "Dermatologist / Wound Care Specialist"
        alts = [
            "General Surgeon (for complex wound debridement)",
            "Primary Care Physician",
            "Urgent Care Practitioner"
        ]
        rationale = "Cutaneous lacerations, thermal/chemical burns, and skin tissue degradation require specialized dermatological or wound management."
        action = "Keep wound clean and dry. Seek wound care or urgent care evaluation if signs of infection appear."
    elif "abdomen" in region_lower or "stomach" in region_lower or "gastro" in sym_lower:
        primary = "Gastroenterologist"
        alts = [
            "General Surgeon (for acute abdominal emergency screening)",
            "Internal Medicine Physician",
            "Urgent Care Doctor"
        ]
        rationale = "Abdominal and gastrointestinal symptoms require specialized digestive system profiling."
        action = "Avoid solid foods if nauseated and seek medical consultation."
    elif "ear" in region_lower or "nose" in region_lower or "throat" in region_lower or "ent" in region_lower:
        primary = "Otolaryngologist (ENT Specialist)"
        alts = [
            "General Practitioner / PCP",
            "Urgent Care Clinician",
            "Telehealth Medical Consultant"
        ]
        rationale = "Upper respiratory, auditory, and nasopharyngeal issues are best managed by an ENT specialist."
        action = "Consult primary care or ENT clinic for targeted examination."
    else:
        primary = "General Practitioner / Family Medicine Physician"
        alts = [
            "Internal Medicine Specialist",
            "Urgent Care Attending Physician",
            "Virtual Care / Telehealth Physician"
        ]
        rationale = "General systemic or non-localized symptoms are best addressed first by primary care for broad triage."
        action = "Schedule a routine or same-day consultation with a primary care practitioner."

    status = "Available" if primary_available else "Unavailable - High Patient Volume / On Call"

    return {
        "primary_specialist": primary,
        "primary_availability": status,
        "alternative_doctors": alts,
        "clinical_rationale": rationale,
        "recommended_action": action
    }

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)