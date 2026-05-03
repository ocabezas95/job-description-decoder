from dataclasses import dataclass
from typing import Dict, List, Set


@dataclass(frozen=True)
class JobFamily:
    name: str
    signals: List[str]
    skills: Dict[str, List[str]]
    tool_skills: Set[str]


COMMON_SKILLS = {
    "Communication": ["communication", "communicate", "present", "written", "stakeholder"],
    "Collaboration": ["collaborate", "cross-functional", "teamwork", "partner with", "care teams"],
    "Project management": ["project management", "prioritize", "timeline", "deadlines", "coordinate"],
    "Customer service": ["customer service", "customers", "client service", "resolve questions"],
}


JOB_FAMILIES: Dict[str, JobFamily] = {
    "technology": JobFamily(
        name="technology",
        signals=["software", "developer", "engineer", "api", "python", "sql", "react", "cloud", "data analyst"],
        skills={
            "Python": ["python"],
            "SQL": ["sql", "postgresql", "mysql", "database queries"],
            "JavaScript": ["javascript", "js", "typescript", "node.js", "node"],
            "React": ["react", "react.js", "frontend"],
            "FastAPI": ["fastapi"],
            "APIs": ["api", "apis", "rest", "graphql"],
            "Tableau": ["tableau"],
            "Power BI": ["power bi", "powerbi"],
            "Excel": ["excel", "spreadsheets"],
            "Data analysis": ["data analysis", "analyze data", "analytics", "analytical"],
            "Data visualization": ["data visualization", "dashboards", "dashboard", "visualization"],
            "Machine learning": ["machine learning", "ml", "modeling", "predictive"],
            "A/B testing": ["a/b testing", "ab testing", "experimentation", "experiment"],
            "Cloud platforms": ["aws", "azure", "gcp", "cloud"],
            "Git": ["git", "github", "version control"],
            **COMMON_SKILLS,
        },
        tool_skills={
            "Python",
            "SQL",
            "JavaScript",
            "React",
            "FastAPI",
            "APIs",
            "Tableau",
            "Power BI",
            "Excel",
            "Cloud platforms",
            "Git",
        },
    ),
    "healthcare": JobFamily(
        name="healthcare",
        signals=["patient", "patients", "nurse", "clinical", "hipaa", "cna", "medical", "healthcare", "vital signs"],
        skills={
            "Patient care": ["patient care", "bathing", "feeding", "mobility assistance", "residents"],
            "Vital signs": ["vital signs", "blood pressure", "temperature", "pulse"],
            "Clinical documentation": ["clinical documentation", "document patient", "electronic health record", "ehr", "charting"],
            "HIPAA": ["hipaa"],
            "Infection control": ["infection control", "safety procedures", "sanitation", "ppe"],
            "Compassion": ["compassion", "empathy", "resident support", "families"],
            **COMMON_SKILLS,
        },
        tool_skills={"Clinical documentation", "HIPAA", "Vital signs"},
    ),
    "retail": JobFamily(
        name="retail",
        signals=["retail", "sales floor", "shopper", "pos", "inventory", "merchandising", "cash handling"],
        skills={
            **COMMON_SKILLS,
            "Customer service": [
                "customer service",
                "deliver customer service",
                "shopper",
                "shopper questions",
                "customers",
                "resolve shopper",
                "returns",
            ],
            "POS systems": ["pos", "point of sale", "register"],
            "Inventory management": ["inventory", "restock", "stockroom", "shelves"],
            "Merchandising": ["merchandising", "displays", "sales floor"],
            "Cash handling": ["cash handling", "cashier", "payments"],
            "Problem solving": ["problem-solving", "problem solving", "resolve"],
        },
        tool_skills={"POS systems", "Inventory management", "Cash handling"},
    ),
    "education": JobFamily(
        name="education",
        signals=["student", "classroom", "lesson", "curriculum", "iep", "teacher", "school"],
        skills={
            "Lesson planning": ["lesson planning", "lesson plans", "instructional materials"],
            "Classroom management": ["classroom management", "behavior support", "classroom"],
            "Curriculum support": ["curriculum", "standards", "learning objectives"],
            "Student support": ["student support", "students", "tutoring", "small groups"],
            "IEP support": ["iep", "accommodations", "special education"],
            **COMMON_SKILLS,
        },
        tool_skills={"IEP support"},
    ),
    "administration": JobFamily(
        name="administration",
        signals=["administrative", "scheduling", "calendar", "invoicing", "records", "office", "crm"],
        skills={
            "Scheduling": ["scheduling", "calendar", "appointments"],
            "Records management": ["records", "filing", "documentation", "data entry"],
            "CRM": ["crm", "salesforce", "hubspot"],
            "Invoicing": ["invoicing", "billing", "purchase orders"],
            "Office coordination": ["office coordination", "administrative support", "front desk"],
            **COMMON_SKILLS,
        },
        tool_skills={"CRM", "Invoicing", "Records management"},
    ),
    "trades_logistics": JobFamily(
        name="trades_logistics",
        signals=["warehouse", "logistics", "forklift", "safety protocols", "route", "equipment", "quality control"],
        skills={
            "Safety protocols": ["safety protocols", "osha", "ppe", "safe work"],
            "Equipment operation": ["equipment operation", "forklift", "machinery", "tools"],
            "Quality control": ["quality control", "inspection", "defects"],
            "Route planning": ["route planning", "delivery routes", "dispatch"],
            "Inventory handling": ["inventory", "warehouse", "shipping", "receiving"],
            **COMMON_SKILLS,
        },
        tool_skills={"Equipment operation", "Safety protocols", "Quality control"},
    ),
}


def all_skill_aliases() -> Dict[str, List[str]]:
    merged: Dict[str, List[str]] = {}
    for family in JOB_FAMILIES.values():
        for skill, aliases in family.skills.items():
            merged.setdefault(skill, [])
            for alias in aliases:
                if alias not in merged[skill]:
                    merged[skill].append(alias)
    return merged


def all_tool_skills() -> Set[str]:
    skills: Set[str] = set()
    for family in JOB_FAMILIES.values():
        skills.update(family.tool_skills)
    return skills


def detect_family(text: str) -> str:
    lower = text.lower()
    scores = {
        family.name: sum(lower.count(signal) for signal in family.signals)
        for family in JOB_FAMILIES.values()
    }
    best_family, best_score = max(scores.items(), key=lambda item: item[1])
    return best_family if best_score > 0 else "general"


def skills_for_family(family_name: str) -> Dict[str, List[str]]:
    if family_name == "general":
        return all_skill_aliases()
    family = JOB_FAMILIES.get(family_name)
    if not family:
        return all_skill_aliases()
    return {**COMMON_SKILLS, **family.skills}
