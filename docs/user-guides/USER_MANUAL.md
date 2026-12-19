# AttendVision AI — User Guide

## Student
1. Sign in with your institutional email and password (public registration is disabled).
2. Open **Privacy Settings** (`/privacy` on mobile or `/student/enroll` on web) to review the biometric notice and either grant consent for 1:1 facial verification or request the approved **non-biometric alternative** (no academic penalty).
3. Complete live enrollment using 4 frames under good lighting (raw images are discarded immediately after encrypted template creation).
4. During an active class session, open **Mark Attendance**, verify foreground campus GPS, scan the faculty's rotating classroom QR code, and complete the live facial challenge.
5. Check subject-wise percentages, shortage warnings (default 75% target), weekly timetable, notifications, correction requests, and leave requests anytime.

## Faculty
1. Open **Faculty Live Control** (`/faculty`).
2. Select an assigned subject & section and click **Open Live Session**.
3. Project the rotating HMAC-signed classroom QR code (rotates every 30 seconds).
4. Monitor live attendance counts (`present`, `late`, `pending_review`, `rejected`).
5. Use **Override** for authorized manual adjustments — a mandatory reason is permanently saved to the audit log.
6. Review student **Correction Requests** (Approve / Reject) and export reports in CSV, Excel (`.xlsx`), or PDF.

## HOD & College Administrator
1. Open **Admin & HOD** (`/admin`) for KPIs, department attendance comparison charts, campus geofences, open security events, and summary/shortage exports.
2. Open **Manage Campus** (`/admin/manage`) to manage Departments, Subjects, Classrooms, Students (plus CSV validation), Circular Geofences, Attendance Policies (default 75%), Audit Logs, Data Deletion Requests, and live **System & Vision** ONNX health.
