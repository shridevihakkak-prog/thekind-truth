# The Kind Truth bot: go-live steps

The bot posts `cards/KT-*.jpg` with `captions.json`, two a day:
- **08:00 IST:** the morning card
- **20:00 IST:** the evening card

It works through `queue.json` in order, and `state.json` remembers where it is.
Batch 01 = 60 cards = 30 days.

## What is already done
- 60 cards rendered and checked by eye; 60 captions written in the kind voice
- `post.py` with these safety checks: approved queue only, slot clock, max 2 a day, 4-hour gap, image must exist, stops loudly when the queue runs out
- Workflows: `publish.yml` (posting), `refresh-token.yml` (renews the token every 10 days), `health.yml` (Sunday warning when under 7 days of posts are left or the bot goes quiet)

## Steps only you can do

### 1. Instagram token for @thekind.truth (about 10 minutes)
Use the same Meta app as your other channels (Instagram API with Instagram Login).
1. In https://developers.facebook.com/apps, open your app → **Instagram** → **API setup with Instagram login**.
2. Under **Generate access tokens**, click **Add account** and log in as **@thekind.truth**.
   (If it asks, accept the tester invite in Instagram: Settings → Website permissions / Apps and websites.)
3. Click **Generate token** next to thekind.truth and copy it. Don't paste it into chat.

### 2. Put the token in GitHub (you paste, I never see it)
Run in PowerShell, then paste the token when it asks:
```powershell
gh secret set IG_ACCESS_TOKEN --repo shridevihakkak-prog/thekind-truth
```

### 3. Token auto-renewal secret
Create a fine-grained token at https://github.com/settings/personal-access-tokens/new:
repository **thekind-truth** only, permission **Secrets: Read and write**. Then:
```powershell
gh secret set GH_PAT --repo shridevihakkak-prog/thekind-truth
```

### 4. cron-job.org (the reliable trigger)
Create two jobs in the same account as your other channels:

| Job | Time (Asia/Kolkata) |
|---|---|
| Kind Truth AM | 08:05 daily |
| Kind Truth PM | 20:05 daily |

Both jobs:
- URL: `https://api.github.com/repos/shridevihakkak-prog/thekind-truth/actions/workflows/publish.yml/dispatches`
- Method: POST
- Headers:
  - `Authorization: Bearer <fine-grained PAT: thekind-truth only, Actions read+write>`
  - `Accept: application/vnd.github+json`
- Body: `{"ref":"main"}`

Turn on **Enable job**, and check that each one shows a next execution time.

GitHub's own schedule is a backup. If both fire, the bot's checks make the second run do nothing.

## First live test
Actions → **Publish** → **Run workflow**, tick **force** → Run. Expect about 25 s, then a green run, a new post on the profile and a `state.json` commit.

## Adding batch 02 later
Add the new `KT-*.jpg` files to `cards/` and their captions to `captions.json`, then append the IDs to `queue.json → items`.
