import os

from google.oauth2 import service_account
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets"
]


def get_sheets_service():
    credentials = service_account.Credentials.from_service_account_file(
        os.getenv("GOOGLE_APPLICATION_CREDENTIALS"),
        scopes=SCOPES
    )

    service = build(
        "sheets",
        "v4",
        credentials=credentials
    )

    return service

def add_quotation_to_sheet(quotation):
    service = get_sheets_service()

    spreadsheet_id = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID")

    values = [[
        quotation["quotation_id"],
        quotation["service_category"],
        quotation["trade"],
        quotation["total_amount"],
        quotation["quotation_status"],
        quotation["approval_status"],
        quotation.get("location", ""),
        quotation.get("created_at", "")
    ]]

    body = {
        "values": values
    }

    service.spreadsheets().values().append(
        spreadsheetId=spreadsheet_id,
        range="Sheet1!A:H",
        valueInputOption="USER_ENTERED",
        insertDataOption="INSERT_ROWS",
        body=body
    ).execute()

    return "Quotation added to Google Sheets successfully"

def update_quotation_status(quotation_id, approval_status):
    service = get_sheets_service()

    spreadsheet_id = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID")

    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id,
        range="Sheet1!A:F"
    ).execute()

    rows = result.get("values", [])

    for row_number, row in enumerate(rows, start=1):

        if row and str(row[0]) == str(quotation_id):

            service.spreadsheets().values().update(
                spreadsheetId=spreadsheet_id,
                range=f"Sheet1!F{row_number}",
                valueInputOption="USER_ENTERED",
                body={
                    "values": [[approval_status]]
                }
            ).execute()

            return "Quotation status updated successfully"

    return "Quotation not found in Google Sheets"

def quotation_exists_in_sheet(quotation_id):
    service = get_sheets_service()

    spreadsheet_id = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID")

    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id,
        range="Sheet1!A:A"
    ).execute()

    rows = result.get("values", [])

    for row in rows:
        if row and str(row[0]) == str(quotation_id):
            return True

    return False