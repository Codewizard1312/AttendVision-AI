import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import '../features/attendance/presentation/verify_attendance_screen.dart';
import '../features/auth/presentation/login_screen.dart';
import '../features/dashboard/presentation/student_dashboard_screen.dart';
import '../features/profile/presentation/privacy_settings_screen.dart';

final appRouter = GoRouter(
  initialLocation: '/login',
  routes: [
    GoRoute(path: '/login', builder: (_, __) => const LoginScreen()),
    GoRoute(path: '/dashboard', builder: (_, __) => const StudentDashboardScreen()),
    GoRoute(
      path: '/verify/:sessionId',
      builder: (_, state) => VerifyAttendanceScreen(sessionId: state.pathParameters['sessionId']!),
    ),
    GoRoute(path: '/privacy', builder: (_, __) => const PrivacySettingsScreen()),
    GoRoute(path: '/timetable', builder: (_, __) => const _SimpleInfoScreen(title: 'Timetable', body: 'Displays section timetable synced from /api/v1/students/me/timetable.')),
    GoRoute(path: '/notifications', builder: (_, __) => const _SimpleInfoScreen(title: 'Notifications', body: 'Synced from /api/v1/notifications. No biometric or raw GPS payloads included.')),
    GoRoute(path: '/requests', builder: (_, __) => const _SimpleInfoScreen(title: 'Corrections & Leave', body: 'Submit attendance corrections and leave requests via /api/v1/students/me/.')),
  ],
);

class _SimpleInfoScreen extends StatelessWidget {
  const _SimpleInfoScreen({required this.title, required this.body});
  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    return Scaffold(appBar: AppBar(title: Text(title)), body: Padding(padding: const EdgeInsets.all(16), child: Text(body)));
  }
}
