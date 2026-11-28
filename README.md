# StarGrow-Topup

Telegram top-up bot for StarGrow SMM. Top-up creation and admin decisions are sent to the protected StarGrow server API. The bot does not connect directly to Supabase or expose profile balances; users can check their balance on the website.

## Required environment variables

Configure these values in the bot hosting provider:

- `BOT_TOKEN`: Telegram bot token. If a token was ever committed to a public repository, revoke it in BotFather and use the replacement here.
- `ADMIN_CHAT_ID`: Numeric Telegram user ID authorized to approve or reject top-ups and send broadcasts.
- `STARGROW_API_BASE`: StarGrow website origin, for example `https://stargrowmm.com`.
- `STARGROW_BOT_API_SECRET`: A strong random secret shared with the Vercel deployment. Store it as an environment variable only.

Configure the exact same `STARGROW_BOT_API_SECRET` in the Vercel project serving `STARGROW_API_BASE`. Generate it locally with `openssl rand -hex 32`; do not commit or send the value in chat. Keep `SUPABASE_SERVICE_ROLE_KEY` only in Vercel and never add it to this bot.

The Vercel deployment must include the protected `/api/admin-tools` bot actions before this bot version is deployed. The top-up approval action uses the database's atomic `approve_stargrow_topup` function. Do not grant anonymous access to the `profiles` table to make the bot work.

## Deploy

1. Rotate any previously exposed Telegram bot token in BotFather.
2. Merge and deploy the StarGrow backend change only after reviewing its pull request.
3. Set the bot environment variables above in the bot host.
4. Deploy this branch in the bot host and verify startup logs do not contain credentials.
5. Test a top-up request with a non-production test account before enabling normal use.

The bot keeps its existing Telegram user and username mapping files on the host. For persistent storage across restarts, configure the hosting provider's persistent disk for the working directory.
