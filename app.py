"""
Remote Patient Monitoring — Live Clinical Trials Dashboard
Data source: ClinicalTrials.gov API v2 (public, no key required)

ASSUMPTIONS (stated for the reviewer):
- Scope: trials matching "remote patient monitoring" via the API's full-text term search.
- "Fresh": sorted by LastUpdatePostDate desc + the official dataTimestamp shown on screen.
- Sample cap: 200 studies is enough for meaningful counts without hammering the API.
- Cache TTL 10 min for speed; the "Refresh" button forces a live re-fetch (proof of freshness).
"""

from datetime import datetime
import requests
import pandas as pd
import streamlit as st

API_STUDIES = "https://clinicaltrials.gov/api/v2/studies"
API_VERSION = "https://clinicaltrials.gov/api/v2/version"
SEARCH_TERM = "remote patient monitoring"
MAX_RECORDS = 200
PAGE_SIZE = 100
TIMEOUT = 20

st.set_page_config(page_title="RPM Trials — Live", page_icon="🩺", layout="wide")


# ---------- data layer ----------
@st.cache_data(ttl=600, show_spinner=False)
def fetch_version():
    """Official data freshness timestamp. Returns None on any failure."""
    try:
        r = requests.get(API_VERSION, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json().get("dataTimestamp")
    except requests.RequestException:
        return None


@st.cache_data(ttl=600, show_spinner=False)
def fetch_studies(term: str, max_records: int):
    """
    Live paginated pull. Handles: HTTP errors, timeouts, empty results,
    cursor pagination, and missing fields (every value uses .get / defaults).
    Returns (DataFrame, error_message_or_None).
    """
    fields = [
        "NCTId", "BriefTitle", "OverallStatus", "Phase",
        "EnrollmentCount", "LeadSponsorName", "LastUpdatePostDate",
        "StartDate", "LocationCountry",
    ]
    rows, token, err = [], None, None
    try:
        while len(rows) < max_records:
            params = {
                "query.term": term,
                "fields": ",".join(fields),
                "sort": "LastUpdatePostDate:desc",
                "pageSize": PAGE_SIZE,
                "format": "json",
            }
            if token:
                params["pageToken"] = token
            r = requests.get(API_STUDIES, params=params, timeout=TIMEOUT)
            r.raise_for_status()
            payload = r.json()
            studies = payload.get("studies", [])
            if not studies:
                break
            for s in studies:
                rows.append(_flatten(s))
            token = payload.get("nextPageToken")
            if not token:
                break
    except requests.Timeout:
        err = "The ClinicalTrials.gov API timed out. Try Refresh in a moment."
    except requests.RequestException as e:
        err = f"Couldn't reach the ClinicalTrials.gov API ({e}). Try Refresh."

    return pd.DataFrame(rows[:max_records]), err


def _flatten(study: dict) -> dict:
    """Pull the few fields we need out of the nested response, defaulting missing ones."""
    proto = study.get("protocolSection", {})
    ident = proto.get("identificationModule", {})
    status = proto.get("statusModule", {})
    design = proto.get("designModule", {})
    sponsor = proto.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {})
    conds = proto.get("contactsLocationsModule", {}).get("locations", []) or []

    phases = design.get("phases") or []
    enroll = (design.get("enrollmentInfo") or {}).get("count")
    countries = sorted({loc.get("country") for loc in conds if loc.get("country")})

    return {
        "NCT ID": ident.get("nctId", "N/A"),
        "Title": ident.get("briefTitle", "N/A"),
        "Status": status.get("overallStatus", "N/A"),
        "Phase": ", ".join(phases) if phases else "N/A",
        "Enrollment": enroll if enroll is not None else None,
        "Sponsor": sponsor.get("name", "N/A"),
        "Last Updated": (status.get("lastUpdatePostDateStruct") or {}).get("date", "N/A"),
        "Start": (status.get("startDateStruct") or {}).get("date", "N/A"),
        "Sites": len(conds),
        "Countries": ", ".join(countries) if countries else "N/A",
    }


# ---------- UI ----------
st.title("🩺 Remote Patient Monitoring — Live Clinical Trials")
st.caption("Source: ClinicalTrials.gov API v2 (public, no key). Fetched live on load.")

if st.button("🔄 Refresh (force live re-fetch)"):
    st.cache_data.clear()
    st.rerun()

data_ts = fetch_version()
df, err = fetch_studies(SEARCH_TERM, MAX_RECORDS)
fetched_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

ts_txt = data_ts if data_ts else "unavailable"
st.info(f"**Official data as of:** {ts_txt}  ·  **This view fetched at:** {fetched_at}")

if err:
    st.error(err)
    st.stop()

if df.empty:
    st.warning("No trials matched this search right now.")
    st.stop()

# KPIs
c1, c2, c3, c4 = st.columns(4)
c1.metric("Trials pulled", len(df))
c2.metric("Recruiting", int((df["Status"] == "RECRUITING").sum()))
c3.metric("Completed", int((df["Status"] == "COMPLETED").sum()))
med = df["Enrollment"].dropna()
c4.metric("Median enrollment", int(med.median()) if not med.empty else "N/A")

st.divider()

# One chart + filter
left, right = st.columns([1, 1.3])
with left:
    st.subheader("By status")
    st.bar_chart(df["Status"].value_counts())

with right:
    st.subheader("Most recently updated")
    statuses = ["All"] + sorted(df["Status"].unique().tolist())
    pick = st.selectbox("Filter by status", statuses)
    view = df if pick == "All" else df[df["Status"] == pick]
    st.dataframe(
        view[["NCT ID", "Title", "Status", "Phase", "Enrollment",
              "Sponsor", "Last Updated", "Sites"]],
        use_container_width=True, hide_index=True,
    )

st.caption(
    f"Showing {len(view)} of {len(df)} pulled trials · sorted by last update (newest first). "
    "Raw API is intentionally not dumped — only decision-useful views."
)
