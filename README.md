# YouTube Agent - Get Stats

A command-line AI agent that retrieves and analyzes YouTube channel and video statistics using the YouTube Data API v3, powered by Amazon Bedrock and the Model Context Protocol (MCP).

## What It Does

- Fetches YouTube channel stats (subscribers, views, videos, country, keywords, and more) for one or multiple channels, ranked by subscriber count.
- Fetches YouTube video stats (views, likes, comments, duration, tags, category, engagement rate) for one or multiple videos, ranked by view count.
- Exports all results to CSV files automatically.
- Sends styled HTML email reports with key insights and CSV attachment via Resend.
- Proactive AI agent that suggests follow-up actions after presenting results.
- Responds in the same language you write to it.

## Prerequisites

- Python 3.10+
- AWS account with Amazon Bedrock access and credentials configured
- YouTube Data API v3 key ([get one here](https://console.cloud.google.com/apis/credentials))
- Resend API key ([sign up here](https://resend.com))
- The `core/` module from the [Claude with Amazon Bedrock](https://anthropic.skilljar.com/claude-in-amazon-bedrock) course on Anthropic Academy. This project builds on top of the MCP foundation taught in that course. I highly recommend taking it to understand the full architecture and to get the base files you need.

## Project Structure

```
youtube-agent/
├── main.py              # Entry point, system prompt, app bootstrap
├── mcp_server.py        # MCP server with YouTube and email tools
├── mcp_client.py        # MCP client for tool communication
├── requirements.txt     # Python dependencies
├── .env.example         # Environment variables template
├── stats/               # Generated CSV reports (auto-created)
└── core/                # Bedrock, chat, CLI modules (from the course)
```

## Setup

### 1. Clone the repo

```bash
git clone {your_repo_url}
cd youtube-agent
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` with your actual keys:

```env
BEDROCK_REGION="us-west-2"
BEDROCK_MODEL_ID="us.anthropic.claude-sonnet-4-5-20250929-v1:0"

YTB_API_KEY="your_youtube_data_api_v3_key"
YTB_EMAIL_KEY_RESEND="your_resend_api_key"

USE_UV="1"
```

### 3. Create virtual environment and install dependencies

Using [uv](https://github.com/astral-sh/uv) (recommended):

```bash
pip install uv
uv venv venv-youtube && source venv-youtube/bin/activate
uv pip install -r requirements.txt
```

Or using pip:

```bash
python -m venv venv-youtube
source venv-youtube/bin/activate
pip install -r requirements.txt
```

If using pip, set `USE_UV="0"` in your `.env` file.

### 4. Add the core/ module

The `core/` directory contains the Bedrock client, chat logic, CLI interface, and tool manager. These files are part of the [Claude with Amazon Bedrock](https://anthropic.skilljar.com/claude-in-amazon-bedrock) course on Anthropic Academy. Complete the MCP module in the course to build these components yourself.

### 5. Run the agent

```bash
uv run main.py
```

Or without uv:

```bash
python main.py
```

## Usage Examples

```
🤖 > Get stats for channels UCybo9yhO1snqhKtNmyCO33Q, UC8butISFwT-Wl7EV0hUK0BQ
```

```
🤖 > Get video stats for dQw4w9WgXcQ, jNQXAC9IVRw
```

After viewing results, the agent will ask if you want to send them via email.

## Available Tools

| Tool | Description |
|------|-------------|
| `get_channel_stats` | Channel statistics for one or more YouTube channels, ranked by subscribers. |
| `get_video_stats` | Video statistics for one or more YouTube videos, ranked by views. |
| `send_email_stats` | Sends HTML email report with key insights and CSV attachment via Resend. |

## Built With

- [Amazon Bedrock](https://aws.amazon.com/bedrock/) - AI model inference
- [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) - Tool integration layer
- [YouTube Data API v3](https://developers.google.com/youtube/v3) - YouTube statistics
- [Resend](https://resend.com) - Email delivery
- [Anthropic Academy](https://anthropic.skilljar.com/claude-in-amazon-bedrock) - Course foundation

## License

This project is for educational and personal use. Built after completing the [Claude with Amazon Bedrock](https://anthropic.skilljar.com/claude-in-amazon-bedrock) course on Anthropic Academy.
