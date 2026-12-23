# M-Shamba — GitHub repo

```
index.html            the farmer app (signup, planner, markets, chat). Hosted on GitHub Pages
logo.svg, favicon.svg, brand/   logo files (SVG for the web, PNG for social media and printing)
supabase/schema.sql   the database: tables, access rules, monitoring views, starting prices
admin/                Streamlit dashboard for you: farmers, progress, prices (deploy on Streamlit Cloud)
tools/                optional price helper (only needed if you do NOT use the database for prices)
```

## Setup (about 30 minutes, in this order)

**1. Supabase (database)**
1. supabase.com > New project. Save the database password somewhere safe.
2. SQL Editor > New query > paste all of `supabase/schema.sql` > Run.
3. Project Settings > API: copy the **Project URL** and the **anon public** key. (Never use the `service_role` key anywhere in this project.)
4. Authentication > Providers > Email: for testing you can turn "Confirm email" off. Turn it on before real farmers join.

**2. GitHub (hosting)**
1. New repository (name it e.g. `m-shamba`). Upload everything in this folder with "Add file > Upload files".
2. Open `index.html` on GitHub, click the pencil, and paste your URL and anon key into the block at the top (`window.MSHAMBA = ...`). Commit. The anon key is designed to be public; the database rules protect the data.
3. Settings > Pages > Deploy from branch `main`, folder `/ (root)`. After a minute your app is live at `https://YOUR-NAME.github.io/m-shamba/`.
4. Back in Supabase: Authentication > URL Configuration > set **Site URL** to that address, so confirmation emails link back to the app.

**3. Make yourself admin**
Open the live app, choose Create account, sign up. Then in Supabase SQL Editor run (with your email):
```sql
update public.profiles set role = 'admin' where id = (select id from auth.users where email = 'you@example.com');
```

**4. Streamlit (admin dashboard)**
1. share.streamlit.io > New app > pick this repo, branch `main`, main file `admin/streamlit_app.py`.
2. Advanced settings > Secrets, paste (see `admin/.streamlit/secrets.toml.example`):
   `SUPABASE_URL = "..."` and `SUPABASE_ANON_KEY = "..."`
3. Open the app and sign in with your admin account.

## Crops (9)
Maize, beans, matooke, cassava, coffee, **groundnuts, sweet potato, soybeans, sorghum**. Each has 6 dated steps in English, Luganda and Swahili.
- The four newest crops are Claude's work from general agronomy knowledge. Their yields, revenue ranges and seed costs are rough estimates, and an extension officer (or NARO guidance) should review every step before farmers rely on them.
- Already ran an earlier `schema.sql`? Run the new one again. It is safe to repeat, and it adds the new crops to the database.
- Fertilizer cost in the planner uses the middle of Farmgain's latest range for a 50 kg bag (UGX 150,000–180,000, Nov 2026), times the bags each crop needs.

## Prices
- Shown prices come from Farmgain Africa: the November 2026 report where it gave a figure (Kampala maize and beans, matooke, fertilizer), and older rows (Aug/Jul 2026) clearly labelled with their month. Update them monthly in the Streamlit **Prices** tab.
- `tools/update_prices.py` was written for the August 2026 report layout. The November report words things differently (for example fertilizer is now one range, not a table), so the script may not read it. Treat it as experimental, check what it proposes, or enter prices by hand.

## Photo
The photo on the home banner is one of the images you uploaded. Make sure you have the right to use it publicly.

## What you can monitor
- **Farmers** tab: every signed-up farmer, district, language, when they joined, gardens, average progress, last activity.
- **Garden progress** tab: each farmer's crop, acres, planting date, steps done out of 6.
- **Prices** tab: edit the market prices farmers see; they update on the next page load.
- In Supabase > Table Editor you can also open `profiles`, `gardens`, `step_progress` directly.

## Good to know
- If Supabase is not connected, the app still works for everyone as before (progress saved in their own browser). Accounts simply say "not connected yet".
- Farmers can only ever see their own data. Only admins see everyone. This was tested on a copy of the database.
- You collect names, phone numbers and districts, so keep the consent box on the signup form, and read Uganda's data protection law before you launch widely.
- Prices: with the database connected, edit them in the Streamlit Prices tab. The prices inside `index.html` are only a fallback if the database can't be reached.
- Luganda and Swahili wording is by Claude and needs a native speaker's review.
- Supabase's free plan has limits and may pause inactive projects. Check their current terms.
