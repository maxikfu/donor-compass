from pathlib import Path

from donor_compass.ingest import ingest_inbox
from donor_compass.workspace import Workspace

PLANTED_NAME = "Zebulon Quillfeather"
MODEL = Path(__file__).parents[1] / "config" / "model_config.json"

CONSTITUENTS = (
    "constituent_id,display_name,constituent_type,zip,has_email,has_phone,"
    "do_not_solicit,assigned_to,first_gift_date,first_gift_channel,last_gift_date,"
    "last_gift_amount,gift_count,lifetime_giving_since_2024,largest_gift,gave_fy25,"
    "gave_fy26,gave_fy27_so_far,monthly_status,monthly_amount,giving_society_fy26,"
    "volunteer_hours_last_12_mo,events_attended\n"
    f"C1,{PLANTED_NAME},Individual,77301,yes,yes,no,Donor Relations,2024-01-05,Check,"
    "2025-12-01,500.00,3,3000.00,1500.00,yes,yes,no,,,Tier 1,0,25GALA;26GALA\n"
    "C2,Fern Mockingbird,Household,77302,yes,no,no,,2024-03-01,Online card,"
    "2026-11-20,25.00,10,2500.00,25.00,yes,yes,yes,Card failed,25,,40,\n"
    "C3,Ivy Roadrunner,Individual,77303,no,yes,yes,,2024-02-01,Check,"
    "2025-12-10,100.00,2,200.00,1000.00,yes,yes,no,,,,0,\n"
    "C4,Moss Cardinal,Individual,77304,yes,yes,no,,2026-11-01,Online card,"
    "2026-11-01,50.00,1,50.00,50.00,no,no,yes,,,,0,\n"
)

GIFTS = (
    "gift_id,constituent_id,gift_date,amount,payment_method,appeal_code,fund,"
    "gift_type,acknowledged,acknowledged_on\n"
    "G1,C1,2025-12-01,500.00,Check,25HOL-DM,General operating,One-time,yes,2025-12-05\n"
    "G2,C2,2026-11-20,25.00,Recurring card,MONTHLY,General operating,Recurring,yes,\n"
    "G3,C3,2025-12-10,100.00,Check,25HOL-DM,General operating,One-time,yes,\n"
    "G4,C4,2026-11-01,50.00,Online card,26GT,General operating,One-time,no,\n"
    "G5,C2,2026-12-08,25.00,Recurring card,MONTHLY,General operating,Recurring,no,\n"
)

CONTACTS = (
    "date,constituent_id,staff_role,contact_type,outcome\n"
    "2026-11-01,C1,Development Director,Phone call,Will give at year end\n"
    "2026-10-01,C1,Development Director,Meeting,Asked for a tour\n"
    "2026-12-05,C4,Donor Relations,Thank-you card,Sent\n"
)

APPEALS = (
    "appeal_code,appeal_name,channel,starts,fiscal_year\n"
    "25HOL-DM,Holiday mail appeal,Direct mail,2025-11-10,FY26\n"
    "MONTHLY,Monthly giving program,Online recurring,2019-01-01,all\n"
)

ZIP_CONTEXT = (
    "zip,town,in_service_area,donor_count,population,median_household_income,"
    "median_home_value,pct_households_200k_plus,poverty_pct,irs_avg_agi,"
    "irs_pct_returns_200k_plus,irs_pct_returns_itemizing_charity,"
    "irs_avg_charitable_deduction,food_insecurity_pct,snap_pct,"
    "housing_insecurity_pct,utility_shutoff_threat_pct,lack_transportation_pct,"
    "social_isolation_pct,capacity_index,need_index,local_need_line,sources\n"
    "77301,Conroe,yes,40,90000,,,,,72000,6.1,8.2,9100,29.0,18.0,14.0,9.0,8.0,"
    "33.0,0.31,0.95,About 29% of adults in Conroe (77301) report food insecurity.,"
    "CDC PLACES 2024 (ZCTA); IRS SOI ZIP 2023\n"
)

ALL = {
    "constituents.csv": CONSTITUENTS,
    "gifts.csv": GIFTS,
    "contacts.csv": CONTACTS,
    "appeals.csv": APPEALS,
    "zip.csv": ZIP_CONTEXT,
}


def write(folder: Path, files: dict[str, str]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")


def workspace(root: Path, model: Path = MODEL) -> Workspace:
    current = Workspace(root, model)
    current.prepare()
    return current


def loaded_workspace(root: Path, model: Path = MODEL) -> Workspace:
    current = workspace(root, model)
    write(current.inbox, ALL)
    return current


def ready_workspace(root: Path, model: Path = MODEL) -> Workspace:
    current = loaded_workspace(root, model)
    ingest_inbox(current)
    return current
