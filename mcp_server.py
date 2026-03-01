import os
import re
import csv
import base64
from datetime import datetime

from pydantic import Field
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv
from googleapiclient.discovery import build
import resend

load_dotenv()

mcp = FastMCP("YouTubeAgentMCP", log_level="ERROR")

YTB_API_KEY = os.getenv("YTB_API_KEY", "")
YTB_EMAIL_KEY_RESEND = os.getenv("YTB_EMAIL_KEY_RESEND", "")
SENDER_EMAIL = "{your_sender_name} <onboarding@resend.dev>"
REPLY_TO_EMAIL = "{your_email_here}"
STATS_DIR = "stats"

YOUTUBE_CATEGORIES = {
    "1": "Film & Animation", "2": "Autos & Vehicles", "10": "Music",
    "15": "Pets & Animals", "17": "Sports", "18": "Short Movies",
    "19": "Travel & Events", "20": "Gaming", "21": "Videoblogging",
    "22": "People & Blogs", "23": "Comedy", "24": "Entertainment",
    "25": "News & Politics", "26": "Howto & Style", "27": "Education",
    "28": "Science & Technology", "29": "Nonprofits & Activism",
    "30": "Movies", "31": "Anime/Animation", "32": "Action/Adventure",
    "33": "Classics", "34": "Comedy (Movies)", "35": "Documentary",
    "36": "Drama", "37": "Family", "38": "Foreign",
    "39": "Horror", "40": "Sci-Fi/Fantasy", "41": "Thriller",
    "42": "Shorts", "43": "Shows", "44": "Trailers",
}


def _get_youtube_service():
    return build("youtube", "v3", developerKey=YTB_API_KEY)


def _parse_duration_to_minutes(duration: str) -> float:
    match = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration)
    if not match:
        return 0.0
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return round(hours * 60 + minutes + seconds / 60, 2)


def _save_csv(data: list[dict], filename: str) -> str:
    os.makedirs(STATS_DIR, exist_ok=True)
    filepath = os.path.join(STATS_DIR, filename)
    if not data:
        return filepath
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)
    return filepath


def _md_to_html(md_text: str) -> str:
    lines = md_text.strip().split("\n")
    html_lines = []
    in_list = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("- "):
            if not in_list:
                html_lines.append("<ul>")
                in_list = True
            item = stripped[2:]
            item = re.sub(
                r"\*\*(.+?)\*\*",
                r"<strong>\1</strong>",
                item,
            )
            html_lines.append(f"<li>{item}</li>")
        else:
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            if not stripped:
                continue
            converted = re.sub(
                r"\*\*(.+?)\*\*",
                r"<strong>\1</strong>",
                stripped,
            )
            html_lines.append(f"<p>{converted}</p>")
    if in_list:
        html_lines.append("</ul>")
    return "\n".join(html_lines)


def _build_html_table(data: list[dict]) -> str:
    if not data:
        return "<p>No data available.</p>"
    html = (
        '<table border="1" cellpadding="8" cellspacing="0" '
        'style="border-collapse: collapse; font-family: Arial, sans-serif;">'
    )
    html += "<thead><tr>"
    for key in data[0].keys():
        header = key.replace("_", " ").title()
        html += (
            f'<th style="background-color: #1a1a2e; color: #ffffff; '
            f'padding: 10px; text-align: left;">{header}</th>'
        )
    html += "</tr></thead><tbody>"
    for i, row in enumerate(data):
        bg = "#f8f9fa" if i % 2 == 0 else "#ffffff"
        html += f'<tr style="background-color: {bg};">'
        for value in row.values():
            td_style = "padding: 8px; border: 1px solid #dee2e6;"
            html += f'<td style="{td_style}">{value}</td>'
        html += "</tr>"
    html += "</tbody></table>"
    return html


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool(
    name="get_channel_stats",
    description=(
        "Get statistics for one or more YouTube channels. "
        "Returns: channel name, subscriber count, "
        "total view count, video count, country, "
        "custom URL, keywords, and creation date. "
        "Results ranked by subscribers (desc) "
        "and saved to CSV."
    ),
)
def get_channel_stats(
    channel_ids: str = Field(
        description=(
            "One or more YouTube channel IDs separated by commas "
            "(e.g. 'UCxxxxx' or 'UCxxxxx,UCyyyyy')"
        )
    ),
):
    youtube = _get_youtube_service()
    ids = [cid.strip() for cid in channel_ids.split(",") if cid.strip()]

    response = youtube.channels().list(
        part="snippet,statistics,brandingSettings",
        id=",".join(ids),
    ).execute()

    channels = []
    for item in response.get("items", []):
        snippet = item["snippet"]
        stats = item["statistics"]
        branding = item.get("brandingSettings", {}).get("channel", {})
        channels.append({
            "channel_name": snippet.get("title", "N/A"),
            "channel_id": item["id"],
            "subscriber_count": int(stats.get("subscriberCount", 0)),
            "total_view_count": int(stats.get("viewCount", 0)),
            "video_count": int(stats.get("videoCount", 0)),
            "country": snippet.get("country", "N/A"),
            "custom_url": snippet.get("customUrl", "N/A"),
            "keywords": branding.get("keywords", "N/A"),
            "created_at": snippet.get("publishedAt", "N/A")[:10],
        })

    channels.sort(key=lambda x: x["subscriber_count"], reverse=True)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    csv_filename = f"ytb_agent_channel_stats_{timestamp}.csv"
    csv_path = _save_csv(channels, csv_filename)

    md = "## YouTube Channel Statistics\n\n"
    md += (
        "| # | Channel | Subscribers | Total Views | Videos "
        "| Country | Custom URL | Keywords | Created |\n"
    )
    md += (
        "|---|---------|-------------|-------------|--------"
        "|---------|------------|----------|--------|\n"
    )

    for i, ch in enumerate(channels, 1):
        kw = str(ch["keywords"])
        kw_display = (kw[:30] + "...") if len(kw) > 30 else kw
        md += (
            f"| {i} | {ch['channel_name']} | {ch['subscriber_count']:,} | "
            f"{ch['total_view_count']:,} | {ch['video_count']:,} | "
            f"{ch['country']} | {ch['custom_url']} | {kw_display} | "
            f"{ch['created_at']} |\n"
        )

    md += f"\n**CSV saved to:** `{csv_path}`"
    return md


@mcp.tool(
    name="get_video_stats",
    description=(
        "Get statistics for one or more YouTube videos. "
        "Returns: title, view count, like count, comment count, "
        "duration in minutes, tags, category, engagement rate "
        "((likes + comments) / views), and publish date. "
        "Results ranked by views (desc) "
        "and saved to CSV."
    ),
)
def get_video_stats(
    video_ids: str = Field(
        description=(
            "One or more YouTube video IDs separated by commas "
            "(e.g. 'dQw4w9WgXcQ' or 'dQw4w9WgXcQ,jNQXAC9IVRw')"
        )
    ),
):
    youtube = _get_youtube_service()
    ids = [vid.strip() for vid in video_ids.split(",") if vid.strip()]

    response = youtube.videos().list(
        part="snippet,statistics,contentDetails",
        id=",".join(ids),
    ).execute()

    videos = []
    for item in response.get("items", []):
        snippet = item["snippet"]
        stats = item["statistics"]
        content = item["contentDetails"]

        view_count = int(stats.get("viewCount", 0))
        like_count = int(stats.get("likeCount", 0))
        comment_count = int(stats.get("commentCount", 0))

        engagement_rate = 0.0
        if view_count > 0:
            engagement_rate = round(
                (like_count + comment_count) / view_count * 100, 4
            )

        duration_minutes = _parse_duration_to_minutes(
            content.get("duration", "PT0S")
        )

        category_id = snippet.get("categoryId", "")
        category_name = YOUTUBE_CATEGORIES.get(
            category_id, f"Unknown ({category_id})"
        )

        tags = ", ".join(snippet.get("tags", [])[:10])

        videos.append({
            "title": snippet.get("title", "N/A"),
            "video_id": item["id"],
            "view_count": view_count,
            "like_count": like_count,
            "comment_count": comment_count,
            "duration_minutes": duration_minutes,
            "tags": tags if tags else "N/A",
            "category": category_name,
            "engagement_rate_pct": engagement_rate,
            "published_at": snippet.get("publishedAt", "N/A")[:10],
        })

    videos.sort(key=lambda x: x["view_count"], reverse=True)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    csv_filename = f"ytb_agent_video_stats_{timestamp}.csv"
    csv_path = _save_csv(videos, csv_filename)

    md = "## YouTube Video Statistics\n\n"
    md += (
        "| # | Title | Views | Likes | Comments "
        "| Duration (min) | Category | Engagement Rate | Published |\n"
    )
    md += (
        "|---|-------|-------|-------|----------"
        "|---------------|----------|-----------------|----------|\n"
    )

    for i, v in enumerate(videos, 1):
        raw_title = v["title"]
        title = (raw_title[:40] + "...") if len(raw_title) > 40 else raw_title
        md += (
            f"| {i} | {title} | {v['view_count']:,} | "
            f"{v['like_count']:,} | {v['comment_count']:,} | "
            f"{v['duration_minutes']} | {v['category']} | "
            f"{v['engagement_rate_pct']}% | {v['published_at']} |\n"
        )

    if videos:
        md += f"\n**Tags (top video):** {videos[0]['tags']}\n"
    md += f"\n**CSV saved to:** `{csv_path}`"
    return md


@mcp.tool(
    name="send_email_stats",
    description=(
        "Send a YouTube statistics report via email. "
        "Reads the CSV from a previous stats query "
        "and sends it as an HTML table with the "
        "CSV file attached. Include the key insights "
        "you generated when presenting the results."
    ),
)
def send_email_stats(
    recipient_email: str = Field(
        description="The recipient's email address"
    ),
    csv_file_path: str = Field(
        description=(
            "Path to the CSV file to send "
            "(from a previous get_channel_stats "
            "or get_video_stats result)"
        )
    ),
    stats_type: str = Field(
        description=(
            "Type of stats being sent: "
            "'channel' or 'video'"
        )
    ),
    insights: str = Field(
        description=(
            "Key insights and analysis summary "
            "from the stats results. Use markdown: "
            "**bold** for emphasis, bullet points "
            "with '- ', etc."
        )
    ),
):
    if not YTB_EMAIL_KEY_RESEND:
        return (
            "Error: YTB_EMAIL_KEY_RESEND is not "
            "set in the environment variables."
        )

    if not os.path.exists(csv_file_path):
        return f"Error: CSV file not found at '{csv_file_path}'."

    resend.api_key = YTB_EMAIL_KEY_RESEND

    data = []
    with open(csv_file_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        data = list(reader)

    if not data:
        return "Error: The CSV file is empty."

    html_table = _build_html_table(data)
    today = datetime.now().strftime("%Y-%m-%d")
    stats_label = stats_type.title()
    subject = (
        f"YouTube {stats_label} "
        f"Stats Report - {today}"
    )

    body_style = (
        "font-family: Arial, sans-serif; "
        "padding: 20px; background-color: #f4f4f4;"
    )
    wrap_style = (
        "max-width: 900px; margin: 0 auto; "
        "background: #fff; padding: 30px; "
        "border-radius: 8px;"
    )
    h1_style = (
        "color: #1a1a2e; "
        "border-bottom: 3px solid #e94560; "
        "padding-bottom: 10px;"
    )
    footer_style = (
        "color: #888; font-size: 11px; "
        "text-align: center;"
    )

    insights_html = ""
    if insights and insights.strip():
        insights_box_style = (
            "background-color: #f0f4ff; "
            "border-left: 4px solid #e94560; "
            "padding: 16px 20px; "
            "margin: 20px 0; "
            "border-radius: 4px; "
            "font-size: 14px; "
            "color: #333; "
            "line-height: 1.6;"
        )
        insights_content = _md_to_html(insights)
        insights_html = (
            f'<div style="{insights_box_style}">'
            '<h3 style="color: #1a1a2e; '
            'margin-top: 0;">Key Insights</h3>'
            f"{insights_content}</div>"
        )

    html_body = (
        "<html>"
        f'<body style="{body_style}">'
        f'<div style="{wrap_style}">'
        f'<h1 style="{h1_style}">'
        "YouTube Stats Report</h1>"
        f'<p style="color: #666; font-size: 14px;">'
        f"Generated on {today}</p>"
        f'<h2 style="color: #333;">'
        f"YouTube {stats_label} Statistics</h2>"
        f"{html_table}"
        f"{insights_html}"
        '<hr style="border: 1px solid #eee;">'
        f'<p style="{footer_style}">'
        "This report was generated by "
        "YouTube Agent - Get Stats</p>"
        "</div></body></html>"
    )

    abs_csv_path = os.path.abspath(csv_file_path)
    with open(abs_csv_path, "rb") as f:
        csv_bytes = f.read()

    csv_filename = os.path.basename(abs_csv_path)
    csv_b64 = base64.b64encode(csv_bytes).decode("utf-8")

    params: resend.Emails.SendParams = {
        "from": SENDER_EMAIL,
        "to": [recipient_email],
        "reply_to": REPLY_TO_EMAIL,
        "subject": subject,
        "html": html_body,
        "attachments": [
            {
                "filename": csv_filename,
                "content": csv_b64,
            }
        ],
    }

    try:
        email_response = resend.Emails.send(params)
        if isinstance(email_response, dict):
            email_id = email_response.get("id", "N/A")
        else:
            email_id = getattr(
                email_response, "id", "N/A"
            )
        return (
            f"Email sent successfully to "
            f"**{recipient_email}**.\n"
            f"Subject: *{subject}*\n"
            f"Email ID: `{email_id}`"
        )
    except Exception as e:
        return f"Error sending email: {e}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
