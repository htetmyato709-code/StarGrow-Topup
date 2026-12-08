# StarGrow-Topup

Telegram top-up bot for StarGrow SMM. KPay receipts are screened with Gemini; the bot reads the amount from the receipt (no manual amount entry) and, when every configured check passes, asks the protected StarGrow API to credit that amount automatically. The admin receives successful and rejected KPay receipts for monitoring. WavePay retains its existing manual amount entry and admin approval flow. AI and receipt images cannot verify that funds actually settled in KPay, so this temporary flow can accept forged receipts. The bot never connects directly to Supabase.

## Required environment variables

Configure these in the bot hosting provider:

- `BOT_TOKEN`: Telegram bot token. If a token was ever committed to a public repository, revoke it in BotFather and use the replacement here.
- `ADMIN_CHAT_ID`: Numeric Telegram user ID authorized to review notifications, approve/reject WavePay top-ups, and send broadcasts.
- `STARGROW_API_BASE`: StarGrow website origin, for example `https://stargrowmm.com`.
- `STARGROW_BOT_API_SECRET`: Strong secret shared with the Vercel deployment. Store it only in environment variables.
- `GEMINI_API_KEY`: Gemini API key from Google AI Studio. Keep it only in the bot host environment.
- `GEMINI_VISION_MODEL` (optional): Defaults to `gemini-3.5-flash-lite`. The bot retries transient 5xx errors once with a short backoff.
- `GEMINI_FALLBACK_MODEL` (optional): Tried once if the primary model still returns a transient 5xx or a network error; for example, `gemini-3.8-flash`. Leave empty to disable fallback. Model use may be billable depending on the Google AI Studio project's billing tier and quota.

Do not send API keys in chat or commit them to GitHub. Gemini free-tier availability and quotas depend on the Google AI Studio project and model. Google states that free-tier prompts may be used to improve its products; this bot sends receipt images and the sender name to Gemini.

Set the exact same `STARGROW_BOT_API_SECRET` in the Vercel project serving `STARGROW_API_BASE`. Generate it locally with `openssl rand -hex 32`; do not commit or send the value in chat. Keep `SUPABASE_SERVICE_ROLE_KEY` only in Vercel and never add it to this bot.

## Payment flow

- KPay: user enters the sender name and uploads a receipt; Gemini extracts the amount and receipt fields. The bot checks the visible QR, provider, successful transfer status, recipient name and phone ending, sender name, integer amount (1,000–100,000,000 MMK), transfer time (within 15 minutes), unique receipt ID, and confidence threshold. If checks pass, it auto-credits the extracted amount and sends the receipt and result to the admin. A QR or AI decision is not bank confirmation.\n- WavePay: user enters the amount and uploads the receipt for the existing manual admin approval flow.\n- Receipt photos are identified by their file signatures, since Telegram may return a generic `Content-Type` for image downloads.\n\n## Required deployment order

1. Apply `supabase/migrations/20261207_partial_order_refunds.sql` in Supabase before deploying the matching StarGrow website changes. This migration adds unique receipt IDs and makes approval retries idempotent.
2. Merge and deploy the StarGrow website backend change.
3. Set the bot environment variables above, including `GEMINI_API_KEY`, in the bot hosting provider. To enable the fallback after a repeated overload, set `GEMINI_FALLBACK_MODEL` to a model available in your Google AI Studio project.
4. Deploy this bot branch and verify startup logs do not contain credentials.
5. Verify KPay amount extraction and auto-credit, plus the unchanged WavePay manual approval flow, with a non-production test account.

Without `GEMINI_API_KEY` or when Gemini remains unavailable after retries and any configured fallback, KPay requests fail closed and the bot notifies the admin with a redacted diagnostic. AI screening is not bank confirmation; use an official KPay/KBZPay API or webhook when available.

The bot keeps its existing Telegram user and username mapping files on the host. For persistent storage across restarts, configure the hosting provider's persistent disk for the working directory.
