# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sogou-Images: A search engine for retrieving images from Sogou."""

import json
import re
import typing as t
from urllib.parse import urlencode

from searx.result_types import EngineResults, Image
from searx.utils import humanize_bytes

if t.TYPE_CHECKING:
    from searx.extended_types import SXNG_Response
    from searx.search.processors import OnlineParams

# about
about = {
    "website": "https://pic.sogou.com/",
    "wikidata_id": "Q7554565",
    "use_official_api": False,
    "require_api_key": False,
    "results": "HTML",
}

# engine dependent config
categories = ["images"]
paging = True

base_url = "https://pic.sogou.com"


def request(query: str, params: "OnlineParams") -> None:
    query_params = {
        "query": query,
        "start": (params["pageno"] - 1) * 48,
    }
    params["url"] = f"{base_url}/pics?{urlencode(query_params)}"


def response(resp: "SXNG_Response") -> EngineResults:
    results = EngineResults()
    match = re.search(r"window\.__INITIAL_STATE__\s*=\s*({.*?})\w*</script>", resp.text, re.DOTALL)
    if not match:
        return results

    data: dict[str, dict[str, list[dict[str, str | t.Any]]]] = json.loads(match[1])
    for item in data.get("searchList", {}).get("searchList", []):
        humanized_size = humanize_bytes(int(item.get("size", 0))) if item.get("size") else ""
        img_w, img_h = item.get("width"), item.get("height")
        results.add(
            Image(
                url=item.get("url", ""),
                thumbnail_src=item.get("oriPicUrl", ""),
                img_src=item.get("oriPicUrl", ""),
                content=item.get("content_major", ""),
                title=item.get("title", ""),
                source=item.get("ch_site_name", ""),
                filesize=humanized_size,
                resolution=f"{img_w} x {img_h}" if img_w and img_h else "",
            )
        )

    return results
