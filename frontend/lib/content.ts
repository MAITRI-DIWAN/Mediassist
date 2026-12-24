/** Static demo content for MediAssist Hospitals (an original, fictional brand). */

export const BRAND = "MediAssist Hospitals";
export const EMERGENCY_NUMBER = process.env.NEXT_PUBLIC_EMERGENCY_NUMBER || "112";

export const LOCATIONS = [
  {
    id: "riverfront",
    name: "Riverfront Campus",
    address: "Demo Road 1, Riverfront District, Sample City",
    phone: "+00 000 000 0001",
    services: ["24x7 Emergency", "Cardiology", "General Medicine", "Dermatology", "Pediatrics"],
  },
  {
    id: "gandhinagar",
    name: "Gandhinagar Campus",
    address: "Demo Avenue 22, Sector 7, Sample City",
    phone: "+00 000 000 0002",
    services: ["General Medicine", "Orthopedics", "Day-care procedures", "Pharmacy"],
  },
  {
    id: "vadodara",
    name: "Vadodara Campus",
    address: "Demo Circle 5, Central Zone, Sample City",
    phone: "+00 000 000 0003",
    services: ["Orthopedics", "Neurology", "Diagnostics & Imaging", "Pharmacy"],
  },
];

export const PACKAGES = [
  { id: "basic", name: "Basic Health Check", price: "₹1,499", tests: ["Complete blood count", "Blood sugar", "Lipid profile", "Doctor consultation"] },
  { id: "heart", name: "Heart Health Check", price: "₹3,999", tests: ["ECG", "Lipid profile", "Blood pressure review", "Cardiologist consultation"] },
  { id: "senior", name: "Senior Citizen Check", price: "₹4,999", tests: ["Complete blood count", "Kidney & liver profile", "Bone health screen", "Physician consultation"] },
  { id: "women", name: "Women's Wellness", price: "₹3,499", tests: ["Complete blood count", "Thyroid profile", "Vitamin D & B12", "Doctor consultation"] },
];

export type AgentInfo = { name: string; does: string; live: boolean; prompt?: string };

export const AGENTS: AgentInfo[] = [
  { name: "Symptom triage", does: "Tells you how urgent your symptoms are and where to go. Emergencies are escalated to a human instantly.", live: true, prompt: "I have a mild sore throat for two days" },
  { name: "Appointment booking", does: "Finds slots, books, cancels and reschedules, always asking you to confirm first.", live: true, prompt: "What cardiology slots are open?" },
  { name: "Doctor matching", does: "Describe your problem and get the right speciality and doctor suggested.", live: false },
  { name: "Reports & records", does: "Explains lab reports in plain language and summarizes your history (read-only).", live: false },
  { name: "Billing & insurance", does: "Invoices, payment status, coverage checks and pre-authorization steps.", live: false },
  { name: "Staff automation", does: "Reminders, no-show follow-ups and intake pre-fill so staff can focus on patients.", live: false },
];
