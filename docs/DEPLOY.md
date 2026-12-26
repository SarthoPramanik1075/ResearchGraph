# Deploying ResearchGraph

The website runs on **Vercel** and the API on **Render**, both on free plans. The database, sign-in and files stay on **Supabase**. No step needs a card: if any page asks for one, stop.

Keys are copied from your `.env` file into each host's dashboard. **Never paste them into a chat, an issue or a commit.**

Do the parts in order: the website needs the API's address, and the API needs the website's address.

## Part A: the API on Render (about 15 minutes)

1. Go to <https://render.com>, choose **Get Started**, then **GitHub**, and allow Render to sign in.
2. In the dashboard, choose **New** → **Blueprint**. Connect GitHub and give Render access to the **ResearchGraph** repository only.
3. Choose the repository and the `main` branch. Render reads `render.yaml` and shows one service, `researchgraph-api`, on the **Free** plan.
4. Render asks for these values. Copy each one from `.env`:

   | Name | Value |
   |---|---|
   | `SUPABASE_URL` | from `.env` |
   | `SUPABASE_SECRET_KEY` | from `.env` |
   | `DATABASE_URL` | from `.env` (the address ending in `pooler.supabase.com`) |
   | `ALLOWED_EMAILS` | the emails allowed to sign in, separated by commas: yours and your tester's |
   | `OPENALEX_API_KEY` | from `.env` |
   | `WEB_ORIGIN` | `http://localhost:3000` for now; you change it in Part C |

5. Choose **Apply**. The first build takes about 5 minutes.
6. Copy the service's address from the top of its page, for example `https://researchgraph-api.onrender.com`.
7. **Check:** open `<that address>/health`. It shows `{"status":"ok","database":"ok"}`.

## Part B: the website on Vercel (about 10 minutes)

1. Go to <https://vercel.com/signup>, choose **Hobby**, then **Continue with GitHub**.
2. Choose **Add New** → **Project** and import **ResearchGraph**.
3. Next to **Root Directory**, choose **Edit** and pick `apps/web`. Vercel finds Next.js by itself.
4. Open **Environment Variables** and add exactly these three:

   | Name | Value |
   |---|---|
   | `NEXT_PUBLIC_SUPABASE_URL` | from `.env` |
   | `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | from `.env` |
   | `API_URL` | the Render address from Part A, with no `/` at the end |

   **Do not add** `SUPABASE_SECRET_KEY`, `DATABASE_URL`, `OPENALEX_API_KEY` or `GEMINI_API_KEY`. The website must never have them.
5. Choose **Deploy** (about 2 minutes).
6. Copy the website's address, for example `https://researchgraph.vercel.app` (**Settings** → **Domains** shows it).

## Part C: connect them (about 10 minutes)

1. **Render:** open `researchgraph-api` → **Environment**. Set `WEB_ORIGIN` to the Vercel address (no `/` at the end). Save and redeploy.
2. **Supabase:** open your project → **Authentication** → **URL Configuration**.
   - **Site URL:** the Vercel address.
   - **Redirect URLs:** add `https://<your Vercel address>/**`. Keep the `localhost` entries for development.
3. **Google sign-in:** if your Google app is still in "Testing", only listed test users can sign in. Add your tester's Gmail in Google Cloud Console → **Google Auth Platform** → **Audience** → **Test users**.
4. **GitHub sign-in:** nothing to change. Google and GitHub send people back to Supabase, whose address stays the same.

## Part D: check it

Open the Vercel address and:

1. Sign in with Google or GitHub. If the API was asleep, the first try can take a minute; the page says so.
2. Create a project, search for a paper and add it.
3. Add `1512.03385` by arXiv ID.
4. Upload a PDF, then open it from the table.
5. Write a note, tag it, filter by the tag.
6. Sign in from another browser with an email that is **not** on `ALLOWED_EMAILS`: it must be refused.

## Later changes

- Every push to `main` redeploys both automatically. Render rebuilds only when the API changed (see `buildFilter` in `render.yaml`).
- To invite someone, add their email to `ALLOWED_EMAILS` on Render and save.
- The free API sleeps after 15 minutes without visitors and takes about a minute to wake.
