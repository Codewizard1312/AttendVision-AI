# AttendVision AI — Super Simple Step-by-Step Guide

Think of this as your recipe card. Do one box at a time. You cannot break anything!

---

## Step 1: Put Your Project on GitHub (5 minutes)

Your code is already saved safely on your computer (9 commits). Let's copy it to GitHub.

1. Open **https://github.com** in Chrome and sign in.
2. Click the **`+`** icon in the top-right corner → click **New repository**.
3. Type the name: **`AttendVision-AI`**
4. Pick **Private** (recommended so nobody else sees it yet).
5. **Do NOT** check "Add README" or ".gitignore".
6. Click the green **Create repository** button.
7. Copy the link that looks like: `https://github.com/YOUR_NAME/AttendVision-AI.git`
8. Open **PowerShell** inside this folder (`AttendanceAI`) and paste these 3 lines (replace `YOUR_LINK` with what you copied):

```powershell
gh auth login
git remote add origin YOUR_LINK
git push -u origin master
```

*(Secrets like `.env`, your database `.db`, and large `.onnx` AI models are automatically skipped so they stay safe on your laptop.)*

---

## Step 2: Test Real Face & Fake-Photo Detection With Your Webcam (3 minutes)

This measures how well your app catches **real you** vs **a fake photo** vs **a phone screen**.

1. Take a photo of your face on your phone (and optionally print one on paper).
2. Open PowerShell inside `AttendanceAI` and run these 3 commands one by one:

```powershell
# A. Real you (look at webcam for 10 seconds)
.venv\Scripts\python.exe tests/anti-spoofing/capture_dataset.py --label bona_fide --count 10

# B. Hold a phone photo of your face up to the webcam
.venv\Scripts\python.exe tests/anti-spoofing/capture_dataset.py --label replay --count 10

# C. (Optional) Hold a printed paper photo up to the webcam
.venv\Scripts\python.exe tests/anti-spoofing/capture_dataset.py --label print --count 10
```

3. Now ask the computer to grade the AI honestly:

```powershell
.venv\Scripts\python.exe tests/anti-spoofing/evaluate_pad.py --dataset data/pad_eval --output docs/pad_results.json
```

4. Open `docs/pad_results.json`. You will see the REAL **APCER** (how many fakes got through — lower is better!) and **BPCER** (how many real photos got rejected — lower is better!).

*(Important: These photos stay in `data/pad_eval`, which is gitignored — never upload real faces to GitHub!)*

---

## Step 3: Build Your Android Phone App (APK) (20 minutes, one-time setup)

Flutter **3.32.8** is already installed on your laptop! You are only missing **Android Studio** (which brings the Android compiler).

1. Go to **https://developer.android.com/studio** and download **Android Studio**.
2. Install it (keep clicking **Next** → **Finish**).
3. Open Android Studio once so it downloads the **Android SDK** automatically.
4. Close Android Studio, open PowerShell in `AttendanceAI`, and run:

```powershell
flutter doctor --android-licenses
cd apps/mobile
flutter create --platforms=android .
flutter build apk --release --dart-define=API_BASE_URL=https://YOUR_API_URL/api/v1
```

5. Your installable Android app file will appear at:
   `apps/mobile/build/app/outputs/flutter-apk/app-release.apk`
   *(Send that file to your Android phone and tap it to install!)*

---

## Step 4: Build Your iPhone (iOS) App

Windows computers **cannot** build iPhone apps directly — Apple only allows Macs to do that.

**Easiest way (no Mac needed):**
1. Push your project to GitHub (Step 1).
2. Create a free account at **https://codemagic.io** and connect your `AttendVision-AI` GitHub repo.
3. Choose **Flutter iOS** (`apps/mobile`) to build on Codemagic's Mac in the cloud.
4. To put it on TestFlight / App Store, Apple requires an **Apple Developer account ($99/year)** at https://developer.apple.com.

---

## Step 5: Put It Live on the Internet (Free/Low-Cost Staging)

Only do this when **you** are ready!

### 5A. Database (Supabase — Free Starter Tier)
1. Go to **https://supabase.com** → Sign in → **New Project** → name it `attendvision-staging` → pick **Mumbai (`ap-south-1`)**.
2. Copy the **Database Connection String (URI)** from **Settings → Database**.
3. Run these 2 commands in PowerShell (replace `YOUR_SUPABASE_URL`):

```powershell
$env:SYNC_DATABASE_URL="YOUR_SUPABASE_URL"
.venv\Scriptslembic.exe upgrade head
```

4. In Supabase → **SQL Editor**, paste the contents of `database/policies/rls.sql` and click **Run**.

### 5B. Backend & Face AI (Google Cloud Run)
1. Create a Google Cloud project at **https://console.cloud.google.com** and install the `gcloud` CLI from https://cloud.google.com/sdk/docs/install.
2. Save your 5 secrets in **Secret Manager**: `db-url`, `jwt-secret`, `qr-secret`, `bio-fernet-key`, `vision-internal-key`.
3. Preview first (safe, costs $0):
   ```powershell
   powershell -ExecutionPolicy Bypass -File infrastructure/cloud/cloudrun-deploy.ps1 -ProjectId YOUR_GCP_PROJECT
   ```
4. When you are happy with the plan, add `-Execute` at the end to deploy.

### 5C. Website (Vercel — Free Hobby Tier for testing)
1. Go to **https://vercel.com** → Sign in with GitHub → **Add New Project** → select **`AttendVision-AI`**.
2. Set **Root Directory** to `apps/web`.
3. Add Environment Variable: `NEXT_PUBLIC_API_URL` = `https://YOUR_CLOUD_RUN_API_URL/api/v1`.
4. Click **Deploy**!

### 5D. Check Real 500-User Speed on Staging
Run this once your Cloud Run URL is live:
```powershell
.venv\Scripts\python.exe tests/performance/load_test_attendance.py --url https://YOUR_CLOUD_RUN_API_URL/api/v1/health --requests 500 --concurrency 50
```

---

## Quick Local Reminder
To start your local copy anytime (just for your laptop):
```powershell
powershell -ExecutionPolicy Bypass -File infrastructure/scripts/start_local.ps1
```
