import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../../core/api/api_client.dart';

final studentAnalyticsProvider = FutureProvider<Map<String, dynamic>>((ref) async {
  final res = await ref.read(apiClientProvider).get('/students/me/analytics');
  return Map<String, dynamic>.from(res.data as Map);
});

final activeSessionsProvider = FutureProvider<List<dynamic>>((ref) async {
  final res = await ref.read(apiClientProvider).get('/attendance/sessions/active');
  return List<dynamic>.from(res.data['items'] as List);
});

class StudentDashboardScreen extends ConsumerWidget {
  const StudentDashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final analytics = ref.watch(studentAnalyticsProvider);
    final sessions = ref.watch(activeSessionsProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Student Dashboard'),
        actions: [
          IconButton(icon: const Icon(Icons.notifications_outlined), onPressed: () => context.push('/notifications')),
          IconButton(icon: const Icon(Icons.privacy_tip_outlined), onPressed: () => context.push('/privacy')),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(studentAnalyticsProvider);
          ref.invalidate(activeSessionsProvider);
        },
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            analytics.when(
              loading: () => const LinearProgressIndicator(),
              error: (e, _) => Text('Unable to load analytics: $e'),
              data: (data) {
                final overall = data['overall'] as Map<String, dynamic>;
                final pct = overall['percentage'];
                final shortage = overall['is_shortage'] == true;
                return Card(
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('Overall Attendance', style: TextStyle(fontSize: 13, color: Colors.grey)),
                        Text('$pct%', style: TextStyle(fontSize: 32, fontWeight: FontWeight.bold, color: shortage ? Colors.amber.shade800 : Colors.green.shade700)),
                        if (shortage) Text('Shortage warning: attend ${overall['classes_needed_for_target']} more lecture(s) to reach 75%.'),
                      ],
                    ),
                  ),
                );
              },
            ),
            const SizedBox(height: 16),
            const Text('Active Attendance Sessions', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
            const SizedBox(height: 8),
            sessions.when(
              loading: () => const Center(child: CircularProgressIndicator()),
              error: (e, _) => Text('Failed to load sessions: $e'),
              data: (items) {
                if (items.isEmpty) {
                  return const Card(child: Padding(padding: EdgeInsets.all(16), child: Text('No active attendance sessions right now.')));
                }
                return Column(
                  children: items.map((s) {
                    return Card(
                      child: ListTile(
                        title: Text('${s['subject_code']} — ${s['subject_name']}'),
                        subtitle: Text('Classroom: ${s['classroom'] ?? 'TBA'}'),
                        trailing: ElevatedButton(
                          onPressed: () => context.push('/verify/${s['id']}'),
                          child: const Text('Mark'),
                        ),
                      ),
                    );
                  }).toList(),
                );
              },
            ),
            const SizedBox(height: 16),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                ActionChip(label: const Text('Timetable'), onPressed: () => context.push('/timetable')),
                ActionChip(label: const Text('Face Enroll'), onPressed: () => context.push('/enroll')),
                ActionChip(label: const Text('Privacy'), onPressed: () => context.push('/privacy')),
                ActionChip(label: const Text('Requests'), onPressed: () => context.push('/requests')),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
