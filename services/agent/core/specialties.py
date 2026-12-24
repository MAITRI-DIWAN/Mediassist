"""The specialities offered by the hospital (keys match the appointments service)."""
from typing import Literal

Specialty = Literal["general", "cardiology", "dermatology", "orthopedics", "pediatrics", "neurology", "none"]

# Plain-language guide shared by prompts that map a problem to a speciality.
SPECIALTY_GUIDE = """- general: fever, cough, sore throat, stomach upset, tiredness, check-ups, anything unclear
- cardiology: non-emergency chest discomfort, palpitations, blood pressure, known heart conditions
- dermatology: rashes, skin lesions, acne, hair or nail problems
- orthopedics: bone, joint or muscle pain, sprains, non-emergency injuries
- pediatrics: ANY patient who is an infant or a child
- neurology: recurring headaches or migraine, dizziness, numbness, tremor, seizure history"""
