-- ============================================================================
-- AttendVision AI — PostgreSQL Row-Level Security (RLS) Policies
-- Apply on Supabase PostgreSQL / PostgreSQL 15+ after Alembic migrations.
-- The FastAPI service sets:
--   SET LOCAL app.current_institution_id = '<uuid>';
--   SET LOCAL app.current_role = '<role_code>';
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "vector";

-- Helper function returning current tenant institution_id safely
CREATE OR REPLACE FUNCTION app_current_institution_id() RETURNS uuid AS $$
BEGIN
    RETURN NULLIF(current_setting('app.current_institution_id', true), '')::uuid;
END;
$$ LANGUAGE plpgsql STABLE;

CREATE OR REPLACE FUNCTION app_is_super_admin() RETURNS boolean AS $$
BEGIN
    RETURN current_setting('app.current_role', true) = 'super_admin';
END;
$$ LANGUAGE plpgsql STABLE;

-- Enable & force tenant isolation across core tenant-scoped tables
DO $$
DECLARE
    tbl text;
    tables text[] := ARRAY[
        'campuses', 'departments', 'academic_programs', 'academic_years',
        'semesters', 'sections', 'classrooms', 'campus_geofences',
        'classroom_beacons', 'students', 'faculty', 'user_devices',
        'biometric_enrollments', 'biometric_templates', 'privacy_authorizations',
        'subjects', 'course_offerings', 'student_enrollments', 'faculty_assignments',
        'timetables', 'timetable_entries', 'academic_calendar', 'holidays',
        'attendance_policies', 'attendance_sessions', 'attendance_records',
        'verification_challenges', 'verification_attempts', 'location_verifications',
        'proximity_verifications', 'attendance_corrections', 'manual_overrides',
        'leave_requests', 'notifications', 'notification_preferences',
        'report_exports', 'institution_settings', 'data_deletion_requests'
    ];
BEGIN
    FOREACH tbl IN ARRAY tables LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY;', tbl);
        EXECUTE format('DROP POLICY IF EXISTS tenant_isolation_%I ON %I;', tbl, tbl);
        EXECUTE format(
            'CREATE POLICY tenant_isolation_%I ON %I USING (app_is_super_admin() OR institution_id = app_current_institution_id()) WITH CHECK (app_is_super_admin() OR institution_id = app_current_institution_id());',
            tbl, tbl
        );
    END LOOP;
END $$;
