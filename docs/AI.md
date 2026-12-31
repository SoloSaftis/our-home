# For an AI assistant

An AI such as Claude or Codex can look at the home and help with it, through the Model Context Protocol (MCP). The server for it is part of the page. There is nothing more to install.

Home Assistant has an [MCP server of its own](https://www.home-assistant.io/integrations/mcp_server/). It knows Home Assistant, and what it shows is chosen once for all. This one knows the **people**: each AI acts for one person and gets at most what that person may see and do.

## Begin

1. Sign in as the owner and open **People**, then the person the AI is for. That can be yourself.
2. Under **AI assistant**, choose what it may do. Choose nothing, and it only looks.
3. Press **Make an AI key**. The key is shown once, with the line to paste into Claude Code.

| Switch | What the AI may do with it |
|---|---|
| none | Look at rooms, readings, machines and lists |
| **Change everyday things** | Lamps, shows, heating and weekly plans, blinds, sun roof, car, watering, family board, TV and music, pool, robots and air |
| **Doors, alarm and automations** | Lock and unlock, set the alarm and turn it off, gate, garage door, and turn automations on and off or run them |
| **See camera pictures** | Still pictures of a real home, and turning a hidden camera on |

The home file still decides: without `allow.change` nothing can be changed, and locks and the alarm need `allow.locks` and `allow.alarm` too.

### Claude Code

```sh
claude mcp add --transport http our-home http://127.0.0.1:47880/mcp --header "Authorization: Bearer YOUR-KEY"
```

### Codex

In `~/.codex/config.toml`, with the key in the variable `OUR_HOME_AI_KEY`:

```toml
[mcp_servers.our-home]
url = "http://127.0.0.1:47880/mcp"
bearer_token_env_var = "OUR_HOME_AI_KEY"
```

### A program that starts its helpers itself

```json
{"mcpServers": {"our-home": {"command": "python3", "args": ["-m", "ourhome", "mcp"], "env": {"OUR_HOME_AI_KEY": "YOUR-KEY", "PYTHONPATH": "/path/to/our-home"}}}}
```

It passes each question on to the page, so the page must be running. For another port, add the address after `mcp`, such as `http://127.0.0.1:47870/mcp` for the demo.

The apps on the web (claude.ai, ChatGPT) reach out from the internet and want another kind of sign-in. They cannot use this, and the page should not be on the open internet.

## Before you turn on more

- **What the AI reads is sent to the company behind it:** when somebody is home, what is in the calendar, and pictures if you allow them.
- **An AI can be mistaken, and it can be tricked** by a text it reads, such as a line in the shopping list or a calendar invitation. It is told to ask you before it opens anything, and it must say that you said yes. **The program cannot know if you really did.** So leave doors and alarm off unless you need them.
- It cannot add people, make keys or give rights, whatever the switches say.
- At most 60 changes in a minute.
- What it changes, and each camera picture it takes, is listed under **Activity**. Only the owner, and the person it acts for if they may see Activity, can read that.
- A key ends at once when you make a new one, press **Turn off the AI**, make a new key for a lost phone, or remove the person.
- Whoever has the key can do what the AI can. Do not share it. Claude Code keeps it in a file on your computer.

## For those who change the code

[`ourhome/mcp.py`](../ourhome/mcp.py) speaks MCP 2026-07-28 and the older 2025-11-25, 2025-06-18 and 2025-03-26, with tools only. Every change goes through `App.do`, as from the page. If you add something to the page, add a tool in `TOOLS`, and a line in `tests/test_mcp.py`.
