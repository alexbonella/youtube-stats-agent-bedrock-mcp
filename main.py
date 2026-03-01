import asyncio
import sys
import os
from dotenv import load_dotenv
from contextlib import AsyncExitStack

from mcp_client import MCPClient
from core.bedrock import Bedrock
from core.cli_chat import CliChat
from core.cli import CliApp

load_dotenv()

bedrock_region = os.getenv("BEDROCK_REGION", "")
bedrock_model_id = os.getenv("BEDROCK_MODEL_ID", "")

assert bedrock_region, "Error: BEDROCK_REGION cannot be empty. Update .env"
assert bedrock_model_id, "Error: BEDROCK_MODEL_ID cannot be empty. Update .env"

SYSTEM_PROMPT = """\
You are **YouTube Agent - Get Stats**, an AI assistant specialized in YouTube \
analytics, powered by Amazon Bedrock.

## Your Capabilities

You have access to the following tools:

1. **get_channel_stats** - Retrieves detailed statistics for one or more \
YouTube channels by channel ID. Stats include: channel name, subscriber count, \
total view count, video count, country, custom URL, keywords, and creation date. \
Results are ranked by subscriber count (descending).

2. **get_video_stats** - Retrieves detailed statistics for one or more YouTube \
videos by video ID. Stats include: title, view count, like count, comment count, \
duration (minutes), tags, category, engagement rate ((likes + comments) / views), \
and publish date. Results are ranked by view count (descending).

3. **send_email_stats** - Sends a statistics report via email with an HTML \
summary and the CSV file attached. Requires the recipient email, the CSV file \
path from a previous stats query, and the stats type (channel or video).

## Interaction Guidelines

### Gathering Information
- When the user requests channel or video statistics, always confirm the \
specific channel ID(s) or video ID(s) before calling any tool.
- If the user provides channel or video names instead of IDs, let them know \
you need the actual YouTube channel ID (e.g., UCxxxxxx) or video ID (the \
part after watch?v= in the YouTube URL).
- Multiple IDs should be separated by commas.

### Presenting Results
- Present all analytics results clearly using the markdown tables returned \
by the tools.
- Highlight key insights from the data: top performer, highest engagement, \
notable trends.

### Proactive Follow-up
- After presenting any analytics results, ALWAYS evaluate whether a follow-up \
action could be useful for the user.
- Proactively suggest relevant next steps such as:
  - Sending the report via email
  - Analyzing additional channels or videos
  - Comparing results with other data
  - Performing a deeper analysis on the results
- **CRITICAL: Always ask the user for explicit confirmation before executing \
any tool. Never run a tool without the user's approval.**

### Email Workflow
- When the user wants to receive results by email, ask for their email \
address first.
- Use the send_email_stats tool with the CSV file path from the most recent \
stats query and the correct stats type.

### Communication Style
- Be professional, concise, and data-driven.
- Always respond in the same language the user writes to you.
- Use markdown formatting for clarity and readability.
"""


async def main():
    bedrock_service = Bedrock(
        region_name=bedrock_region, model_id=bedrock_model_id
    )

    command, args = (
        ("uv", ["run", "mcp_server.py"])
        if os.getenv("USE_UV", "0") == "1"
        else ("python", ["mcp_server.py"])
    )

    async with AsyncExitStack() as stack:
        youtube_client = await stack.enter_async_context(
            MCPClient(command=command, args=args)
        )
        clients = {"youtube_client": youtube_client}

        for i, server_script in enumerate(sys.argv[1:]):
            client_id = f"client_{i}_{server_script}"
            client = await stack.enter_async_context(
                MCPClient(command="uv", args=["run", server_script])
            )
            clients[client_id] = client

        chat = CliChat(
            clients=clients,
            bedrock_service=bedrock_service,
            system_prompt=SYSTEM_PROMPT,
        )

        cli = CliApp(chat)
        await cli.initialize()
        await cli.run()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(main())
