from dotenv import load_dotenv
from google import genai
from google.genai import types

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Baat2Quote API")

load_dotenv()

client = genai.Client()


class Enquiry(BaseModel):
    customer_name: str
    phone: str
    service_type: str
    message: str
    location: str | None = None


@app.get("/")
def home():
    return {
        "message": "Welcome to Baat2Quote",
        "status": "running"
    }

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

class Task(BaseModel):
    task: str
    quantity: int | None = None


class ExtractedEnquiry(BaseModel):
    service_category: str
    tasks: list[Task]
    location: str | None = None
    missing_information: list[str]

class ExtractionRequest(BaseModel):
    message: str

def extract_enquiry(message: str) -> ExtractedEnquiry:

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",

        contents=f"""
        Extract service requirements from this customer enquiry.

        Do not invent or assume any details.
        If information is missing or unclear,
        include it in missing_information.

        Customer enquiry:
        {message}
        """,

        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ExtractedEnquiry,
        ),
    )

    return response.parsed

@app.post("/extract-enquiry", response_model=ExtractedEnquiry)
def extract_enquiry_endpoint(request: ExtractionRequest):

    result = extract_enquiry(request.message)

    return result