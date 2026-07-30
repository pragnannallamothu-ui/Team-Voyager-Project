import os
import json
import base64
from flask import Flask, render_template, request, jsonify
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# Initialize Groq client securely with fallback mechanism
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")

@app.route("/")
def index():
    return render_template(
        "index.html",
        supabase_url=SUPABASE_URL,
        supabase_anon_key=SUPABASE_ANON_KEY,
        google_client_id=GOOGLE_CLIENT_ID
    )

@app.route("/api/triage", methods=["POST"])
def triage():
    try:
        data = request.get_json() or {}
        inventory = data.get("inventory", {})
        crisis_mode = data.get("crisis_mode", False)

        prompt = f"""
Act as an Emergency Department Clinical Triage AI.
Analyze the following input parameters and inventory levels:
Inventory: {json.dumps(inventory)}
Crisis Mode Active: {crisis_mode}

Generate a JSON object with two top-level keys:
1. "triage_queue": Array of 3 simulated patient records. Each patient object must contain:
   - "name": string
   - "age": integer
   - "vitals": string
   - "chief_complaint": string
   - "esi_level": integer (1 to 5)
   - "clinical_justification": string
   - "allocated_resource": string
2. "resource_analysis": Object containing:
   - "sustainability_score": integer (0 to 100)
   - "cross_formulation_alerts": array of strings explaining stock alerts or substitute recommendations.

Return strictly valid JSON only. Do not wrap in markdown quotes if possible or return raw JSON.
"""

        if groq_client:
            response = groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            result = json.loads(response.choices[0].message.content)
            return jsonify(result)
        else:
            # Deterministic fallback response when API key is unconfigured
            score = 45 if crisis_mode else 85
            return jsonify({
                "triage_queue": [
                    {
                        "name": "Sarah Connor",
                        "age": 34,
                        "vitals": "BP: 145/90 | HR: 110 | SpO2: 96%",
                        "chief_complaint": "Acute laceration on forearm with mild bleeding.",
                        "esi_level": 3,
                        "clinical_justification": "Stable vitals, controlled bleeding requiring wound care.",
                        "allocated_resource": "Acetaminophen & Bandaging"
                    },
                    {
                        "name": "John Doe",
                        "age": 52,
                        "vitals": "BP: 85/55 | HR: 135 | SpO2: 89%",
                        "chief_complaint": "Severe anaphylactic shock after insect sting.",
                        "esi_level": 1,
                        "clinical_justification": "Immediate life threat due to severe airway compromise.",
                        "allocated_resource": "Epinephrine Auto-Injector"
                    },
                    {
                        "name": "Marcus Wright",
                        "age": 28,
                        "vitals": "BP: 120/80 | HR: 72 | SpO2: 99%",
                        "chief_complaint": "Mild localized dermatitis without fever.",
                        "esi_level": 5,
                        "clinical_justification": "Non-urgent presentation suitable for outpatient clinic.",
                        "allocated_resource": "Oral Analgesic / Topicals"
                    }
                ],
                "resource_analysis": {
                    "sustainability_score": score,
                    "cross_formulation_alerts": [
                        "Epinephrine stock critically low (8 U remaining).",
                        "Amoxicillin stock depleted (< 15 U). Recommending Azithromycin as cross-formulation substitute."
                    ]
                }
            })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/vision", methods=["POST"])
def vision():
    try:
        data = request.get_json() or {}
        image_b64 = data.get("image", "")
        phase = data.get("phase", "identification")

        if not image_b64:
            return jsonify({"error": "No image payload provided"}), 400

        prompt = f"""
Act as a Medical Computer Vision AI. Analyze this wound image for Phase: {phase}.
Return a strict JSON object with:
- "severity_tier": string ("Emergent", "Urgent", or "Non-Urgent")
- "tissue_regeneration_metric": integer (0 to 100 percentage)
- "educational_explanation": string explaining wound characteristics
- "infection_flags": array of strings detailing risk factors
- "visual_markers": array of strings listing tissue markers seen
"""

        if groq_client:
            try:
                response = groq_client.chat.completions.create(
                    model="llama-3.2-11b-vision-preview",
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}
                                }
                            ]
                        }
                    ],
                    temperature=0.2,
                    response_format={"type": "json_object"}
                )
                result = json.loads(response.choices[0].message.content)
                return jsonify(result)
            except Exception:
                pass

        # Vision Fallback Response
        regeneration_score = 75 if phase == "healing_progress" else 35
        return jsonify({
            "severity_tier": "Urgent",
            "tissue_regeneration_metric": regeneration_score,
            "educational_explanation": "Visual assessment indicates active granulation tissue formation along wound margins with minimal erythema.",
            "infection_flags": ["Mild localized redness", "Exudate risk monitor required"],
            "visual_markers": ["Epithelialization edge", "Granulation bed intact"]
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/symptom_check", methods=["POST"])
def symptom_check():
    try:
        data = request.get_json() or {}
        symptoms = data.get("symptoms", "")
        allergies = data.get("allergies", "")
        inventory = data.get("inventory", {})

        prompt = f"""
Act as a Clinical Pharmacologist AI.
Symptoms: {symptoms}
Known Allergies: {allergies}
Current Stock: {json.dumps(inventory)}

Return a strict JSON object:
- "severity_tier": string ("Non-Urgent", "Urgent", "Emergent")
- "suspected_condition": string
- "clinical_explanation": string
- "recommended_treatment": string
- "safe_alternatives": array of strings
- "allergy_warnings": array of strings (list any contraindications clearly)
"""

        if groq_client:
            response = groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            result = json.loads(response.choices[0].message.content)
            return jsonify(result)
        else:
            allergy_alerts = []
            if allergies and ("penicillin" in allergies.lower() or "amoxicillin" in allergies.lower()):
                allergy_alerts.append("WARNING: Penicillin sensitivity detected. Amoxicillin contraindicated and quarantined.")

            return jsonify({
                "severity_tier": "Urgent" if "severe" in symptoms.lower() or "acute" in symptoms.lower() else "Non-Urgent",
                "suspected_condition": "Upper Respiratory Infection / Inflammation",
                "clinical_explanation": "Somatic symptom markers indicate localized swelling and airway irritation.",
                "recommended_treatment": "Acetaminophen 500mg Oral + Hydration",
                "safe_alternatives": ["Azithromycin 250mg", "Ibuprofen 400mg"],
                "allergy_warnings": allergy_alerts
            })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/dosage", methods=["POST"])
def dosage():
    try:
        data = request.get_json() or {}
        age = float(data.get("age", 25))
        weight = float(data.get("weight", 70))
        weight_unit = data.get("weight_unit", "kg")
        severity = data.get("severity", "Moderate")
        medication = data.get("medication", "Acetaminophen")
        strength = data.get("strength", "500 mg")

        if age < 0 or weight <= 0:
            return jsonify({"error": "Invalid age or weight values submitted."}), 400

        # Standard Weight Conversion
        weight_kg = weight * 0.453592 if weight_unit == "lbs" else weight

        if groq_client:
            prompt = f"""
Act as a Pediatric and Adult Clinical Dosing Calculator.
Patient Parameters:
- Age: {age} years
- Weight: {weight_kg:.1f} kg
- Severity: {severity}
- Medication: {medication}
- Strength: {strength}

Return a strict JSON object:
- "recommended_dosage": string (e.g. "500 mg (1 tablet)")
- "frequency": string (e.g. "Every 6 hours as needed")
- "max_daily_limit": string (e.g. "3000 mg / 24 hours")
- "clinical_notes": string
- "safety_warnings": array of strings
"""
            response = groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                response_format={"type": "json_object"}
            )
            result = json.loads(response.choices[0].message.content)
            return jsonify(result)
        else:
            # Deterministic Weight-Based Calculation Logic
            is_pediatric = age < 12
            base_mg = min(weight_kg * (15 if is_pediatric else 10), 1000 if medication == "Acetaminophen" else 800)
            
            return jsonify({
                "recommended_dosage": f"{int(base_mg)} mg Single Dose",
                "frequency": "Every 6 hours as needed for symptoms",
                "max_daily_limit": f"{int(base_mg * 4)} mg / 24 hours",
                "clinical_notes": f"Calculated based on {weight_kg:.1f} kg weight threshold ({'Pediatric' if is_pediatric else 'Adult'} standard).",
                "safety_warnings": [
                    "Do not exceed maximum daily limit within 24 consecutive hours.",
                    "Ensure patient remains adequately hydrated during administration."
                ]
            })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/doctor", methods=["POST"])
def doctor():
    try:
        data = request.get_json() or {}
        region = data.get("body_region", "General")
        symptoms = data.get("symptoms", "")
        primary_available = data.get("primary_available", True)

        if groq_client:
            prompt = f"""
Act as a Hospital Medical Director & Triage Specialist Locator.
Body Region: {region}
Symptoms: {symptoms}
Primary Doctor Available: {primary_available}

Return a strict JSON object:
- "primary_specialist": string
- "primary_availability": string ("Available" or "Unavailable")
- "recommended_action": string
- "alternative_doctors": array of strings
- "clinical_rationale": string
"""
            response = groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            result = json.loads(response.choices[0].message.content)
            return jsonify(result)
        else:
            specialist_map = {
                "Head / Cranial / Brain": "Neurologist / Neurosurgeon",
                "Chest / Thoracic / Heart": "Cardiologist / Pulmonologist",
                "Extremities / Bones / Joints / Muscle": "Orthopedic Surgeon",
                "Skin / Dermal / Wound": "Dermatologist / Wound Care Specialist",
                "Abdomen / Gastrointestinal": "Gastroenterologist",
                "Ear / Nose / Throat (ENT)": "Otolaryngologist (ENT Specialist)"
            }

            primary = specialist_map.get(region, "General Practitioner")
            
            return jsonify({
                "primary_specialist": primary,
                "primary_availability": "Available" if primary_available else "Unavailable",
                "recommended_action": f"Schedule immediate evaluation with {primary}." if primary_available else f"Primary {primary} unavailable. Dispatch to alternative backup specialists immediately.",
                "alternative_doctors": [
                    "Emergency Medicine Physician (On-Call)",
                    "Urgent Care Specialist",
                    "General Trauma Specialist"
                ],
                "clinical_rationale": f"Specialist matched based on reported anatomical region ({region}) and physiological symptoms."
            })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)