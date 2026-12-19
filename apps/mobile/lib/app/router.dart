import 'package:go_router/go_router.dart';
import '../features/attendance/presentation/qr_scanner_screen.dart';
import '../features/attendance/presentation/verify_attendance_screen.dart';
import '../features/auth/presentation/login_screen.dart';
import '../features/biometrics/presentation/enrollment_screen.dart';
import '../features/dashboard/presentation/student_dashboard_screen.dart';
import '../features/notifications/presentation/notifications_screen.dart';
import '../features/profile/presentation/privacy_settings_screen.dart';
import '../features/requests/presentation/requests_screen.dart';
import '../features/timetable/presentation/timetable_screen.dart';

final appRouter = GoRouter(
  initialLocation: '/login',
  routes: [
    GoRoute(path: '/login', builder: (_, __) => const LoginScreen()),
    GoRoute(path: '/dashboard', builder: (_, __) => const StudentDashboardScreen()),
    GoRoute(
      path: '/verify/:sessionId',
      builder: (_, state) => VerifyAttendanceScreen(sessionId: state.pathParameters['sessionId']!),
    ),
    GoRoute(path: '/scan-qr', builder: (_, __) => const QrScannerScreen()),
    GoRoute(path: '/enroll', builder: (_, __) => const BiometricEnrollmentScreen()),
    GoRoute(path: '/privacy', builder: (_, __) => const PrivacySettingsScreen()),
    GoRoute(path: '/timetable', builder: (_, __) => const TimetableScreen()),
    GoRoute(path: '/notifications', builder: (_, __) => const NotificationsScreen()),
    GoRoute(path: '/requests', builder: (_, __) => const RequestsScreen()),
  ],
);
