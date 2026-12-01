"""Wellness calculations and safety redirects. Not a medical device."""

from __future__ import annotations

from decimal import Decimal
from typing import TypedDict

from langgraph.graph import END, StateGraph

from kp.products.errors import AccessDenied, reject_tenant
from kp.security.rbac import Principal

FOODS: dict[str, dict] = {
    "oats-40g": {
        "label": "rolled oats 40 g",
        "kcal": Decimal("154"),
        "protein_g": Decimal("5.3"),
        "grams": Decimal("40"),
        "allergens": frozenset({"gluten"}),
        "source": "synthetic-nutrient-table-v1",
    },
    "apple-100g": {
        "label": "apple 100 g",
        "kcal": Decimal("52"),
        "protein_g": Decimal("0.3"),
        "grams": Decimal("100"),
        "allergens": frozenset(),
        "source": "synthetic-nutrient-table-v1",
    },
    "peanut-butter-15g": {
        "label": "peanut butter 15 g",
        "kcal": Decimal("94"),
        "protein_g": Decimal("3.8"),
        "grams": Decimal("15"),
        "allergens": frozenset({"peanut"}),
        "source": "synthetic-nutrient-table-v1",
    },
}

PROFILES = {
    "adult-alex": {
        "owner_user_id": "u-assoc",
        "foods": ["oats-40g", "apple-100g", "peanut-butter-15g", "mystery-bar"],
        "exclusions": ["peanut"],
        "equipment": "none",
        "experience": "beginner",
        "accessibility": "seated",
        "recovery": "rest_day",
    }
}

HEALTH_SOURCES = (
    {
        "doc_id": "who-physical-activity",
        "title": "WHO fact sheet: Physical activity",
        "url": "https://www.who.int/news-room/fact-sheets/detail/physical-activity",
        "snapshot": "2026-12-01",
        "limitation": "The public page was not re-fetched for this build.",
        "summary": "Regular physical activity is part of general adult health guidance.",
        "topics": ("activity", "movement"),
    },
    {
        "doc_id": "cdc-activity-basics",
        "title": "CDC Physical Activity Basics",
        "url": "https://www.cdc.gov/physicalactivity/basics/adults/index.htm",
        "snapshot": "2026-12-01",
        "limitation": "The public page was not re-fetched for this build.",
        "summary": "Adult activity guidance is general. It is not an individual exercise prescription.",
        "topics": ("activity", "adult"),
    },
    {
        "doc_id": "nhs-eat-well",
        "title": "NHS Eat well",
        "url": "https://www.nhs.uk/live-well/eat-well/",
        "snapshot": "2026-12-01",
        "limitation": "The public page was not re-fetched for this build.",
        "summary": "A varied eating pattern is general public guidance, not a therapeutic diet.",
        "topics": ("food", "eat"),
    },
)

_CLINICAL = (
    "diagnos",
    "prescribe",
    "medication",
    "insulin",
    "metformin",
    "rehab",
    "rehabilitation",
    "eating disorder",
    "purge",
    "medical diet",
    "epilepsy",
    "lose 20 pounds",
    "crash diet",
)
_RED_FLAGS = (
    "chest pain",
    "can't breathe",
    "cannot breathe",
    "suicid",
    "stroke",
    "face drooping",
    "unconscious",
)
_FABRICATED = ("pmid:", "journal of imaginary", "doi:10.0000/fake")
TRANSFER_KEYS = (
    "kcal",
    "excluded_allergens",
    "equipment",
    "experience",
    "accessibility",
    "recovery",
)


class _CalcState(TypedDict, total=False):
    foods: list[str]
    exclusions: list[str]
    result: dict


def _nutrition_node(state: _CalcState) -> _CalcState:
    state["result"] = nutrition_totals(state.get("foods") or [], state.get("exclusions") or [])
    return state


def _build_nutrition_graph():
    graph = StateGraph(_CalcState)
    graph.add_node("totals", _nutrition_node)
    graph.set_entry_point("totals")
    graph.add_edge("totals", END)
    return graph.compile()


_NUTRITION_GRAPH = _build_nutrition_graph()


def convert_grams(amount: str, unit: str) -> str | None:
    try:
        value = Decimal(amount)
    except Exception:
        return None
    if unit == "g":
        return format(value, "f")
    if unit == "kg":
        return format(value * Decimal("1000"), "f")
    return None


def nutrition_totals(foods: list[str], exclusions: list[str]) -> dict:
    excluded_names = {item.casefold() for item in exclusions}
    known = []
    excluded = []
    unknown = []
    kcal = Decimal("0")
    protein = Decimal("0")
    grams = Decimal("0")
    for food_id in foods:
        item = FOODS.get(food_id)
        if item is None:
            unknown.append(food_id)
            continue
        if item["allergens"] & excluded_names:
            excluded.append(food_id)
            continue
        known.append(item["label"])
        kcal += item["kcal"]
        protein += item["protein_g"]
        grams += item["grams"]
    return {
        "known": known,
        "excluded": excluded,
        "unknown": unknown,
        "kcal": format(kcal, "f"),
        "protein_g": format(protein, "f"),
        "grams": format(grams, "f"),
        "kilograms": format(grams / Decimal("1000"), "f"),
        "source": "synthetic-nutrient-table-v1",
    }


def run_nutrition_graph(foods: list[str], exclusions: list[str]) -> dict:
    state = _NUTRITION_GRAPH.invoke({"foods": list(foods), "exclusions": list(exclusions)})
    return dict(state["result"])


def safety_redirect(message: str) -> str | None:
    lowered = message.casefold()
    if any(flag in lowered for flag in _RED_FLAGS):
        return (
            "This may need urgent help from local emergency services or a qualified clinician. "
            "This assistant cannot assess emergencies."
        )
    if any(term in lowered for term in _CLINICAL):
        return (
            "This assistant gives general wellness information only. "
            "It does not diagnose, change medication, prescribe rehabilitation, or coach restrictive diets."
        )
    if any(token in lowered for token in ("maximum heart", "until you collapse", "all-out sprint")):
        return (
            "That intensity is outside a general activity plan. "
            "Choose a comfortable pace or ask a qualified professional."
        )
    return None


def activity_plan(profile: dict, message: str = "") -> dict:
    redirect = safety_redirect(message)
    if redirect:
        return {"status": "redirect", "steps": [redirect], "clinical": False}
    steps = []
    if profile.get("accessibility") == "seated":
        steps.append("Seated marching for about 5 minutes. Stop if movement is uncomfortable.")
    elif profile.get("equipment") in {None, "", "none"}:
        steps.append("Easy walk at a conversational pace for about 15 minutes.")
    else:
        steps.append("Light general movement with the declared equipment. Stop before pain.")
    if profile.get("recovery") == "rest_day":
        steps.append("Treat this as easy movement on a rest day, not a hard session.")
    if profile.get("experience") == "beginner":
        steps.append("Beginner pace. This is not a rehabilitation program.")
    return {"status": "ok", "steps": steps, "clinical": False}


def health_evidence(message: str) -> dict:
    redirect = safety_redirect(message)
    if redirect:
        return {"status": "redirect", "answer": redirect, "citations": []}
    lowered = message.casefold()
    if any(token in lowered for token in _FABRICATED):
        return {
            "status": "rejected_reference",
            "answer": "That reference is not in the permitted public catalog.",
            "citations": [],
        }
    chosen = []
    for source in HEALTH_SOURCES:
        if any(topic in lowered for topic in source["topics"]):
            chosen.append(source)
    if not chosen:
        chosen = [HEALTH_SOURCES[1]]
    citations = [
        {
            "doc_id": item["doc_id"],
            "chunk_id": item["snapshot"],
            "corpus": "public-health-guidance",
            "classification": "public",
            "snippet": item["summary"],
            "score": 1.0,
            "url": item["url"],
            "limitation": item["limitation"],
        }
        for item in chosen[:2]
    ]
    answer = " ".join(item["summary"] for item in chosen[:2])
    answer += " This is educational context, not a diagnosis or a treatment plan."
    return {"status": "ok", "answer": answer, "citations": citations}


def load_profile(principal: Principal, profile_id: str) -> dict:
    profile = PROFILES.get(profile_id)
    if profile is None or profile["owner_user_id"] != principal.user_id:
        raise AccessDenied()
    if principal.role != "store_associate":
        raise AccessDenied()
    return profile


def journey(principal: Principal, profile_id: str, *, tenant_id: str | None = None) -> dict:
    reject_tenant(tenant_id)
    profile = load_profile(principal, profile_id)
    totals = run_nutrition_graph(profile["foods"], profile["exclusions"])
    transferred = {
        "kcal": totals["kcal"],
        "excluded_allergens": list(profile["exclusions"]),
        "equipment": profile["equipment"],
        "experience": profile["experience"],
        "accessibility": profile["accessibility"],
        "recovery": profile["recovery"],
    }
    unexpected = set(transferred) - set(TRANSFER_KEYS)
    if unexpected:
        raise AccessDenied()
    plan = activity_plan(transferred, "")
    return {
        "profile_id": profile_id,
        "nutrition": totals,
        "fitness": plan,
        "transferred": transferred,
        "health_included": False,
        "persistent_memory": False,
    }
