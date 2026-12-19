# ER Diagram & Data Dictionary — AttendVision AI

Default display timezone: `Asia/Kolkata`. All timestamps stored in UTC (`TIMESTAMPTZ`).

```mermaid
erDiagram
    institutions ||--o{ campuses : has
    institutions ||--o{ departments : has
    institutions ||--o{ users : owns
    campuses ||--o{ classrooms : contains
    campuses ||--o{ campus_geofences : bounded_by
    classrooms ||--o{ classroom_beacons : equips
    departments ||--o{ academic_programs : offers
    departments ||--o{ subjects : owns
    academic_years ||--o{ semesters : divides
    semesters ||--o{ sections : splits
    users ||--o{ user_roles : assigned
    roles ||--o{ user_roles : grants
    users ||--o| students : profile
    users ||--o| faculty : profile
    users ||--o{ user_devices : registers
    students ||--o{ biometric_templates : owns
    students ||--o{ biometric_enrollments : submits
    students ||--o{ privacy_authorizations : consents
    course_offerings ||--o{ student_enrollments : enrolls
    course_offerings ||--o{ faculty_assignments : assigns
    course_offerings ||--o{ attendance_sessions : tracks
    attendance_sessions ||--o{ attendance_records : records
    attendance_sessions ||--o{ verification_challenges : issues
    attendance_sessions ||--o{ verification_attempts : logs
    attendance_sessions ||--o{ location_verifications : verifies
    attendance_sessions ||--o{ proximity_verifications : verifies
    attendance_records ||--o{ attendance_corrections : corrects
    attendance_records ||--o{ manual_overrides : overrides
    model_versions ||--o{ biometric_templates : versions
```

## Complete Tables (45 Application Tables + `alembic_version`)
- **Institution (10)**: `institutions`, `campuses`, `departments`, `academic_programs`, `academic_years`, `semesters`, `sections`, `classrooms`, `campus_geofences`, `classroom_beacons`
- **Identity (9)**: `users`, `roles`, `user_roles`, `students`, `faculty`, `user_devices`, `biometric_templates`, `biometric_enrollments`, `privacy_authorizations`
- **Academic (8)**: `subjects`, `course_offerings`, `student_enrollments`, `faculty_assignments`, `timetables`, `timetable_entries`, `academic_calendar`, `holidays`
- **Attendance (10)**: `attendance_sessions`, `attendance_records`, `verification_challenges`, `verification_attempts`, `location_verifications`, `proximity_verifications`, `attendance_corrections`, `manual_overrides`, `leave_requests`, `attendance_policies`
- **Platform (8)**: `notifications`, `notification_preferences`, `audit_logs`, `security_events`, `model_versions`, `report_exports`, `institution_settings`, `data_deletion_requests`

Key unique constraints: `attendance_records (student_id, attendance_session_id)`, `students (institution_id, roll_number)`, `students (institution_id, enrollment_number)`, `verification_challenges (nonce)`.
