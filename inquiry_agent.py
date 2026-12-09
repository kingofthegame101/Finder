"""
Built-in Price Inquiry Agent (询价助手).

Helps the user delegate price & condition inquiries for used machines (e.g. Gallus EM 280)
and machine parts:
1. Scans the listing page (and same-domain contact page if needed) for direct seller
   email addresses, phone/WhatsApp numbers, WeChat IDs, or marketplace inquiry forms.
2. Drafts a tailored, professional price inquiry in the seller's language
   (English, Chinese, Bilingual EN+中文, or German+English).
3. Sends the inquiry automatically by email when SMTP credentials are configured,
   or prepares 1-tap WhatsApp / mailto / portal-form actions and logs the inquiry.
"""

from __future__ import annotations

import os
import re
import smtplib
import ssl
import urllib.parse
from email.message import EmailMessage
from typing import Any

from scraper import (
    PageScraperParser,
    _extract_domain,
    extract_contacts_from_parsed,
    get_country_profile,
    get_proxy_for_country,
    http_get,
)

PORTAL_FORM_DOMAINS = {
    "machineseeker.com",
    "maschinensucher.de",
    "exapro.com",
    "machinio.com",
    "surplusrecord.com",
    "1688.com",
    "alibaba.com",
    "made-in-china.com",
    "presscity.com",
    "machinepoint.com",
}

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _is_portal_domain(domain: str) -> bool:
    return any(domain == d or domain.endswith("." + d) for d in PORTAL_FORM_DOMAINS)


def detect_seller_language(title: str, url: str, country: str = "global") -> str:
    domain = _extract_domain(url)
    if _CJK_RE.search(title or "") or domain.endswith((".cn", ".com.cn", ".tw")) or "1688.com" in domain or country in ("cn", "tw"):
        return "zh"
    if domain.endswith((".de", ".at", ".ch")) or "maschinensucher" in domain:
        return "de_en"
    return "en"


def inspect_seller_contacts(
    url: str,
    existing_contacts: dict[str, Any] | None = None,
    country: str = "global",
    is_sample: bool = False,
) -> dict[str, Any]:
    """Finds direct seller contact channels from the listing URL without bypassing any portal gates."""
    base: dict[str, Any] = {
        "emails": list((existing_contacts or {}).get("emails") or []),
        "phones": list((existing_contacts or {}).get("phones") or []),
        "whatsapp": str((existing_contacts or {}).get("whatsapp") or ""),
        "wechat": str((existing_contacts or {}).get("wechat") or ""),
        "contact_url": str((existing_contacts or {}).get("contact_url") or url),
    }
    domain = _extract_domain(url)
    base["is_portal"] = _is_portal_domain(domain)

    if is_sample or not url.startswith(("http://", "https://")):
        return base

    if base["emails"] or base["whatsapp"] or base["wechat"]:
        return base

    proxy_url = get_proxy_for_country(country)
    accept_lang = get_country_profile(country)["accept_lang"]

    try:
        body = http_get(url, timeout=6.5, max_bytes=320_000, lang=accept_lang, proxy_url=proxy_url)
        parser = PageScraperParser(base_url=url)
        parser.feed(body)
        found = extract_contacts_from_parsed(parser, " ".join(parser.text_chunks), url)

        # If listing page has a same-domain /contact page and no email yet, check it once (skip big portals)
        if not found["emails"] and not base["is_portal"] and parser.contact_links:
            first_contact = parser.contact_links[0]
            if _extract_domain(first_contact) == domain and first_contact.rstrip("/") != url.rstrip("/"):
                try:
                    c_body = http_get(first_contact, timeout=5.0, max_bytes=220_000, lang=accept_lang, proxy_url=proxy_url)
                    c_parser = PageScraperParser(base_url=first_contact)
                    c_parser.feed(c_body)
                    c_found = extract_contacts_from_parsed(c_parser, " ".join(c_parser.text_chunks), first_contact)
                    found["emails"] = c_found["emails"] or found["emails"]
                    found["phones"] = found["phones"] or c_found["phones"]
                    found["whatsapp"] = found["whatsapp"] or c_found["whatsapp"]
                    found["wechat"] = found["wechat"] or c_found["wechat"]
                except Exception:
                    pass

        for key in ("emails", "phones", "whatsapp", "wechat", "contact_url"):
            if found.get(key):
                base[key] = found[key]
    except Exception:
        pass

    return base


def _build_questions_list(topics: list[str], search_type: str, lang: str) -> list[str]:
    is_machine = search_type == "machines"
    active = set(topics or ["price", "condition", "shipping"])
    lines: list[str] = []

    if lang == "zh":
        if "price" in active:
            lines.append("1. 请问这台设备的最低报价是多少（不含税/含税或出口离岸价 FOB/EXW）？" if is_machine else "1. 请问该型号的单价、起订量（MOQ）及阶梯报价是多少？")
        if "condition" in active:
            lines.append("2. 设备目前是否在正常运行？能否提供近期的开机试印视频和实拍照片？" if is_machine else "2. 请问是否为全新原装现货？质保期多久？")
        if "specs" in active:
            lines.append("3. 请确认详细配置（出厂年份、色组数量、UV干燥/模切单元、运行小时数及附带配件）。" if is_machine else "3. 请提供完整的规格参数表（Datasheet）以便核对尺寸与接口。")
        if "shipping" in active:
            lines.append("4. 设备目前所在地在哪里？是否可以安排现场看机，以及协助拆机打包与运输？" if is_machine else "4. 请问付款后的交货期（Lead Time）及运费如何计算？")
        return lines

    if lang == "de_en":
        if "price" in active:
            lines.append("1. Können Sie uns bitte Ihren besten Preis nennen (EXW / FOB)? / Could you please share your best asking price (EXW / FOB)?")
        if "condition" in active:
            lines.append("2. Ist die Maschine noch unter Strom / im Betrieb? Haben Sie ein aktuelles Video? / Is the machine currently under power, and could you share a recent running video?")
        if "specs" in active:
            lines.append("3. Bitte bestätigen Sie Baujahr, Ausstattung, Betriebsstunden und Zubehör. / Please confirm the year, full configuration, operating hours, and included tooling.")
        if "shipping" in active:
            lines.append("4. Wo steht die Maschine und ist Demontage/Verladung möglich? / Where is it located and can dismantling/loading be arranged?")
        return lines

    # English default
    if "price" in active:
        lines.append(
            "1. Could you please share your best asking price (EXW, and FOB/CIF if available)?"
            if is_machine
            else "1. Could you please share the unit price, minimum order quantity (MOQ), and volume pricing?"
        )
    if "condition" in active:
        lines.append(
            "2. Is the machine still available and currently under power? Could you share recent photos and a short video of it running?"
            if is_machine
            else "2. Is this item currently in stock (new/original), and what warranty applies?"
        )
    if "specs" in active:
        lines.append(
            "3. Could you confirm the exact year, full configuration (print units, drying, die-cutting, accessories), and approximate running hours?"
            if is_machine
            else "3. Could you provide the full technical datasheet / specification sheet?"
        )
    if "shipping" in active:
        lines.append(
            "4. Where is the machine located for inspection, and can you assist with dismantling, packing, and container loading?"
            if is_machine
            else "4. What is the estimated lead time and shipping cost?"
        )
    return lines


def draft_price_inquiry(
    title: str,
    url: str,
    supplier: str = "",
    specs: dict[str, str] | None = None,
    search_type: str = "machines",
    inquiry_lang: str = "auto",
    topics: list[str] | None = None,
    custom_note: str = "",
    buyer_name: str = "",
    buyer_contact: str = "",
    buyer_country: str = "",
    listing_country: str = "global",
) -> dict[str, str]:
    """Generates a ready-to-send subject and message tailored to the exact machine or part."""
    clean_title = (title or "Machine Listing").strip()
    specs = specs or {}
    lang = detect_seller_language(clean_title, url, listing_country) if inquiry_lang == "auto" else inquiry_lang
    chosen_topics = topics or ["price", "condition", "shipping"]

    spec_summary_parts = [f"{k}: {v}" for k, v in list(specs.items())[:4]]
    spec_line = " | ".join(spec_summary_parts)

    sign_name = buyer_name.strip() or ("Purchasing Team" if lang != "zh" else "采购负责人")
    contact_line_en = f"\nReply contact: {buyer_contact.strip()}" if buyer_contact.strip() else ""
    dest_line_en = f"\nDestination / Buyer location: {buyer_country.strip()}" if buyer_country.strip() else ""
    contact_line_zh = f"\n联系方式：{buyer_contact.strip()}" if buyer_contact.strip() else ""
    dest_line_zh = f"\n收货地区：{buyer_country.strip()}" if buyer_country.strip() else ""

    def build_zh() -> tuple[str, str]:
        subj = f"询价：{clean_title}"
        qs = "\n".join(_build_questions_list(chosen_topics, search_type, "zh"))
        extra = f"\n补充说明：{custom_note.strip()}\n" if custom_note.strip() else ""
        ref = f"\n参考信息：{spec_line}" if spec_line else ""
        link_txt = f"\n产品链接：{url}" if url else ""
        body = (
            f"您好{('（' + supplier + '）') if supplier else ''}：\n\n"
            f"我们在网上看到贵司发布的【{clean_title}】，很感兴趣，想向您咨询以下信息：{ref}{link_txt}\n\n"
            f"{qs}\n{extra}\n"
            f"盼复，谢谢！\n"
            f"{sign_name}{dest_line_zh}{contact_line_zh}"
        )
        return subj, body

    def build_en() -> tuple[str, str]:
        subj = f"Price & Availability Inquiry: {clean_title}"
        qs = "\n".join(_build_questions_list(chosen_topics, search_type, "en"))
        extra = f"\nAdditional notes: {custom_note.strip()}\n" if custom_note.strip() else ""
        ref = f"\nListed details: {spec_line}" if spec_line else ""
        link_txt = f"\nListing link: {url}" if url else ""
        greeting = f"Hello {supplier} Sales Team," if supplier else "Hello,"
        body = (
            f"{greeting}\n\n"
            f"We are interested in purchasing your listed {clean_title} and would appreciate a quotation and details:{ref}{link_txt}\n\n"
            f"{qs}\n{extra}\n"
            f"Thank you, and we look forward to your reply.\n\n"
            f"Best regards,\n"
            f"{sign_name}{dest_line_en}{contact_line_en}"
        )
        return subj, body

    def build_de_en() -> tuple[str, str]:
        subj = f"Preisanfrage / Price Inquiry: {clean_title}"
        qs = "\n".join(_build_questions_list(chosen_topics, search_type, "de_en"))
        extra = f"\nNote / Hinweis: {custom_note.strip()}\n" if custom_note.strip() else ""
        ref = f"\nDetails: {spec_line}" if spec_line else ""
        link_txt = f"\nLink: {url}" if url else ""
        body = (
            f"Guten Tag / Hello{(' ' + supplier) if supplier else ''},\n\n"
            f"wir interessieren uns für Ihr Angebot / we are interested in your listing: {clean_title}.{ref}{link_txt}\n\n"
            f"{qs}\n{extra}\n"
            f"Mit freundlichen Grüßen / Best regards,\n"
            f"{sign_name}{dest_line_en}{contact_line_en}"
        )
        return subj, body

    if lang == "zh":
        subject, message = build_zh()
    elif lang == "de_en":
        subject, message = build_de_en()
    elif lang == "bilingual":
        subj_en, body_en = build_en()
        _, body_zh = build_zh()
        subject = f"{subj_en} / 询价"
        message = f"{body_en}\n\n" + ("-" * 40) + f"\n\n{body_zh}"
    else:
        subject, message = build_en()

    return {"language_used": lang, "subject": subject, "message": message}


def send_inquiry_email(
    to_email: str,
    subject: str,
    message: str,
    reply_to: str = "",
) -> dict[str, Any]:
    """Sends the inquiry email directly via SMTP when SMTP_HOST/SMTP_USER/SMTP_PASS are configured."""
    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    smtp_port = int(os.environ.get("SMTP_PORT", "587").strip() or "587")
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_pass = os.environ.get("SMTP_PASS", "").strip()
    smtp_from = os.environ.get("SMTP_FROM", "").strip() or smtp_user

    if not (smtp_host and smtp_user and smtp_pass):
        return {
            "sent": False,
            "error_code": "smtp_not_configured",
            "detail": "SMTP email credentials are not set on the server yet.",
        }

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = smtp_from
    msg["To"] = to_email.strip()
    if reply_to.strip() and "@" in reply_to:
        msg["Reply-To"] = reply_to.strip()
    msg.set_content(message)

    context = ssl.create_default_context()
    if smtp_port == 465:
        with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=12, context=context) as server:
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
    else:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=12) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)

    return {"sent": True, "to": to_email.strip()}


def build_quick_send_links(contacts: dict[str, Any], subject: str, message: str) -> dict[str, str]:
    """Builds 1-tap mailto: and WhatsApp wa.me links for phones and desktops."""
    emails = contacts.get("emails") or []
    first_email = emails[0] if emails else ""
    mailto_url = (
        f"mailto:{urllib.parse.quote(first_email)}?subject={urllib.parse.quote(subject)}&body={urllib.parse.quote(message)}"
        if first_email
        else ""
    )
    wa_num = re.sub(r"\D", "", str(contacts.get("whatsapp") or ""))
    whatsapp_url = f"https://wa.me/{wa_num}?text={urllib.parse.quote(message)}" if len(wa_num) >= 8 else ""
    return {
        "mailto_url": mailto_url,
        "whatsapp_url": whatsapp_url,
        "contact_url": str(contacts.get("contact_url") or ""),
    }
