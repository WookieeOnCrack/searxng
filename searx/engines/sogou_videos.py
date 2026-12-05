# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sogou-Videos: A search engine for retrieving videos from Sogou."""

import contextlib
import typing as t
from datetime import datetime, timedelta
from urllib.parse import urlencode

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, Video

if t.TYPE_CHECKING:
    from searx.extended_types import SXNG_Response
    from searx.search.processors import OnlineParams

about = {
    "website": "https://v.sogou.com/",
    "use_official_api": False,
    "require_api_key": False,
    "results": "JSON",
}
language = "zh"

categories = ["videos"]
paging = True
results_per_page = 10

# Base URL
base_url = "https://v.sogou.com"


def request(query: str, params: "OnlineParams") -> None:
    query_params = {
        "page": params["pageno"],
        "pagesize": 10,
        "query": query,
    }
    params["url"] = f"{base_url}/api/video/shortVideoV2?{urlencode(query_params)}"


def response(resp: "SXNG_Response") -> EngineResults:
    try:
        data: dict[str, t.Any | dict[str, t.Any]] = resp.json()
    except Exception as e:
        raise SearxEngineAPIException(f"Invalid response: {e}") from e

    results = EngineResults()

    for entry in data.get("data", {}).get("list", []):
        entry: dict[str, str]
        if not entry.get("titleEsc") or not entry.get("url"):
            continue

        video_url = entry.get("url", "")
        if video_url.startswith("/vc/np"):
            video_url = f"{base_url}{video_url}"

        published_date: datetime | None = None
        if entry.get("date"):
            with contextlib.suppress(ValueError, TypeError):
                published_date = datetime.fromisoformat(entry["date"])

        length: timedelta | None = None
        if entry.get("duration"):
            with contextlib.suppress(ValueError, TypeError):
                timediff = datetime.strptime(entry["duration"], "%M:%S")
                length = timedelta(minutes=timediff.minute, seconds=timediff.second)

        results.add(
            Video(
                url=video_url,
                title=entry["titleEsc"],
                content=entry["site"],
                length=length,
                publishedDate=published_date,
                thumbnail=entry["picurl"],
            )
        )

    return results
