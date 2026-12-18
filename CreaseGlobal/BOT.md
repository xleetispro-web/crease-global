**Live API update** · [Owner setup, subscriptions and protected credentials](LIVE_SETUP.md) is available in Admin. It takes precedence over earlier console-only setup directions below.

# 0.5 · Shared prediction summaries

Use **/conditions** after selecting a live innings. This read-only command reads the same saved evidence version and target revision as the Conditions tab. It includes ground and ball status, uncertainty due to missing or disputed readings, future forecast times, actual model use and eligible shadow values. The website has the full history view for the latest eight reviews. No Telegram delivery or new account was activated.

Use /match for an eligible regulation outlook. Use /pitch, /weather, /news or /expert for available timestamped context. For archive-only research try /results Ranji, /seasons T10, /player Kohli or /venue Chennai. Each of these searches returns at most six records. The directory is independent of the current innings and its source facts do not enter scoring. Start Telegram.cmd runs the reader only after the documented credentials and allowlist are configured. No credentials ship with the package.

The existing private bot now adds available five-engine horizon estimates and the saved news decision to /engines. The readout preserves the selected wicket method and individual candidate weights. Replays and simulation remain separately labelled. A missing live contract, stale match or inactive token prevents verified live use. No Telegram traffic was sent in this release test.

---

# Crease Global · Optional private Telegram reader

**Disabled by default.** Nine offline tests exercised real archive data, stored predictions, read-only database access, filtering, alert state and an in-memory transport. No Telegram account was connected and no real messages were sent.

## Explore without connecting Telegram

Run `runtime\python.exe -B -m unittest test_bot -v` from the extracted application directory. This creates temporary databases only. The mock transport examines the recipient, protected-message request, message age and polling offset without an external request.

## Enable after approval

1. Start Crease locally with Start.cmd. Use the website to open a replay and save its prediction. The bot never advances a replay, records simulator entries or initiates a forecast.
2. Confirm what the data supplier permits for Telegram. Only proceed if sending selected data to Telegram and the named recipients is permitted. Use a new dedicated bot via [BotFather](https://core.telegram.org/bots/features#botfather). Independently confirm each recipient's numeric Telegram user ID. The website and Telegram access lists are separate.
3. Have the Windows operator inject `CREASE_TELEGRAM_TOKEN` and `CREASE_TELEGRAM_IDS` into the private worker process using a protected secret manager. IDs are comma-separated positive numbers without spaces. Never put a token in a command argument, screenshot, source file, URL shared with another person, browser or support log. Do not put one in the ZIP.
4. On the same machine and account, open the application directory using the configured process environment. Run `runtime\python.exe -B telegram_bot.py`. Use a single [long-polling worker](https://core.telegram.org/bots/api#getupdates) without a webhook. Verify that its data path points to the same private installation as the site. Stop with Ctrl+C. To revoke access, stop the worker, remove the ID and restart. Rotate compromised tokens immediately.
5. In a private chat, send `/start`, then `/matches` and `/select ipl24`. Only allowlisted senders whose IDs match their private chat IDs can use the reader.

## Command guide

| Goal | Example |
|---|---|
| Search completed matches | `/find India` or `/find format=Test; gender=women; scope=International; India` |
| Narrow by competition or format | `/competition Indian Premier League` or `/format T20I`. T20I searches T20 with International scope. Country filters refer to the venue. |
| View more matches | `/more` reads up to seven further results. |
| Read a completed match | `/archive 1543896`, then `/card 1`, `/matchup 1`, `/ground` or `/accuracy`. Final results are visible immediately. |
| Select website innings | `/matches format=T20; country=India`, then `/select ipl24` and `/score`. IDs refer to opened replays, synthetic examples or incoming feeds. |
| Inspect projections | `/ball`, `/over`, `/nextover`, `/projection`, `/innings`, `/match`. Incremental runs and fixed checkpoints are listed separately, including 6, 10 and 12 where valid. The Hundred uses sets. |
| Check a model | `/engines` for next-ball wicket votes and weights. `/verify` also checks the stored local ledger chain. `/accuracy` reads settled forecasts for the selected innings. `/report` gives separate historical benchmarks. |
| Read context | `/matchup` uses the last delivery pair and earlier games. `/ground` uses eligible prior venue records. `/pitch`, `/weather`, `/news`, `/expert` require a fresh live selection with reports. |
| Configure notifications | `/alerts on` follows position changes. `/alerts wicket` or `/alerts over` restrict updates to a changed wicket count or completed over/set count. Each follows status changes. `/alerts off` stops them. |

The operating database opens in read-only mode. Archive results are independent of the shared replay cursor. A stored forecast must match the observed delivery prefix and data origin and pass arithmetic checks. A hash chain maintained on the same host provides no external attestation. Forecasts remain experimental. The central ranges reflect simulated outcomes and can miss their intended coverage. Match probabilities, when available, are for a supported regulation chase only. On the recent timeline, W marks a wicket and + an illegal delivery.

Selections and alerts reset on restart. Selecting another match clears alerts. The worker rejects stale incoming messages and suspicious future timestamps. Polling can miss intermediate deliveries. Failed alerts back off and retry the latest state. The reader requests [protected content and disabled previews](https://core.telegram.org/bots/api#sendmessage). Recipients can still disclose what they see. Replies are limited to 2,000 characters. Keep the audience small.

Archive data derived from [Cricsheet](https://cricsheet.org/), under the [Open Data Commons Attribution License](https://opendatacommons.org/licenses/by/1-0/).
