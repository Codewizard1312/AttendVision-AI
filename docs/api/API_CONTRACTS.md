# API Contracts — AttendVision AI (`/api/v1`)

- **System**: `GET /health`, `GET /ready`, `GET /version`
- **Auth**: `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`
- **Student**: `GET /students/me`, `GET /students/me/timetable`, `GET /students/me/attendance`, `GET /students/me/analytics`, `POST /students/me/corrections`, `GET/POST /students/me/leave-requests`
- **Biometrics**: `POST /biometrics/privacy-consent`, `POST /biometrics/enrollment/start`, `POST /biometrics/enrollment/complete`, `GET /biometrics/enrollment/status`, `POST /biometrics/re-enrollment`, `DELETE /biometrics/templates/me`
- **Attendance**: `POST /attendance/sessions`, `GET /attendance/sessions/active`, `GET /attendance/sessions/{id}`, `POST /attendance/sessions/{id}/start|pause|close`, `GET /attendance/sessions/{id}/qr`, `POST /attendance/challenges`, `POST /attendance/verify`, `GET /attendance/sessions/{id}/records`, `GET /attendance/sessions/{id}/attempts`, `POST /attendance/manual-override`, `POST /attendance/corrections/{id}/review`
- **Location & Proximity**: `POST /location/verify`, `GET /location/campuses`, `POST /location/geofences`, `POST /proximity/verify`
- **Admin CRUD**: `/admin/departments`, `/admin/programs`, `/admin/academic-years`, `/admin/semesters`, `/admin/sections`, `/admin/classrooms`, `/admin/subjects`, `/admin/course-offerings`, `/admin/students` (+ `/import`), `/admin/faculty`, `/admin/timetables`, `/admin/policies`, `/admin/security-events`, `/admin/audit-logs`, `/admin/deletion-requests`
- **Analytics & Reports**: `GET /analytics/student|faculty|department|institution`, `POST /reports/export` (CSV/Excel/PDF)
- **Notifications**: `GET /notifications`, `POST /notifications/{id}/read`, `GET/PUT /notifications/preferences`

Error format: `{ "error": { "code": "...", "message": "...", "request_id": "...", "details": [] } }`.
