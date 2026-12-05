# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sogou search engine for searxng"""

import contextlib
import re
import typing as t
from datetime import datetime
from urllib.parse import urlencode

import curl_cffi
from lxml import html

from searx.exceptions import SearxEngineCaptchaException
from searx.result_types import EngineResults, MainResult
from searx.utils import extract_text

if t.TYPE_CHECKING:
    from searx.extended_types import SXNG_Response
    from searx.search.processors import OnlineParams

# Metadata
about = {
    "website": "https://www.sogou.com/",
    "wikidata_id": "Q7554565",
    "use_official_api": False,
    "require_api_key": False,
    "results": "HTML",
}
language = "zh"

# Engine Configuration
categories = ["general"]
paging = True
time_range_support = True

time_range_dict = {
    "day": "inttime_day",
    "week": "inttime_week",
    "month": "inttime_month",
    "year": "inttime_year",
}

# Base URL
base_url = "https://www.sogou.com"

xpath_results = '//div[@class="results"]/div[contains(@class, "reactResult") or contains(@class, "vrwrap")]'
xpath_title = './/h3[contains(@class, "vr-title")]/a'
xpath_url = './/h3[contains(@class, "vr-title")]/a/@href'


def request(query: str, params: "OnlineParams") -> None:
    query_params = {
        "query": query,
        "page": params["pageno"],
    }

    if time_range_dict.get(params["time_range"]):  # pyright: ignore[reportArgumentType]
        query_params["s_from"] = time_range_dict.get(params["time_range"])  # pyright: ignore[reportArgumentType]
        query_params["tsn"] = 1

    header_order = (
        "Host,Connection,"
        "sec-ch-ua,sec-ch-ua-mobile,sec-ch-ua-platform,"
        "Upgrade-Insecure-Requests,User-Agent,Accept,"
        "Sec-Fetch-Site,Sec-Fetch-Mode,Sec-Fetch-User,Sec-Fetch-Dest,"
        "Referer,Accept-Encoding,Accept-Language,Cookie"
    )

    params["allow_redirects"] = False
    params["url"] = f"{base_url}/web?{urlencode(query_params)}"
    params["headers"]["Connection"] = "keep-alive"
    params["headers"]["sec-fetch-site"] = "same-origin"
    params["headers"]["Referer"] = f"{base_url}/"
    # drop impersonate default headers - curl_cffi will drop header with None as value
    params["headers"]["cache-control"] = None  # pyright: ignore[reportArgumentType]
    params["curl_options"] = {curl_cffi.CurlOpt.HTTPHEADER_ORDER: header_order}


def response(resp: "SXNG_Response") -> EngineResults:
    if "https://www.sogou.com/captcha/" in resp.headers.get("Location", ""):
        raise SearxEngineCaptchaException()

    dom = resp.html()
    results = EngineResults()

    for item in dom.xpath(xpath_results):
        item: html.HtmlElement
        item_html = html.tostring(item, encoding="unicode")
        parse_func: t.Callable[..., MainResult | None] = (
            _parse_results if item.get("class") == "reactResult" else _parse_results_with_image
        )
        if result := parse_func(item, item_html):
            results.add(result)
    return results


def _extract_url(url: str | None, item_html: str) -> str | None:
    if url and url.startswith("/link?url="):
        match = re.search(r'data-url="([^"]+)"', item_html)
        return match[1] if match else f"{base_url}{url}"
    return url


def _parse_date(text: str | None) -> datetime | None:
    if text:
        text = text.strip().lstrip("-").strip()
        if date_match := re.search(r"(\d{4}-\d{1,2}-\d{1,2})", text):
            with contextlib.suppress(ValueError, TypeError):
                y, m, d = date_match[1].split("-")
                return datetime(year=int(y), month=int(m), day=int(d))
    return None


def _parse_results(item: html.HtmlElement, item_html: str) -> MainResult | None:
    title = extract_text(item.xpath(xpath_title))
    content = extract_text(item.xpath('.//div[contains(@class,"base-ellipsis")]'))
    url = _extract_url(extract_text(item.xpath(xpath_url)), item_html)
    publishedDate = _parse_date(extract_text(item.xpath('.//a[contains(@class,"cite")]')))
    if title and url:
        return MainResult(
            title=title,
            url=url,
            content=content or "",
            publishedDate=publishedDate,
        )
    return None


def _parse_results_with_image(item: html.HtmlElement, item_html: str) -> MainResult | None:
    title = extract_text(item.xpath(xpath_title))
    content = extract_text(item.xpath('.//div[contains(@class, "attribute-centent")]'))
    if not content:
        content = extract_text(item.xpath('.//div[contains(@class, "fz-mid space-txt")]'))
    url = _extract_url(extract_text(item.xpath(xpath_url)), item_html)
    publishedDate = _parse_date(extract_text(item.xpath('.//span[@class="cite-date"]')))

    thumbnail = ""
    if thumbnail_src := extract_text(item.xpath('.//div[contains(@class, "img-layout")]//img/@src')):
        thumbnail = thumbnail_src.replace("http://", "https://")

    if title and url:
        return MainResult(
            title=title,
            content=content or "",
            url=url,
            publishedDate=publishedDate,
            thumbnail=thumbnail,
        )
    return None
