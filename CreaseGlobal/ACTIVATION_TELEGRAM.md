# Telegram private reader

Telegram starts off. Saving a token, changing the access list and testing the token do not launch the reader. An approved, separately started reader can send data out of this computer to Telegram and the people you authorize.

## Setup

1. Open Crease locally and sign in as the owner. Confirm that you own the bot, the relevant suppliers permit Telegram delivery and each intended recipient may receive the information. This is a separate access list from Crease website accounts.
2. Use a dedicated bot from Telegram’s [BotFather](https://core.telegram.org/bots/features#botfather). Save its token in the private Telegram credential field. Keep the token out of chat, screenshots, scripts, command arguments, support logs and shared archives. Clear any clipboard history containing the token.
3. If you want to check the token before sharing data, select the Telegram credential test once. It sends a single HTTPS [getMe request](https://core.telegram.org/bots/api#getme) to Telegram. That request includes the token in the API path. It contains no recipient list, cricket data or message. The check neither polls a chat nor sends a reply. A successful response confirms bot authentication only. No delivery, recipient or supplier approval is established by the test.
4. Independently verify the [numeric Telegram user ID](https://core.telegram.org/bots/api#user) of every private recipient. Enter the complete list as positive numbers separated by commas, with no usernames, group identifiers or duplicates. The reader accepts 1–100 distinct IDs. Keep the audience small. Confirm permission to share the available data and enable access. The local status shows the count. It does not report whether a worker is running.
5. Start **one** copy of **Start Telegram.cmd** in this installation. Keep its window open. Telegram [long polling](https://core.telegram.org/bots/api#getupdates) cannot run while a webhook is set for the bot. This app does not change webhooks. Check any conflict with the bot operator before proceeding.
6. An approved person can open a private chat with the bot and use **/start**, **/matches** and **/select ipl24**. **/conditions** reads a saved live review when available. **/alerts off** stops alerts for the selected chat. See [BOT.md](BOT.md) for the read-only commands and forecast limits. Telegram [protected content](https://core.telegram.org/bots/api#sendmessage) and disabled previews do not prevent onward disclosure.

## Stop or revoke access

- Press **Ctrl+C** in the reader window to stop the process. To revoke all access, also save Telegram access as off. This clears the local recipient list. Removing a private user's website access alone does not revoke Telegram access.
- To change recipients, save the complete replacement list and approve it. Restart the separate reader. A running reader checks the approval version before each new poll or send and again when a response arrives. A changed version, deleted or replaced key, lost Windows decryption access or a disabled setting stops the worker. A request already sent to Telegram cannot be recalled by this control.
- Saving a new token requires approval of the recipient list again, even if the token value is unchanged. If a token may have leaked, revoke it with BotFather, remove the local key, then set up the replacement. Local deletion does not revoke a token at Telegram or erase earlier backups.
- On recovery, review the restored token and approved recipients in isolation before allowing any outgoing connection. Offline mode and a pending restore review block both the reader and token checks.

## Local storage and compatibility

The bot token is protected under the current Windows account in `private/providers/telegram.dpapi`. A separate protected file, `private/telegram-access.dpapi`, holds the approval, numeric IDs and a binding to the specific encrypted key file. Windows account protection cannot defend against a process running with the same account's permissions. Protect the installation, account and backups accordingly.

Earlier deployments may supply both `CREASE_TELEGRAM_TOKEN` and `CREASE_TELEGRAM_IDS` directly to a dedicated reader process. Supplying that pair constitutes the legacy operator's approval. The website does not inspect another process's environment. A saved token or access policy takes precedence over environment credentials. Explicitly saving access as off leaves a protected stop setting in place, including after the local token has been deleted. Do not delete the access file to override it.

## Offline verification

Run the following in the application directory. The tests use isolated storage, actual Windows user protection and simulated Telegram responses.

~~~powershell
.\runtime\python.exe -B -m unittest -v test_activation_telegram test_bot
~~~

The checks cover allowlist validation, credential changes, disablement, revoked access while a poll or reply is in progress, token-only checks, sanitized failures and legacy private reader commands. No real credential, chat or message was used for release testing. Actual Telegram authentication and delivery remain unverified.
