"""Read-only access to Search Console and GA4 with a service-account key. Nothing here writes to Google."""
from pathlib import Path
from urllib.parse import quote

from .dates import Range
from .site import SECRETS

SCOPES = [
    "https://www.googleapis.com/auth/webmasters.readonly",
    "https://www.googleapis.com/auth/analytics.readonly",
]
KEY_FILE = SECRETS / "service-account.json"      # option A: robot account key
CLIENT_FILE = SECRETS / "oauth-client.json"      # option B: "Desktop app" login ID from Google Cloud
TOKEN_FILE = SECRETS / "google-token.json"       # option B: written by 'seo-studio login'
SETUP_HINT = (
    "Not signed in to Google yet. Put the Desktop-app login file in secrets/oauth-client.json, then run "
    "'seo-studio login' and sign in with the Google account that can "
    "see Search Console and GA4 (see README, Set up)."
)


class GoogleError(RuntimeError):
    pass


class Google:
    """Thin wrapper over the REST APIs. Each method returns plain dicts, so the rest of the code can be tested with a fake."""

    def __init__(self, key_file: Path = KEY_FILE, token_file: Path = TOKEN_FILE):
        from google.auth.transport.requests import AuthorizedSession, Request

        if key_file.exists():
            from google.oauth2 import service_account

            creds = service_account.Credentials.from_service_account_file(str(key_file), scopes=SCOPES)
            self.email = creds.service_account_email
        elif token_file.exists():
            from google.auth.exceptions import RefreshError
            from google.oauth2.credentials import Credentials

            creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
            if not creds.valid:
                try:
                    creds.refresh(Request())
                except RefreshError as err:
                    raise GoogleError(f"The Google sign-in expired ({err}). Run 'seo-studio login' again.") from err
                token_file.write_text(creds.to_json(), encoding="utf-8")
            self.email = "your signed-in Google account"
        else:
            raise GoogleError(SETUP_HINT)
        self._http = AuthorizedSession(creds)

    def _post(self, url: str, body: dict) -> dict:
        r = self._http.post(url, json=body, timeout=60)
        if r.status_code >= 400:
            detail = r.json().get("error", {}).get("message", r.text[:300]) if r.text else r.reason
            if r.status_code == 403:
                detail += f" (Can {self.email} open this property in Search Console / GA4?)"
            raise GoogleError(f"Google said {r.status_code}: {detail}")
        return r.json()

    # Search Console
    def sites(self) -> list[dict]:
        r = self._http.get("https://searchconsole.googleapis.com/webmasters/v3/sites", timeout=30)
        if r.status_code >= 400:
            raise GoogleError(f"Google said {r.status_code}: {r.text[:300]}")
        return r.json().get("siteEntry", [])

    def search(self, prop: str, rng: Range, dimensions: list[str], row_limit: int = 5000,
               search_type: str = "web") -> list[dict]:
        """Rows: {'keys': [...], 'clicks', 'impressions', 'ctr', 'position'}. No dimensions = one total row.
        search_type: web, image, video, news, discover or googleNews."""
        start, end = rng.iso()
        rows: list[dict] = []
        start_row = 0
        while True:
            body = {"startDate": start, "endDate": end, "dimensions": dimensions, "type": search_type,
                    "rowLimit": min(row_limit, 25000), "startRow": start_row}
            got = self._post(
                f"https://searchconsole.googleapis.com/webmasters/v3/sites/{quote(prop, safe='')}/searchAnalytics/query", body
            ).get("rows", [])
            rows += got
            if not dimensions or len(got) < body["rowLimit"] or len(rows) >= row_limit:
                return rows[:row_limit]
            start_row += len(got)

    def search_filtered(self, prop: str, rng: Range, filter_groups: list[dict]) -> list[dict]:
        """Totals for one period with Search Console filters, e.g. a single page."""
        start, end = rng.iso()
        body = {"startDate": start, "endDate": end, "type": "web", "dimensionFilterGroups": filter_groups}
        return self._post(
            f"https://searchconsole.googleapis.com/webmasters/v3/sites/{quote(prop, safe='')}/searchAnalytics/query", body
        ).get("rows", [])

    def sitemaps(self, prop: str) -> list[dict]:
        r = self._http.get(
            f"https://searchconsole.googleapis.com/webmasters/v3/sites/{quote(prop, safe='')}/sitemaps", timeout=30)
        if r.status_code >= 400:
            raise GoogleError(f"Google said {r.status_code}: {r.text[:300]}")
        return r.json().get("sitemap", [])

    def inspect(self, prop: str, url: str) -> dict:
        body = {"inspectionUrl": url, "siteUrl": prop, "languageCode": "en-US"}
        res = self._post("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect", body)
        return res.get("inspectionResult", {})

    # GA4
    def ga4(self, property_id: str, ranges: list[tuple[str, Range]], dimensions: list[str], metrics: list[str],
            exclude_cities: list[str], limit: int = 200, only_channel: str = "",
            order_by: str = "sessions") -> list[dict]:
        """Rows: {'range': name, 'dims': [...], 'metrics': {name: float}}. The owner's cities are filtered out.
        only_channel: e.g. 'Organic Search' to see only visitors from Google."""
        body: dict = {
            "dateRanges": [{"startDate": r.iso()[0], "endDate": r.iso()[1], "name": name} for name, r in ranges],
            "dimensions": [{"name": d} for d in dimensions],
            "metrics": [{"name": m} for m in metrics],
            "limit": limit,
        }
        filters = []
        if exclude_cities:
            filters.append({"notExpression": {"filter": {"fieldName": "city", "inListFilter": {"values": exclude_cities}}}})
        if only_channel:
            filters.append({"filter": {"fieldName": "sessionDefaultChannelGroup",
                                       "stringFilter": {"matchType": "EXACT", "value": only_channel}}})
        if len(filters) == 1:
            body["dimensionFilter"] = filters[0]
        elif filters:
            body["dimensionFilter"] = {"andGroup": {"expressions": filters}}
        if order_by in metrics:
            body["orderBys"] = [{"metric": {"metricName": order_by}, "desc": True}]
        res = self._post(f"https://analyticsdata.googleapis.com/v1beta/properties/{property_id}:runReport", body)
        names = [h["name"] for h in res.get("dimensionHeaders", [])]
        mnames = [h["name"] for h in res.get("metricHeaders", [])]
        out = []
        for row in res.get("rows", []):
            dims = [v["value"] for v in row.get("dimensionValues", [])]
            rng = dims[names.index("dateRange")] if "dateRange" in names else ranges[0][0]
            dims = [v for n, v in zip(names, dims) if n != "dateRange"]
            out.append({"range": rng, "dims": dims,
                        "metrics": {m: float(v["value"]) for m, v in zip(mnames, row["metricValues"])}})
        return out
