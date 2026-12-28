from app.sheets_service import (
    add_quotation_to_sheet,
    update_quotation_status,
    quotation_exists_in_sheet
)
from dotenv import load_dotenv
from google import genai
from google.genai import types

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from datetime import datetime, timezone
from database.db import (
    create_tables,
    save_quotation,
    get_all_quotations,
    get_quotation_by_id,
    update_quotation_status as update_db_quotation_status,
    update_sheets_sync_status,
    get_failed_sync_quotations
)



# ==========================================
# 1. APPLICATION SETUP
# ==========================================

app = FastAPI(title="Baat2Quote API")
create_tables()

load_dotenv()

client = genai.Client()


# ==========================================
# 2. CUSTOMER ENQUIRY MODEL
# ==========================================

class Enquiry(BaseModel):
    customer_name: str
    phone: str
    service_type: str
    message: str
    location: str | None = None


# ==========================================
# 3. HOME ENDPOINT
# ==========================================

@app.get("/")
def home():
    return {
        "message": "Welcome to Baat2Quote",
        "status": "running"
    }


# ==========================================
# 4. STORE CUSTOMER ENQUIRIES
# ==========================================

enquiries = []


@app.post("/enquiries")
def create_enquiry(enquiry: Enquiry):

    enquiry_data = enquiry.model_dump()

    enquiry_data["id"] = len(enquiries) + 1

    enquiries.append(enquiry_data)

    return {
        "message": "Enquiry received successfully",
        "enquiry": enquiry_data
    }


@app.get("/enquiries")
def get_enquiries():

    return {
        "total": len(enquiries),
        "enquiries": enquiries
    }


# ==========================================
# 5. AI EXTRACTION MODELS
# ==========================================

class Task(BaseModel):
    task: str
    quantity: int | None = None


class ScopeDetails(BaseModel):

    # Electrical
    installation_location: str | None = None
    existing_wiring_condition: str | None = None
    fan_or_switch_specifications: str | None = None
    wiring_modifications: str | None = None

    # Plumbing
    installation_or_repair_location: str | None = None
    existing_pipe_or_fitting_condition: str | None = None
    pipe_and_fitting_specifications: str | None = None
    leakage_or_damage_details: str | None = None

    # Painting
    area_to_be_painted: str | None = None
    surface_condition: str | None = None
    paint_type_and_brand: str | None = None
    number_of_coats: str | None = None
    surface_preparation_requirements: str | None = None

    # Carpentry
    work_location: str | None = None
    type_of_carpentry_work: str | None = None
    dimensions: str | None = None
    material_and_finish_preferences: str | None = None
    design_or_reference: str | None = None

    # Common
    material_supply_preference: str | None = None
    site_accessibility: str | None = None
    preferred_start_date: str | None = None
    preferred_completion_date: str | None = None


class ExtractedEnquiry(BaseModel):
    service_category: str
    trade: str
    tasks: list[Task]
    location: str | None = None
    customer_budget: str | None = None
    scope_details: ScopeDetails
    missing_information: list[str]


class ExtractionRequest(BaseModel):
    message: str


# ==========================================
# 6. TRADE-SPECIFIC CHECKLISTS
# ==========================================

TRADE_CHECKLISTS = {

    "Electrical": {

        "mandatory": [
            "installation_location",
            "existing_wiring_condition",
            "material_supply_preference"
        ],

        "recommended": [
            "fan_or_switch_specifications",
            "wiring_modifications",
            "site_accessibility"
        ],

        "optional": [
            "preferred_start_date",
            "preferred_completion_date",
            "customer_budget"
        ]
    },


    "Plumbing": {

        "mandatory": [
            "installation_or_repair_location",
            "existing_pipe_or_fitting_condition",
            "material_supply_preference"
        ],

        "recommended": [
            "pipe_and_fitting_specifications",
            "leakage_or_damage_details",
            "site_accessibility"
        ],

        "optional": [
            "preferred_start_date",
            "preferred_completion_date",
            "customer_budget"
        ]
    },


    "Painting": {

        "mandatory": [
            "area_to_be_painted",
            "surface_condition",
            "material_supply_preference"
        ],

        "recommended": [
            "paint_type_and_brand",
            "number_of_coats",
            "surface_preparation_requirements"
        ],

        "optional": [
            "preferred_start_date",
            "preferred_completion_date",
            "customer_budget"
        ]
    },


    "Carpentry": {

        "mandatory": [
            "work_location",
            "type_of_carpentry_work",
            "material_supply_preference"
        ],

        "recommended": [
            "dimensions",
            "material_and_finish_preferences",
            "design_or_reference"
        ],

        "optional": [
            "preferred_start_date",
            "preferred_completion_date",
            "customer_budget"
        ]
    }

}


CLARIFICATION_QUESTIONS = {

    # Electrical
    "installation_location":
        "In which rooms or areas do you want the electrical work done?",

    "existing_wiring_condition":
        "Are the existing wiring and installation points already available?",

    "material_supply_preference":
        "Will you provide the required materials, or should the contractor arrange them?",

    "fan_or_switch_specifications":
        "Do you have a preferred fan or switch brand, model or specification?",

    "wiring_modifications":
        "Will any new wiring or electrical modifications be required?",

    "site_accessibility":
        "Are there any site access restrictions or special arrangements?",


    # Plumbing
    "installation_or_repair_location":
        "Where exactly is the plumbing installation or repair required?",

    "existing_pipe_or_fitting_condition":
        "What is the current condition of the pipes or fittings?",

    "pipe_and_fitting_specifications":
        "Do you have a preferred pipe or fitting type or brand?",

    "leakage_or_damage_details":
        "Can you describe the leakage or damage in more detail?",


    # Painting
    "area_to_be_painted":
        "Approximately how large is the area that needs painting?",

    "surface_condition":
        "What is the current condition of the walls or surfaces?",

    "paint_type_and_brand":
        "Do you have a preferred paint type or brand?",

    "number_of_coats":
        "How many coats of paint would you prefer?",

    "surface_preparation_requirements":
        "Will the surfaces require sanding, filling or other preparation?",


    # Carpentry
    "work_location":
        "Where exactly is the carpentry work required?",

    "type_of_carpentry_work":
        "Could you describe the carpentry work you need?",

    "dimensions":
        "Could you provide the required dimensions?",

    "material_and_finish_preferences":
        "Do you have a preferred material or finish?",

    "design_or_reference":
        "Do you have a design, reference image or sample to share?",


    # Common
    "preferred_start_date":
        "When would you prefer the work to begin?",

    "preferred_completion_date":
        "By when would you like the work completed?"
}

PRICING_RULES = {
    "Electrical": {
        "install ceiling fans": {
            "unit": "per_fan",
            "labour_rate": 500,
            "material_rate": 0
        }
    }
}

def calculate_item_price(trade: str, task: str, quantity: int):
    trade_rules = PRICING_RULES.get(trade)

    if trade_rules is None:
        return None

    task_rules = trade_rules.get(task.lower())

    if task_rules is None:
        return None

    labour_rate = task_rules["labour_rate"]
    material_rate = task_rules["material_rate"]

    unit_price = labour_rate + material_rate
    subtotal = quantity * unit_price

    return {
        "task": task,
        "quantity": quantity,
        "unit": task_rules["unit"],
        "labour_rate": labour_rate,
        "material_rate": material_rate,
        "unit_price": unit_price,
        "subtotal": subtotal
    }

def calculate_quotation(enquiry: ExtractedEnquiry):
    line_items = []
    unpriced_items = []
    total_amount = 0

    for task in enquiry.tasks:

        if task.quantity is None:
            unpriced_items.append(task.task)
            continue

        item = calculate_item_price(
            trade=enquiry.trade,
            task=task.task,
            quantity=task.quantity
        )

        if item is None:
            unpriced_items.append(task.task)
            continue

        line_items.append(item)
        total_amount += item["subtotal"]

    quotation_status = "draft"

    if unpriced_items:
        quotation_status = "requires_manual_pricing"

    return {
        "service_category": enquiry.service_category,
        "trade": enquiry.trade,
        "line_items": line_items,
        "unpriced_items": unpriced_items,
        "total_amount": total_amount,
        "quotation_status": quotation_status
    }


def validate_scope(enquiry: ExtractedEnquiry):

    trade = enquiry.trade

    # Get the checklist for the identified trade
    checklist = TRADE_CHECKLISTS.get(trade)

    if checklist is None:
        return {
            "trade": trade,
            "scope_status": "manual_review",
            "message": "No validation checklist available for this trade."
        }

    scope_details = enquiry.scope_details

    # Check mandatory information
    missing_mandatory = []

    for field in checklist["mandatory"]:

        value = getattr(scope_details, field, None)

        if not value or not value.strip():
            missing_mandatory.append(field)

    # Check recommended information
    missing_recommended = []

    for field in checklist["recommended"]:

        value = getattr(scope_details, field, None)

        if not value or not value.strip():
            missing_recommended.append(field)

    # Check optional information
    missing_optional = []

    for field in checklist["optional"]:

        if field == "customer_budget":
            value = enquiry.customer_budget
        else:
            value = getattr(scope_details, field, None)

        if not value or not value.strip():
            missing_optional.append(field)

    # Determine whether quotation can proceed
    scope_status = (
        "incomplete" if missing_mandatory else "ready_for_review"
    )

    mandatory_questions = [
        CLARIFICATION_QUESTIONS[field]
        for field in missing_mandatory
    ]

    recommended_questions = [
        CLARIFICATION_QUESTIONS[field]
        for field in missing_recommended
    ]
    
    return {
        "trade": trade,
        "scope_status": scope_status,
        "missing_mandatory_information": missing_mandatory,
        "missing_recommended_information": missing_recommended,
        "missing_optional_information": missing_optional,
        "mandatory_questions": mandatory_questions,
        "recommended_questions": recommended_questions
    }


# ==========================================
# 7. GEMINI AI EXTRACTION FUNCTION
# ==========================================

def extract_enquiry(message: str) -> ExtractedEnquiry:

    response = client.models.generate_content(

        model="gemini-3.5-flash-lite",

        contents=f"""
        Extract service requirements from this customer enquiry.

        1. PROJECT CATEGORY
        Identify the broader project category.
        Example: Bathroom Renovation.

        2. TRADE
        Identify the primary trade involved.
        Choose one of:
        Plumbing, Electrical, Painting, Carpentry, Other.

        3. TASKS
        Extract individual tasks and quantities.
        Do not invent quantities.
        If quantity is not specified, return null.

        4. LOCATION
        Extract the customer's location if mentioned.
        Otherwise return null.

        5. CUSTOMER BUDGET
        Extract the stated budget and preserve its original wording.
        If no budget is mentioned, return null.

        6. SCOPE DETAILS
        Populate relevant fields in scope_details using
        only information explicitly provided by the customer.

        For Electrical:
        - installation_location
        - existing_wiring_condition
        - fan_or_switch_specifications
        - wiring_modifications

        For Plumbing:
        - installation_or_repair_location
        - existing_pipe_or_fitting_condition
        - pipe_and_fitting_specifications
        - leakage_or_damage_details

        For Painting:
        - area_to_be_painted
        - surface_condition
        - paint_type_and_brand
        - number_of_coats
        - surface_preparation_requirements

        For Carpentry:
        - work_location
        - type_of_carpentry_work
        - dimensions
        - material_and_finish_preferences
        - design_or_reference

        Common details:
        - material_supply_preference
        - site_accessibility
        - preferred_start_date
        - preferred_completion_date

        Use null for information not provided.
        Do not invent or assume details.

        7. MISSING INFORMATION
        Identify important missing or unclear details
        that may affect quotation accuracy.

        Customer enquiry:
        {message}
        """,


        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ExtractedEnquiry,
        ),

    )

    return response.parsed

# ==========================================
# 8. AI EXTRACTION API ENDPOINT
# ==========================================

@app.post(
    "/extract-enquiry",
    response_model=ExtractedEnquiry
)
def extract_enquiry_endpoint(request: ExtractionRequest):

    result = extract_enquiry(request.message)

    return result


# ==========================================
# 9. SCOPE VALIDATION API ENDPOINT
# ==========================================

@app.post("/validate-scope")
def validate_scope_endpoint(enquiry: ExtractedEnquiry):

    result = validate_scope(enquiry)

    return result

@app.post("/generate-quotation")
def generate_quotation(enquiry: ExtractedEnquiry):

    validation_result = validate_scope(enquiry)

    if validation_result["scope_status"] == "incomplete":
        return {
            "message": "Scope is incomplete. Please collect the missing information before generating a quotation.",
            "validation": validation_result
        }

    quotation = calculate_quotation(enquiry)

    quotation["approval_status"] = "pending"
    quotation["location"] = enquiry.location
    quotation["created_at"] = datetime.now(timezone.utc).isoformat()

    quotation["quotation_id"] = save_quotation(quotation)

    try:
        add_quotation_to_sheet(quotation)
        update_sheets_sync_status(quotation["quotation_id"], "synced")

    except Exception:
        update_sheets_sync_status(quotation["quotation_id"], "failed")

    quotation["sheets_sync_status"] = get_quotation_by_id(
        quotation["quotation_id"]
    )["sheets_sync_status"]

    return quotation

@app.post("/quotations/{quotation_id}/approve")
def approve_quotation(quotation_id: int):

    quotation = get_quotation_by_id(quotation_id)

    if quotation is None:
        raise HTTPException(
            status_code=404,
            detail="Quotation not found"
        )

    if quotation["approval_status"] != "pending":
        raise HTTPException(
            status_code=400,
            detail="Quotation has already been reviewed"
        )

    update_db_quotation_status(quotation_id, "approved")
    quotation["approval_status"] = "approved"

    try:
        update_quotation_status(quotation_id, "approved")
        update_sheets_sync_status(quotation_id, "synced")

    except Exception:
        update_sheets_sync_status(quotation_id, "failed")

    quotation["sheets_sync_status"] = get_quotation_by_id(
        quotation_id
    )["sheets_sync_status"]

    return {
        "message": "Quotation approved successfully",
        "quotation": quotation
    }

@app.post("/quotations/{quotation_id}/reject")
def reject_quotation(quotation_id: int):

    quotation = get_quotation_by_id(quotation_id)

    if quotation is None:
        raise HTTPException(
            status_code=404,
            detail="Quotation not found"
        )

    if quotation["approval_status"] != "pending":
        raise HTTPException(
            status_code=400,
            detail="Quotation has already been reviewed"
        )

    update_db_quotation_status(quotation_id, "rejected")
    quotation["approval_status"] = "rejected"

    try:
        update_quotation_status(quotation_id, "rejected")
        update_sheets_sync_status(quotation_id, "synced")

    except Exception:
        update_sheets_sync_status(quotation_id, "failed")

    quotation["sheets_sync_status"] = get_quotation_by_id(
        quotation_id
    )["sheets_sync_status"]

    return {
        "message": "Quotation rejected successfully",
        "quotation": quotation
    }

@app.get("/quotations")
def get_quotations():

    all_quotations = get_all_quotations()

    return {
        "total": len(all_quotations),
        "quotations": all_quotations
    }

@app.get("/quotations/failed-sync")
def get_failed_sync():

    failed_quotations = get_failed_sync_quotations()

    return {
        "total": len(failed_quotations),
        "quotations": failed_quotations
    }

@app.post("/quotations/retry-failed-sync")
def retry_failed_sync():

    failed_quotations = get_failed_sync_quotations()

    successful_syncs = []
    failed_syncs = []

    for quotation in failed_quotations:

        quotation_id = quotation["quotation_id"]

        try:
            if quotation_exists_in_sheet(quotation_id):

                result = update_quotation_status(
                    quotation_id,
                    quotation["approval_status"]
                )

                if result == "Quotation not found in Google Sheets":
                    raise Exception(result)

            else:
                add_quotation_to_sheet(quotation)

            update_sheets_sync_status(quotation_id, "synced")

            successful_syncs.append(quotation_id)

        except Exception:
            update_sheets_sync_status(quotation_id, "failed")
            failed_syncs.append(quotation_id)

    return {
        "message": "Synchronisation retry completed",
        "successful_syncs": successful_syncs,
        "failed_syncs": failed_syncs
    }