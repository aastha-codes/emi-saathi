# Put EMI Saathi online, with no coding (about 20 minutes)

You need three free accounts: **Sarvam** (the API key for live voice), **GitHub** (stores the code) and **Streamlit Community Cloud** (runs the app). Do them in this order.

## A. Get a Sarvam API key (do this first: step C4 needs it)
1. Go to **dashboard.sarvam.ai** and sign up or sign in. (Sarvam may send you on to **indus.sarvam.ai**; that is the same dashboard.)
2. Open **API Keys** (it may be called **Key management**) and create a key.
3. **Copy the key straight away and keep it somewhere safe.** Sarvam shows it only once. New accounts usually come with free credits.
4. Never paste the key into GitHub or into any file. It goes only into Streamlit's Secrets box (step C4).

## B. Put the code on GitHub
1. Sign in at **github.com** (or create a free account).
2. Click **+** (top right) → **New repository**. Name it `emi-saathi`, choose **Public** so reviewers can open it, and click **Create repository**.
3. On the empty repository page, click **uploading an existing file**.
4. Unzip `emi-saathi.zip` and open the folder that contains `app.py`. (On Windows, "Extract All" can create a folder inside a folder; keep opening until you see `app.py`.)
5. Select **everything in that folder** (`app.py`, `requirements.txt`, `README.md`, `.gitignore`, and the folders `saathi`, `data`, `tests`, `assets`, `docs`, `.streamlit`) and drag it all onto the GitHub page.
   - `.streamlit` and `.gitignore` are hidden. To see them: on a Mac, press **Cmd + Shift + .** in Finder; on Windows, choose **View → Show → Hidden items**.
   - If `.streamlit` won't upload, the app still works; only the colour theme changes.
6. Click **Commit changes**.

## C. Run it on Streamlit Community Cloud
1. Go to **share.streamlit.io** and click **Continue with GitHub**. Allow access.
2. Click **Create app** → **Deploy a public app from GitHub**.
3. Fill in: Repository `your-name/emi-saathi`, Branch `main`, Main file path `app.py`. Pick a short app URL, for example `emi-saathi-union`.
4. Open **Advanced settings**. Leave Python at the default. In **Secrets**, paste these lines, replacing the placeholder with your real key (keep the quote marks):
   ```
   SARVAM_API_KEY = "paste-your-sarvam-key-here"

   [SESSION_LIMITS]
   llm = 300
   stt = 120
   tts = 240
   ```
   The second block raises the live limits for interview day, so a walkthrough never runs out mid-demo. If a limit is reached anyway, the banner shows an amber **Live limit reached** label that says what has fallen back (keyword rules for understanding, no voice), and the agent keeps working.
5. Click **Deploy**. The first start takes 2–3 minutes.

The app caps each visitor's session (by default 150 model calls, 60 speech-to-text, 120 text-to-speech; the Secrets above raise them), so a shared link stays cheap.

## D. Check it before you send the link (5 minutes)
- The banner says **Live · Sarvam APIs** (green). If it says **Demo mode**, the secret is missing or misspelled: at **share.streamlit.io**, click **⋮** next to your app → **Settings** → **Secrets** and check it.
- Start **UB1001 Rahul** and press **Play the rest**. You should hear the agent. Rahul's bubbles should show **understood by Sarvam 105B**; the agent's bubbles show **Approved line** or **Approved line (locked)**, because in the pilot every spoken line is approved.
- Press the mic and say "Haan, main Rahul bol raha hoon": the bubble should show **Saaras v4 heard (hi-IN)**.
- Open the settings panel with the **»** arrow at the top left. It should show no **Last API note** line. If one appears, the app keeps working on approved lines and keyword rules, and the note says what went wrong.
- Set the clock to **7:30 pm** and press **Start call**: the agent must refuse to dial.

## If the live link ever breaks
The app runs fully offline in demo mode (no key needed), so reviewers can always click through the scenarios. To run it on a laptop: `pip install -r requirements.txt`, then `streamlit run app.py`.
