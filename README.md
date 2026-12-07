# StarGrow-Topup

Telegram top-up bot for StarGrow SMM. KPay receipts are screened by OpenAI vision and, if every configured check passes, credited automatically through the protected StarGrow server API. WavePay remains on the existing manual admin approval flow. AI screening is not bank confirmation; image receipts can be forged, so this temporary mode carries fraud risk. The bot forwards successful and rejected KPay receipt details to the admin for monitoring. The bot does not connect directly to Supabase or expose profile balances.

## Required environment variables

Configure these values in the bot hosting provider:

- `BOT_TOKEN`: Telegram bot token. If a token was ever committed to a public repository, revoke it in BotFather and use the replacement here.
- `ADMIN_CHAT_ID`: Numeric Telegram user ID authorized to approve or reject top-ups and send broadcasts.
- `STARGROW_API_BASE`: StarGrow website origin, for example `https://stargrowmm.com`.
- `STARGROW_BOT_API_SECRET`: A strong random secret shared with the Vercel deployment. Store it as an environment variable only.\n- `OPENAI_API_KEY`: OpenAI API key used to send KPay receipt images and the sender name to OpenAI for screening. This creates API usage charges and sends that receipt data to OpenAI.\n- `OPENAI_VISION_MODEL` (optional): Vision model name; defaults to `gpt-5.4-mini`.
- `OPENAI_API_KEY`: OpenAI API key used for the KPay receipt image pre-check. Keep it only in the bot host environment.
- `OPENAI_VISION_MODEL`: Optional image-capable OpenAI model override. Defaults to `gpt-5.4-mini`.

Configure the exact same `STARGROW_BOT_API_SECRET` in the Vercel project serving `STARGROW_API_BASE`. Generate it locally with `openssl rand -hex 32`; do not commit or send the value in chat. Keep `SUPABASE_SERVICE_ROLE_KEY` only in Vercel and never add it to this bot.

The Vercel deployment must include the protected `/api/admin-tools` bot actions and the database migration that adds unique receipt IDs and makes `approve_stargrow_topup` idempotent before this bot version is deployed. Do not grant anonymous access to the `profiles` table to make the bot work. A QR code or AI-readable receipt does not prove funds settled in KPay; automatic credit can accept forged receipts. The admin receives KPay receipt details after credit and on AI rejection, but this is monitoring rather than pre-credit approval.

KPay receipt images are sent to the OpenAI Responses API for an OCR-style pre-check of visible QR, recipient, sender name, amount, transfer time, and transaction ID. The AI result is not proof that money arrived; an admin must verify the payment in the KPay account before approving. Duplicate receipt IDs are rejected by a database unique index. Without `OPENAI_API_KEY`, KPay receipt requests fail closed and direct users to Support.

## Deploy

1. Apply the StarGrow SQL migration `20261207_partial_order_refunds.sql` in Supabase before deploying the matching website and bot changes.
2. Merge and deploy the StarGrow backend pull request.
3. Rotate any previously exposed Telegram bot token in BotFather.
4. Set the bot environment variables above in the bot host, including a funded OpenAI API key for KPay receipt screening.
5. Deploy this branch in the bot host and verify startup logs do not contain credentials.
6. Test the receipt pre-check and admin approval with a non-production test account before enabling normal use.

The bot keeps its existing Telegram user and username mapping files on the host. For persistent storage across restarts, configure the hosting provider's persistent disk for the working directory.
